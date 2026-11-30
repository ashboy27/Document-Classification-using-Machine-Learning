import io
import logging
import os
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import models
from django.db.models import OuterRef, Subquery
from PIL import Image
from PIL import UnidentifiedImageError
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.pagination import PageNumberPagination
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from ..agent.api.document_parser_api import parse_documents
from ..agent.api.clustering_api import cluster_initial, cluster_subsequent
from ..agent.domain.clustering import compute_cluster_center
from ..models import (
    ClassificationOption,
    ClusterCenter,
    Document,
    DocumentClassification,
    FaceEmbedding,
    RequiredFieldConfig,
    TextEmbedding,
)
from ..serializers import DocumentSerializer, DocumentUploadSerializer, ClassificationSaveSerializer
from ..serializers.document import DocumentListSerializer
from ..serializers.document import DocumentUploadSwaggerSerializer

logger = logging.getLogger(__name__)

ALLOWED_UPLOAD_SUFFIXES = {
    ".bmp",
    ".dib",
    ".jpeg",
    ".jpg",
    ".json",
    ".png",
    ".webp",
    ".pbm",
    ".pgm",
    ".ppm",
    ".pnm",
    ".sr",
    ".ras",
    ".tiff",
    ".tif",
    ".pdf",
}


class DocumentPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 1000

    def get_page_size(self, request):
        value = request.query_params.get(self.page_size_query_param)
        if value in {"0", "all"}:
            return None
        return super().get_page_size(request)

