from uuid import uuid4

from django.core.files.storage import default_storage
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema

from ..agent.api.face.search_by_face_api import search_by_face
from ..agent.api.text.search_by_text_api import search_by_text
from ..models import ClassificationOption, Document, DocumentClassification, FaceEmbedding, TextEmbedding
from ..serializers.search import SearchByFaceSerializer, SearchByTextSerializer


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
        temp_name = f"faces/queries/{uuid4().hex}_{uploaded_file.name}"
        temp_path = default_storage.save(temp_name, uploaded_file)
        file_path = default_storage.path(temp_path)
        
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
            )
        finally:
            default_storage.delete(temp_path)
        
        return Response(results, status=status.HTTP_200_OK)
