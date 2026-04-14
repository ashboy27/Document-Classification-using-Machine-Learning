import os

from django.core.files.storage import default_storage
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from ..agent.api.parsing.document_parser_api import parse_document
from ..agent.api.face.face_extractor_api import extract_and_store_faces
from ..agent.api.clustering_api import cluster_initial, cluster_subsequent
from ..agent.domain.clustering import compute_cluster_center
from ..agent.api.text.text_embedding_extractor_api import extract_and_store_text_embeddings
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
from ..serializers.document import DocumentUploadSwaggerSerializer

class DocumentViewSet(viewsets.ModelViewSet):
    serializer_class = DocumentSerializer
    parser_classes = [MultiPartParser, FormParser]
    permission_classes = [IsAuthenticated]

    def get_serializer_class(self):
        if self.action == "upload" and getattr(self, "swagger_fake_view", False):
            return DocumentUploadSwaggerSerializer
        if self.action == "upload":
            return DocumentUploadSerializer
        return super().get_serializer_class()

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False) or not self.request.user.is_authenticated:
            return Document.objects.none()
        return Document.objects.filter(user_id=self.request.user).order_by("-Timestamp")

    def create(self, request, *args, **kwargs):
        uploaded_file = request.FILES.get("file")
        if not uploaded_file:
            return Response({"detail": "No file provided."}, status=status.HTTP_400_BAD_REQUEST)

        document = self._create_document_from_file(request, uploaded_file)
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
        print(f"Received {len(files)} files for upload from user {request.user.id}")
        created_documents = []
        for uploaded in files:
            try:
                document = self._create_document_from_file(request, uploaded)
                created_documents.append(document)
            except Exception as e:
                return Response(
                    {"detail": f"Error processing file {uploaded.name}: {str(e)}"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        #document id return karo from first step takay next may usko use kren for classification
        serializer = DocumentSerializer(created_documents, many=True, context={"request": request})
        return Response(
            {"documents": serializer.data},
            status=status.HTTP_201_CREATED,
        )

    def _create_document_from_file(self, request, uploaded_file):
        safe_name = os.path.basename(uploaded_file.name)
        storage_path = f"documents/{request.user.id}/{safe_name}"
        saved_path = default_storage.save(storage_path, uploaded_file)

        try:
            full_path = default_storage.path(saved_path)
        except Exception:
            full_path = saved_path
        print(f"Saved uploaded file to {full_path}")

        parsed_content = parse_document(full_path)
        
        print(f"Parsed content for {safe_name}: {parsed_content}")
        title = request.data.get("title") or safe_name
        document = Document.objects.create(
            title=title,
            user_id=request.user,
            file_path=saved_path,
            raw_text=parsed_content.get("raw_text", ""),
            extracted_text=parsed_content.get("extracted_text"),
            field_names=parsed_content.get("field_names"),
            identifier=parsed_content.get("identifier"),
        )
        extract_and_store_faces(document, full_path, FaceEmbedding)
        extract_and_store_text_embeddings(document, TextEmbedding)
        return document
   
    def _is_duplicate(self, user_id, new_document):
        """
        Check if the new document is a duplicate of an existing one.
        Duplicates are determined by matching the identifier field value.
        """
        if not new_document.identifier:
            return False

        existing_docs = Document.objects.filter(
            user_id=user_id, identifier=new_document.identifier
        ).exclude(id=new_document.id)

        for existing_doc in existing_docs:
            if existing_doc.extracted_text and isinstance(existing_doc.extracted_text, dict):
                new_extracted = new_document.extracted_text or {}
                if isinstance(new_extracted, dict):
                    if (
                        existing_doc.extracted_text.get(new_document.identifier)
                        == new_extracted.get(new_document.identifier)
                    ):
                        return True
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

        return Response({
            "detail": "Classifications saved successfully",
            "known_links_created": known_count,
            "new_classifications": new_classifications,
            "unknown_links_created": unknown_count
        }, status=status.HTTP_200_OK)
