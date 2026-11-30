from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from ..models import DocumentClassification
from ..serializers import DocumentClassificationSerializer


class DocumentClassificationViewSet(viewsets.ModelViewSet):
    serializer_class = DocumentClassificationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False) or not self.request.user.is_authenticated:
            return DocumentClassification.objects.none()
        return DocumentClassification.objects.filter(user_id=self.request.user).order_by("-timestamp")

    def perform_create(self, serializer):
        serializer.save(user_id=self.request.user)
