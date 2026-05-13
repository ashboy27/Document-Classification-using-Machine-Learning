from rest_framework import serializers

from ..models import Document


class DocumentSerializer(serializers.ModelSerializer):
    file = serializers.FileField(write_only=True, required=False)
    file_url = serializers.SerializerMethodField()

    class Meta:
        model = Document
        fields = "__all__"
        read_only_fields = ["id", "Timestamp", "user_id", "file_path"]

    raw_text = serializers.CharField(required=False, allow_blank=True, allow_null=True)

    def get_file_url(self, obj):
        request = self.context.get("request")
        if obj.file_path and request:
            return request.build_absolute_uri(f"/media/{obj.file_path}")
        return None


class DocumentListSerializer(serializers.ModelSerializer):
    file_url = serializers.SerializerMethodField()
    uploaded_at = serializers.DateTimeField(source="Timestamp", read_only=True)
    classification_name = serializers.CharField(read_only=True, required=False, allow_null=True)

    class Meta:
        model = Document
        fields = ["id", "title", "file_path", "file_url", "uploaded_at", "classification_name"]

    def get_file_url(self, obj):
        request = self.context.get("request")
        if obj.file_path and request:
            return request.build_absolute_uri(f"/media/{obj.file_path}")
        return None


class DocumentUploadSerializer(serializers.Serializer):
    file = serializers.FileField(required=False)
    files = serializers.ListField(
        child=serializers.FileField(),
        required=False,
        style={"base_template": "multiple_input.html"},
    )
    title = serializers.CharField(required=False, allow_blank=True)


class DocumentUploadSwaggerSerializer(serializers.Serializer):
    title = serializers.CharField(required=False, allow_blank=True)
