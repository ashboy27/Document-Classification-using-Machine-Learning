from uuid import uuid4
import os
import io

from django.core.files.storage import default_storage
from django.core.files.base import ContentFile
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
import numpy as np
from PIL import Image

from ..agent.api.face.search_by_face_api import search_by_face
from ..agent.api.text.search_by_text_api import search_by_text
from ..models import ClassificationOption, Document, DocumentClassification, FaceEmbedding, TextEmbedding
from ..serializers.search import SearchByFaceSerializer, SearchByTextSerializer


def _to_uint8_image(face_array):
    arr = np.asarray(face_array)
    if arr.size == 0:
        return None
    arr = np.nan_to_num(arr)
    if arr.dtype.kind == "f":
        max_val = float(arr.max()) if arr.size > 0 else 0.0
        min_val = float(arr.min()) if arr.size > 0 else 0.0
        if min_val >= 0.0 and max_val <= 1.0:
            arr = arr * 255.0
        elif min_val >= -1.0 and max_val <= 1.0:
            arr = (arr + 1.0) * 127.5
    arr = np.clip(arr, 0, 255).astype("uint8")
    if arr.ndim == 2:
        return arr
    if arr.ndim == 3 and arr.shape[2] in (3, 4):
        return arr
    return None


def _extract_best_face_jpeg_bytes(file_path):
    from deepface import DeepFace

    detector_backend = os.getenv("DEEPFACE_DETECTOR_BACKEND", "opencv")

    try:
        faces = DeepFace.extract_faces(
            img_path=file_path,
            detector_backend=detector_backend,
            enforce_detection=False,
            normalize_face=False,
        )
    except Exception:
        return None

    best_face = None
    best_conf = -1.0
    for face_data in faces:
        face_arr = face_data.get("face")
        if face_arr is None:
            continue
        conf = float(face_data.get("confidence") or 0.0)
        if conf > best_conf:
            best_conf = conf
            best_face = face_arr

    if best_face is None:
        return None

    face_uint8 = _to_uint8_image(best_face)
    if face_uint8 is None:
        return None

    image = Image.fromarray(face_uint8)
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG")
    return buffer.getvalue()


class SearchViewSet(viewsets.ViewSet):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    @swagger_auto_schema(
        method="get",
        manual_parameters=[
            openapi.Parameter(
                "text",
                openapi.IN_QUERY,
                description="The search text",
                type=openapi.TYPE_STRING,
                required=True,
            ),
        ],
    )
    @action(detail=False, methods=["get"], url_path="by-text")
    def search_by_text_action(self, request):
        """
        Search documents by text.
        
        Query params:
            text (str): The search text
        
        Returns:
            list: Array of matching documents with id, file_path, title
        """
        text = request.query_params.get("text")
        if not text:
            return Response(
                {"detail": "text query parameter is required."},
                status=status.HTTP_400_BAD_REQUEST
            )

        document_classifications = DocumentClassification.objects.filter(
            user_id=request.user
        )
        classification_options = ClassificationOption.objects.filter(
            user_id=request.user
        )
        
        results = search_by_text(text, Document, document_classifications, classification_options, TextEmbedding)
        
        return Response(results, status=status.HTTP_200_OK)

    @swagger_auto_schema(
        method="post",
        manual_parameters=[
            openapi.Parameter(
                "file",
                openapi.IN_FORM,
                description="Document file (image/pdf) for face search",
                type=openapi.TYPE_FILE,
                required=True,
            ),
        ],
    )
    @action(detail=False, methods=["post"], url_path="by-face")
    def search_by_face_action(self, request):
        """
        Search documents by face from an image/pdf.
        
        Args:
            file (File): The image/pdf file
        
        Returns:
            list: Array of matching documents with id, file_path, title
        """
        serializer = SearchByFaceSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        uploaded_file = serializer.validated_data.get("file")
        original_filename = uploaded_file.name
        temp_name = f"faces/queries/{uuid4().hex}_{uploaded_file.name}"
        raw_query_path = default_storage.save(temp_name, uploaded_file)
        raw_query_abs_path = default_storage.path(raw_query_path)

        # Persist cropped face image for query/debug; prefer this over raw upload.
        face_bytes = _extract_best_face_jpeg_bytes(raw_query_abs_path)
        query_path = raw_query_path
        if face_bytes:
            face_name = f"faces/queries/{uuid4().hex}_face.jpg"
            query_path = default_storage.save(face_name, ContentFile(face_bytes))

        # Keep only cropped face in queries when available.
        if query_path != raw_query_path:
            default_storage.delete(raw_query_path)

        file_path = default_storage.path(query_path)
        
        document_classifications = DocumentClassification.objects.filter(
            user_id=request.user
        )
        classification_options = ClassificationOption.objects.filter(
            user_id=request.user
        )
        
        try:
            results = search_by_face(
                file_path,
                Document,
                document_classifications,
                classification_options,
                FaceEmbedding,
                user=request.user,
                original_filename=original_filename,
            )
        finally:
            keep_query_files = os.getenv("FACE_KEEP_QUERY_FILES", "false").lower() == "true"
            if not keep_query_files:
                default_storage.delete(query_path)
        
        return Response(results, status=status.HTTP_200_OK)
