from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from ..models import ClassificationOption
from ..serializers import ClassificationOptionSerializer


class ClassificationOptionViewSet(viewsets.ModelViewSet):
    serializer_class = ClassificationOptionSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False) or not self.request.user.is_authenticated:
            return ClassificationOption.objects.none()
        return ClassificationOption.objects.filter(user_id=self.request.user).order_by("-id")

    def perform_create(self, serializer):
        serializer.save(user_id=self.request.user)
