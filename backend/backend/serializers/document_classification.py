from rest_framework import serializers

from ..models import DocumentClassification


class DocumentClassificationSerializer(serializers.ModelSerializer):
    classification_name = serializers.SerializerMethodField()

    def get_classification_name(self, obj):
        """Takay document view may return krdain mapping"""
        return obj.classification_option_id.name if obj.classification_option_id else None
    class Meta:
        model = DocumentClassification
        fields = "__all__"
        read_only_fields = ["id", "timestamp", "user_id"]