class DocumentViewSet(viewsets.ModelViewSet):
    serializer_class = DocumentSerializer
    parser_classes = [MultiPartParser, FormParser]
    permission_classes = [IsAuthenticated]
    pagination_class = DocumentPagination

    def get_serializer_class(self):
        if self.action == "upload" and getattr(self, "swagger_fake_view", False):
            return DocumentUploadSwaggerSerializer
        if self.action == "upload":
            return DocumentUploadSerializer
        return super().get_serializer_class()

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False) or not self.request.user.is_authenticated:
            return Document.objects.none()
        classification_name_subquery = DocumentClassification.objects.filter(
            document_id=OuterRef("pk"),
            user_id=self.request.user,
        ).values("classification_option_id__name")[:1]
        return (
            Document.objects.filter(user_id=self.request.user)
            .annotate(classification_name=Subquery(classification_name_subquery))
            .order_by("-Timestamp")
        )

    def list(self, request, *args, **kwargs):
        """
        List documents with optional filters:
        - `name`: substring match against title or filename
        """
        qs = self.get_queryset()

        name = request.query_params.get("name")

        if name:
            qs = qs.filter(models.Q(title__icontains=name) | models.Q(file_path__icontains=name))

        page = self.paginate_queryset(qs)
        serializer = DocumentListSerializer(page, many=True, context={"request": request}) if page is not None else DocumentListSerializer(qs, many=True, context={"request": request})
        return self.get_paginated_response(serializer.data) if page is not None else Response(serializer.data)

    def create(self, request, *args, **kwargs):
        uploaded_file = request.FILES.get("file")
        if not uploaded_file:
            return Response({"detail": "No file provided."}, status=status.HTTP_400_BAD_REQUEST)
        prepared_file, file_error = self._prepare_upload_file(uploaded_file)
        if file_error:
            return Response(
                {
                    "detail": file_error,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        file_entries = self._build_file_entries(request, [prepared_file])
        parsed_map = self._run_remote_ocr_and_classify(file_entries)
        document, error_doc = self._persist_document(request, file_entries[0], parsed_map)
        if error_doc:
            return Response(
                {
                    "detail": "OCR failed for this document. Please reupload.",
                    "error_documents": [error_doc],
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = self.get_serializer(document)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @swagger_auto_schema(
        method="post",
        manual_parameters=[
            openapi.Parameter(
                "file",
                openapi.IN_FORM,
                description="Single file upload",
                type=openapi.TYPE_FILE,
            ),
            openapi.Parameter(
                "files",
                openapi.IN_FORM,
                description="Multiple files (repeat field)",
                type=openapi.TYPE_FILE,
                collection_format="multi",
            ),
            openapi.Parameter(
                "title",
                openapi.IN_FORM,
                description="Optional title for single upload",
                type=openapi.TYPE_STRING,
                required=False,
            ),
        ],
    )
    @action(detail=False, methods=["get", "post"], url_path="upload", serializer_class=DocumentUploadSerializer)
    def upload(self, request, *args, **kwargs):
        if request.method == "GET":
            return Response({"detail": "Use POST with file or files."})
        files = request.FILES.getlist("files")
        if not files:
            single_file = request.FILES.get("file")
            if single_file:
                files = [single_file]

        if not files:
            return Response({"detail": "No files provided."}, status=status.HTTP_400_BAD_REQUEST)

        prepared_files = []
        invalid_files = []
        for file in files:
            prepared_file, file_error = self._prepare_upload_file(file)
            if file_error:
                invalid_files.append({"name": file.name, "error": file_error})
            else:
                prepared_files.append(prepared_file)
        if invalid_files:
            return Response(
                {
                    "detail": "One or more files failed validation.",
                    "invalid_files": invalid_files,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        file_entries = self._build_file_entries(request, prepared_files)
        parsed_map = self._run_remote_ocr_and_classify(file_entries)

        created_documents = []
        error_documents = []
        processing_debug = []
        for entry in file_entries:
            try:
                parsed_content = parsed_map.get(entry["file_id"], {})
                logger.info(
                    "[Upload] %s -> source=%s cache_hit=%s",
                    entry["safe_name"],
                    parsed_content.get("processing_source", "unknown"),
                    parsed_content.get("cache_hit", False),
                )
                processing_debug.append(
                    {
                        "title": entry.get("title") or entry.get("safe_name"),
                        "safe_name": entry.get("safe_name"),
                        "processing_source": parsed_content.get("processing_source", "unknown"),
                        "cache_hit": bool(parsed_content.get("cache_hit", False)),
                        "cache_name": parsed_content.get("cache_name", ""),
                        "error": parsed_content.get("error"),
                    }
                )
                document, error_doc = self._persist_document(request, entry, parsed_map)
                if document:
                    created_documents.append(document)
                if error_doc:
                    error_documents.append(error_doc)
            except Exception as e:
                return Response(
                    {"detail": f"Error processing file {entry.get('safe_name')}: {str(e)}"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        #document id return karo from first step takay next may usko use kren for classification
        serializer = DocumentSerializer(created_documents, many=True, context={"request": request})
        return Response(
            {
                "documents": serializer.data,
                "error_documents": error_documents,
                "processing_debug": processing_debug,
            },
            status=status.HTTP_201_CREATED,
        )

    def _build_file_entries(self, request, files):
        entries = []
        for uploaded_file in files:
            safe_name = os.path.basename(uploaded_file.name)
            storage_path = f"documents/{request.user.id}/{safe_name}"
            saved_path = default_storage.save(storage_path, uploaded_file)

            try:
                full_path = default_storage.path(saved_path)
            except Exception:
                full_path = saved_path

            entries.append(
                {
                    "file_id": uuid4().hex,
                    "user_id": request.user.id,
                    "username": request.user.username,
                    "safe_name": safe_name,
                    "saved_path": saved_path,
                    "full_path": full_path,
                    "title": request.data.get("title") or safe_name,
                }
            )
        return entries

    def _is_allowed_upload_file(self, filename):
        _, ext = os.path.splitext(filename or "")
        return ext.lower() in ALLOWED_UPLOAD_SUFFIXES

    def _prepare_upload_file(self, uploaded_file):
        if not self._is_allowed_upload_file(uploaded_file.name):
            return None, (
                "Unsupported file type. Allowed types are: "
                "bmp, dib, jpeg, jpg, png, webp, pbm, pgm, ppm, pnm, sr, ras, tiff, tif, pdf."
            )

        _, ext = os.path.splitext(uploaded_file.name or "")
        ext = ext.lower()

        if ext == ".pdf":
            return uploaded_file, None

        if ext == ".json":
            return uploaded_file, None

        try:
            current_pos = uploaded_file.tell()
        except Exception:
            current_pos = None

        try:
            uploaded_file.seek(0)
            compressed_file = self._compress_image_upload(uploaded_file)
            if compressed_file is None:
                return None, f"{uploaded_file.name} could not be compressed for upload."
            return compressed_file, None
        except (UnidentifiedImageError, OSError, ValueError) as exc:
            return None, f"{uploaded_file.name} could not be processed as an image: {str(exc)}"
        finally:
            try:
                uploaded_file.seek(current_pos or 0)
            except Exception:
                pass

    def _compress_image_upload(self, uploaded_file):
        max_dimension = 1500
        max_size_bytes = 300 * 1024

        with Image.open(uploaded_file) as image:
            original_width, original_height = image.size
            original_size = getattr(uploaded_file, "size", None)
            if original_size and original_size > max_size_bytes:
                logger.info(
                    "[UploadCompression] %s exceeds size rule: %s bytes > %s bytes",
                    uploaded_file.name,
                    original_size,
                    max_size_bytes,
                )
            if max(original_width, original_height) > max_dimension:
                logger.info(
                    "[UploadCompression] %s exceeds dimension rule: %sx%s > %s px max edge",
                    uploaded_file.name,
                    original_width,
                    original_height,
                    max_dimension,
                )

            base_image = image.copy()
            base_image.thumbnail((max_dimension, max_dimension), Image.Resampling.LANCZOS)
            logger.info(
                "[UploadCompression] %s thumbnail result: %sx%s",
                uploaded_file.name,
                base_image.width,
                base_image.height,
            )

            if base_image.mode in {"RGBA", "LA", "P"}:
                rgba_image = base_image.convert("RGBA")
                background = Image.new("RGB", rgba_image.size, (255, 255, 255))
                background.paste(rgba_image, mask=rgba_image.split()[-1])
                base_image = background
            elif base_image.mode != "RGB":
                base_image = base_image.convert("RGB")

            scale_factors = [1.0, 0.9, 0.8, 0.7, 0.6]
            quality_levels = [90, 80, 70, 60, 50, 40, 30, 20, 10]

            for scale in scale_factors:
                candidate = base_image
                if scale < 1.0:
                    width = max(1, int(candidate.width * scale))
                    height = max(1, int(candidate.height * scale))
                    candidate = candidate.resize((width, height), Image.Resampling.LANCZOS)
                    logger.info(
                        "[UploadCompression] %s scaled to %sx%s (scale=%.2f)",
                        uploaded_file.name,
                        candidate.width,
                        candidate.height,
                        scale,
                    )

                for quality in quality_levels:
                    buffer = io.BytesIO()
                    candidate.save(buffer, format="JPEG", quality=quality, optimize=True, progressive=True)
                    if buffer.tell() <= max_size_bytes:
                        base_name, _ = os.path.splitext(os.path.basename(uploaded_file.name or "upload.jpg"))
                        compressed_name = f"{base_name}.jpg"
                        logger.info(
                            "[UploadCompression] %s compressed successfully: %sx%s, quality=%s, size=%s bytes",
                            uploaded_file.name,
                            candidate.width,
                            candidate.height,
                            quality,
                            buffer.tell(),
                        )
                        buffer.seek(0)
                        return ContentFile(buffer.read(), name=compressed_name)

                logger.info(
                    "[UploadCompression] %s did not fit at scale %.2f after trying all quality levels",
                    uploaded_file.name,
                    scale,
                )

            return None

    def _run_remote_ocr_and_classify(self, file_entries):
        ocr_entries = [
            {
                "file_id": entry["file_id"],
                "user_id": entry.get("user_id"),
                "username": entry.get("username"),
                "file_path": entry["full_path"],
                "filename": entry["safe_name"],
                "safe_name": entry["safe_name"],
            }
            for entry in file_entries
        ]
        return parse_documents(ocr_entries)

    def _store_error_document(self, request, entry, reason):
        error_dir = f"error_documents/{request.user.id}"
        error_name = f"{uuid4().hex}_{entry['safe_name']}"
        target_path = f"{error_dir}/{error_name}"

        saved_error_path = entry.get("saved_path")
        try:
            if entry.get("full_path") and os.path.exists(entry["full_path"]):
                with open(entry["full_path"], "rb") as handle:
                    saved_error_path = default_storage.save(
                        target_path,
                        ContentFile(handle.read()),
                    )
        except Exception:
            saved_error_path = entry.get("saved_path")

        if saved_error_path and saved_error_path != entry.get("saved_path"):
            try:
                default_storage.delete(entry.get("saved_path"))
            except Exception:
                pass

        try:
            file_url = request.build_absolute_uri(f"/media/{saved_error_path}")
        except Exception:
            file_url = None

        return {
            "title": entry.get("title") or entry.get("safe_name"),
            "file_path": saved_error_path,
            "file_url": file_url,
            "error": reason,
        }

    def _persist_document(self, request, entry, parsed_map):
        parsed_content = parsed_map.get(entry["file_id"], {})
        logger.debug("[Persist] Parsed content for %s: %s", entry["safe_name"], parsed_content)

        error_reason = parsed_content.get("error")
        raw_text = parsed_content.get("raw_text", "")
        if error_reason:
            error_doc = self._store_error_document(
                request,
                entry,
                error_reason or "Empty OCR text",
            )
            return None, error_doc

        document = Document.objects.create(
            title=entry["title"],
            user_id=request.user,
            file_path=entry["saved_path"],
            raw_text=raw_text,
            extracted_text=parsed_content.get("extracted_text"),
            field_names=parsed_content.get("field_names"),
            identifier=parsed_content.get("identifier"),
        )
        # Run face extraction and text embeddings in parallel to reduce wall time.
        with ThreadPoolExecutor(max_workers=2) as executor:
            face_future = executor.submit(self._build_face_rows, document, entry["full_path"])
            text_future = executor.submit(self._build_text_embedding_rows, document)
            try:
                face_rows = face_future.result()
            except Exception:
                logger.exception("[Persist] Face extraction task failed")
                face_rows = []
            try:
                text_rows = text_future.result()
            except Exception:
                logger.exception("[Persist] Text embedding task failed")
                text_rows = []

        if face_rows:
            FaceEmbedding.objects.bulk_create(face_rows)
        if text_rows:
            TextEmbedding.objects.bulk_create(text_rows)
        return document, None



    def _build_text_embedding_rows(self, document):
        """
        Build text embedding rows without touching the database.
        """
        from ..agent.domain.text.text_embedder import embed_document_text, embed_field_names
        import json

        rows = []

        def _embed_raw():
            raw_text = document.raw_text
            if raw_text and raw_text.strip():
                try:
                    raw_chunks = embed_document_text(raw_text, embedding_type="raw")
                    return [
                        TextEmbedding(
                            document=document,
                            chunk_text=chunk_data["chunk_text"],
                            embedding=chunk_data["embedding"],
                            embedding_type="raw",
                        )
                        for chunk_data in raw_chunks
                    ]
                except Exception as e:
                    print(f"[TextEmbedding-raw] Failed for document {document.id}: {e}")
            return []

        def _embed_extracted():
            extracted = document.extracted_text
            if extracted:
                if isinstance(extracted, (dict, list)):
                    extracted_str = json.dumps(extracted, ensure_ascii=False)
                else:
                    extracted_str = str(extracted)

                if extracted_str.strip():
                    try:
                        ext_chunks = embed_document_text(extracted_str, embedding_type="extracted")
                        return [
                            TextEmbedding(
                                document=document,
                                chunk_text=chunk_data["chunk_text"],
                                embedding=chunk_data["embedding"],
                                embedding_type="extracted",
                            )
                            for chunk_data in ext_chunks
                        ]
                    except Exception as e:
                        print(f"[TextEmbedding-extracted] Failed for document {document.id}: {e}")
            return []

        def _embed_field():
            extracted = document.extracted_text
            field_names = document.field_names
            if not field_names and isinstance(extracted, dict):
                field_names = list(extracted.keys())

            if field_names:
                try:
                    field_chunks = embed_field_names(field_names)
                    return [
                        TextEmbedding(
                            document=document,
                            chunk_text=chunk_data["chunk_text"],
                            embedding=chunk_data["embedding"],
                            embedding_type="field",
                        )
                        for chunk_data in field_chunks
                    ]
                except Exception as e:
                    print(f"[TextEmbedding-field] Failed for document {document.id}: {e}")
            return []

        with ThreadPoolExecutor(max_workers=3) as executor:
            futures = [executor.submit(_embed_raw), executor.submit(_embed_extracted), executor.submit(_embed_field)]
            for future in futures:
                try:
                    rows.extend(future.result())
                except Exception:
                    logger.exception("[TextEmbedding] Parallel task failed")

        return rows

    def _build_face_rows(self, document, file_path):
        from deepface import DeepFace
        from ..model_cache import MODELS
        import numpy as np
        from pathlib import Path

        def to_uint8_image(face_array: np.ndarray) -> np.ndarray:
            """Convert face array (float 0-1 or uint8) to proper uint8 format."""
            arr = np.asarray(face_array)
            if arr.dtype.kind == "f" and arr.size > 0 and arr.max() <= 1.0:
                arr = arr * 255.0
            arr = np.clip(arr, 0, 255).astype("uint8")
            return arr

        model_name = os.getenv("DEEPFACE_MODEL")
        detector_backend = os.getenv("DEEPFACE_DETECTOR_BACKEND", "opencv")
        model = MODELS.get(model_name)

        if not model_name:
            return []

        # Prepare face sources: for PDFs convert pages to images, for images use directly
        faces_sources = []
        suffix = Path(file_path).suffix.lower()

        if suffix == ".pdf":
            try:
                from pdf2image import convert_from_path
                pages = convert_from_path(file_path)
                for page in pages:
                    faces_sources.append(np.array(page))
            except Exception:
                return []
        else:
            faces_sources.append(file_path)

        # Extract faces from all sources
        all_faces = []  # list of tuples (face_data, src_shape)
        for src in faces_sources:
            try:
                faces = DeepFace.extract_faces(
                    img_path=src,
                    detector_backend=detector_backend,
                    enforce_detection=False,
                )
            except Exception:
                continue

            # Get source shape for sanity checks
            src_shape = None
            try:
                if isinstance(src, np.ndarray):
                    src_shape = src.shape
                else:
                    with Image.open(src) as pil_img:
                        pil_img = pil_img.convert("RGB")
                        arr = np.asarray(pil_img)
                        src_shape = arr.shape
            except Exception:
                pass

            for f in faces:
                all_faces.append((f, src_shape))

        rows = []

        for face_data, src_shape in all_faces:
            face_array = face_data.get("face")
            if face_array is None:
                continue

            # Skip if this is the full image (no actual face detected)
            try:
                fa = np.asarray(face_array)
                if src_shape is not None:
                    fa_h, fa_w = fa.shape[0], fa.shape[1]
                    src_h, src_w = src_shape[0], src_shape[1]
                    # If face crop equals source or covers >90%, skip
                    if (fa_h == src_h and fa_w == src_w) or (fa_h * fa_w) / (src_h * src_w) > 0.9:
                        continue
            except Exception:
                pass

            try:
                face_uint8 = to_uint8_image(face_array)
                image = Image.fromarray(face_uint8)
            except Exception:
                continue

            buffer = io.BytesIO()
            image.save(buffer, format="JPEG")
            buffer.seek(0)
            filename = f"faces/{document.id}/{uuid4().hex}.jpg"
            try:
                saved_face_path = default_storage.save(filename, ContentFile(buffer.read()))
            except Exception:
                continue

            represent_kwargs = {
                "img_path": face_array,
                "model_name": model_name,
                "detector_backend": "skip",
                "enforce_detection": False,
            }

            try:
                if model is not None:
                    embedding_result = DeepFace.represent(model=model, **represent_kwargs)
                else:
                    embedding_result = DeepFace.represent(**represent_kwargs)
            except TypeError:
                embedding_result = DeepFace.represent(**represent_kwargs)
            except Exception:
                continue

            if not embedding_result:
                continue

            embedding = embedding_result[0].get("embedding")
            if not embedding:
                continue

            rows.append(
                FaceEmbedding(
                    document=document,
                    face_image=saved_face_path,
                    embedding=embedding,
                )
            )

        return rows

    def _is_duplicate(self, user_id, new_document):
        """
        Check if the new document is a duplicate of an existing one.
        Duplicates are determined by matching the identifier field value.
        """
        # Duplicate detection is temporarily disabled so HDBSCAN runs over all documents.
        # The identifier-based comparison is left here for re-enabling later.
        return False

    def _classify_documents(self, request, documents):
        """
        Classify documents into Duplicates, Known, and Unknown categories.
        """
        duplicates = []
        non_duplicates = []

        for doc in documents:
            if self._is_duplicate(request.user, doc):
                duplicates.append(doc)
            else:
                non_duplicates.append(doc)

        duplicates_response = {}
        for doc in duplicates:
            try:
                file_url = request.build_absolute_uri(f"/media/{doc.file_path}")
            except Exception:
                file_url = None
            duplicates_response[str(doc.id)] = {
                "id": doc.id,
                "file_url": file_url,
                "title": doc.title,
            }

        result = {
            "Duplicates": duplicates_response,
            "Known": {},
            "Unknown": {},
        }

        if non_duplicates:
            clustering_result = self._cluster_documents(request, non_duplicates)
            result["Known"] = clustering_result.get("Known", {})
            result["Unknown"] = clustering_result.get("Unknown", {})

        return result

    @swagger_auto_schema(
        method="post",
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            required=["document_ids"],
            properties={
                "document_ids": openapi.Schema(
                    type=openapi.TYPE_ARRAY,
                    items=openapi.Schema(type=openapi.TYPE_INTEGER),
                    description="List of document IDs returned from /upload/",
                ),
            },
        ),
    )
    @action(detail=False, methods=["post"], url_path="classify", parser_classes=[JSONParser])
    def classify(self, request):
        """
        Step 2: classify previously-uploaded documents.
        Accepts {"document_ids": [1, 2, 3]} and runs duplicate
        detection + clustering.
        """
        doc_ids = request.data.get("document_ids", [])
        if not doc_ids:
            return Response(
                {"detail": "No document_ids provided."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        documents = list(
            Document.objects.filter(id__in=doc_ids, user_id=request.user)
        )
        if not documents:
            return Response(
                {"detail": "No matching documents found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        result = self._classify_documents(request, documents)
        return Response(result, status=status.HTTP_200_OK)

    def _cluster_documents(self, request, documents):
        """
        Route to the correct clustering strategy:
        - First-time upload (no ClassificationOptions exist) → HDBSCAN
        - Subsequent uploads → nearest-center assignment
        """
        has_existing = ClassificationOption.objects.filter(
            user_id=request.user
        ).exists()

        if not has_existing:
            # First-time bulk upload → run HDBSCAN, return all as Unknown
            return cluster_initial(documents, TextEmbedding, request)
        else:
            # Subsequent uploads → compare against stored cluster centers
            return cluster_subsequent(
                documents,
                TextEmbedding,
                ClusterCenter,
                ClassificationOption,
                request.user,
                request,
            )
    
    @swagger_auto_schema(
        method="post",
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'Duplicates': openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    description="Duplicate documents (ignored during save)",
                    additional_properties=openapi.Schema(
                        type=openapi.TYPE_OBJECT,
                        properties={
                            'id': openapi.Schema(type=openapi.TYPE_INTEGER),
                            'file_url': openapi.Schema(type=openapi.TYPE_STRING),
                            'title': openapi.Schema(type=openapi.TYPE_STRING),
                        }
                    )
                ),
                'Known': openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    description="Known classifications with existing classification IDs as keys",
                    additional_properties=openapi.Schema(
                        type=openapi.TYPE_OBJECT,
                        properties={
                            'Name': openapi.Schema(type=openapi.TYPE_STRING, description="Classification name"),
                            'Description': openapi.Schema(type=openapi.TYPE_STRING, description="Classification description"),
                            'Files': openapi.Schema(
                                type=openapi.TYPE_ARRAY,
                                items=openapi.Schema(
                                    type=openapi.TYPE_OBJECT,
                                    properties={
                                        'id': openapi.Schema(type=openapi.TYPE_INTEGER, description="Document ID"),
                                        'file_path': openapi.Schema(type=openapi.TYPE_STRING),
                                        'title': openapi.Schema(type=openapi.TYPE_STRING),
                                    }
                                )
                            )
                        }
                    )
                ),
                'Unknown': openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    description="New classifications to be created",
                    additional_properties=openapi.Schema(
                        type=openapi.TYPE_OBJECT,
                        properties={
                            'Name': openapi.Schema(type=openapi.TYPE_STRING, description="Classification name"),
                            'Description': openapi.Schema(type=openapi.TYPE_STRING, description="Classification description"),
                            'Files': openapi.Schema(
                                type=openapi.TYPE_ARRAY,
                                items=openapi.Schema(
                                    type=openapi.TYPE_OBJECT,
                                    properties={
                                        'id': openapi.Schema(type=openapi.TYPE_INTEGER, description="Document ID"),
                                        'file_path': openapi.Schema(type=openapi.TYPE_STRING),
                                        'title': openapi.Schema(type=openapi.TYPE_STRING),
                                    }
                                )
                            )
                        }
                    )
                ),
            },
            example={
                "Duplicates": {
                    "61": {
                        "id": 61,
                        "file_url": "http://127.0.0.1:8000/media/documents/1/doc.pdf",
                        "title": "2026-ICPC Asia Topi Preliminary PC-MEDAL - Copy.pdf"
                    }
                },
                "Known": {
                    "1": {
                        "Name": "Cnic",
                        "Description": "ASDF",
                        "PrimaryField": "roll_no",
                        "Files": [
                            {"id": 61, "file_path": "documents/1/2026-ICPC Asia Topi Preliminary PC-MEDAL - Copy_PRTdJd4.pdf", "title": "2026-ICPC Asia Topi Preliminary PC-MEDAL - Copy.pdf"},
                            {"id": 64, "file_path": "documents/1/2026-ICPC Asia Topi Preliminary PC-MEDAL_B46bkWs.pdf", "title": "2026-ICPC Asia Topi Preliminary PC-MEDAL.pdf"},
                            {"id": 65, "file_path": "documents/1/2026-ICPC Asia Topi Preliminary PC-REGIONAL_CHAMPION_e4yArb2.pdf", "title": "2026-ICPC Asia Topi Preliminary PC-REGIONAL_CHAMPION.pdf"}
                        ]
                    }
                },
                "Unknown": {
                    "1": {
                        "Name": "Sensitive Docs",
                        "Description": "Contains SSN",
                        "PrimaryField": "ssn",
                        "Files": [
                            {"id": 62, "file_path": "documents/1/2026-ICPC Asia Topi Preliminary PC-PLACE_4VMDmpp.pdf", "title": "2026-ICPC Asia Topi Preliminary PC-PLACE.pdf"}
                        ]
                    },
                    "2": {
                        "Name": "Unclassified",
                        "Description": "Needs Review",
                        "Files": [
                            {"id": 63, "file_path": "documents/1/email_J7SStHT.pdf", "title": "email.pdf"},
                            {"id": 66, "file_path": "documents/1/Topi Proposal (1)_ycOwT7L.pdf", "title": "Topi Proposal (1).pdf"}
                        ]
                    }
                }
            }
        ),
        consumes=['application/json']
    )
    @action(detail=False, methods=["post"], url_path="save-classifications", parser_classes=[JSONParser])
    def save_classifications(self, request):
        """
        Save user-edited classifications from frontend.
        
        Request body should contain:
        - Duplicates: ignored
        - Known: {classification_id: {Name, Description, Files: [{id, file_path, title}]}}
        - Unknown: {index: {Name, Description, Files: [{id, file_path, title}]}}
        
        Returns:
            Success message with counts of created classifications
        """
        serializer = ClassificationSaveSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        data = serializer.validated_data

        error_documents = data.get("error_documents", [])
        
        # Ignore Duplicates completely
        known = data.get("Known", {})
        unknown = data.get("Unknown", {})
        
        known_count = 0
        unknown_count = 0
        new_classifications = 0
        
        # Process Known classifications (classification_option already exists)
        for classification_id, classification_data in known.items():
            try:
                classification_option = ClassificationOption.objects.get(
                    id=int(classification_id),
                    user_id=request.user
                )
            except ClassificationOption.DoesNotExist:
                continue
            
            files = classification_data.get("Files", [])
            for file_item in files:
                document_id = file_item.get("id")
                try:
                    document = Document.objects.get(id=document_id, user_id=request.user)
                except Document.DoesNotExist:
                    continue
                
                # Create DocumentClassification if it doesn't exist
                _, created = DocumentClassification.objects.get_or_create(
                    user_id=request.user,
                    document_id=document,
                    classification_option_id=classification_option
                )
                if created:
                    known_count += 1
        
        # Process Unknown classifications (need to create new ClassificationOption)
        for _, classification_data in unknown.items():
            name = classification_data.get("Name", "")
            description = classification_data.get("Description", "")
            
            # Create new ClassificationOption
            classification_option = ClassificationOption.objects.create(
                user_id=request.user,
                name=name,
                description=description
            )
            new_classifications += 1
            
            doc_ids_for_center = []
            files = classification_data.get("Files", [])
            for file_item in files:
                document_id = file_item.get("id")
                try:
                    document = Document.objects.get(id=document_id, user_id=request.user)
                except Document.DoesNotExist:
                    continue
                
                # Create DocumentClassification for the new classification
                DocumentClassification.objects.create(
                    user_id=request.user,
                    document_id=document,
                    classification_option_id=classification_option
                )
                unknown_count += 1
                doc_ids_for_center.append(document_id)

            # --- store cluster center for this new classification ---
            center = compute_cluster_center(doc_ids_for_center, TextEmbedding)
            if center:
                ClusterCenter.objects.update_or_create(
                    classification_option=classification_option,
                    defaults={
                        "user_id": request.user,
                        "center_embedding": center,
                    },
                )

        # --- also store / update cluster centers for Known groups ---
        # Recompute center from ALL documents in this classification
        # (not just the ones in this request) so the center stays accurate
        for classification_id, classification_data in known.items():
            try:
                classification_option = ClassificationOption.objects.get(
                    id=int(classification_id), user_id=request.user
                )
            except ClassificationOption.DoesNotExist:
                continue
            all_doc_ids = list(
                DocumentClassification.objects.filter(
                    classification_option_id=classification_option,
                    user_id=request.user,
                ).values_list("document_id", flat=True)
            )
            center = compute_cluster_center(all_doc_ids, TextEmbedding)
            if center:
                ClusterCenter.objects.update_or_create(
                    classification_option=classification_option,
                    defaults={
                        "user_id": request.user,
                        "center_embedding": center,
                    },
                )

        deleted_errors = 0
        if error_documents:
            prefix = f"error_documents/{request.user.id}/"
            for path in error_documents:
                if not path or not path.startswith(prefix):
                    continue
                try:
                    default_storage.delete(path)
                    deleted_errors += 1
                except Exception:
                    pass

        return Response({
            "detail": "Classifications saved successfully",
            "known_links_created": known_count,
            "new_classifications": new_classifications,
            "unknown_links_created": unknown_count,
            "error_documents_deleted": deleted_errors,
        }, status=status.HTTP_200_OK)
