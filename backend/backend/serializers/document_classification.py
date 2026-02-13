from rest_framework import serializers

from ..models import DocumentClassification


class DocumentClassificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = DocumentClassification
        fields = "__all__"
        read_only_fields = ["id", "timestamp", "user_id"]
