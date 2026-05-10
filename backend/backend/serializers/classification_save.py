from rest_framework import serializers


class FileItemSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    file_path = serializers.CharField(required=False)
    title = serializers.CharField()
    extracted_text = serializers.CharField(required=False, allow_blank=True)
    extracted_data = serializers.DictField(required=False)
    fields = serializers.ListField(required=False)


class ClassificationGroupSerializer(serializers.Serializer):
    Name = serializers.CharField(allow_blank=True, required=False)
    Description = serializers.CharField(allow_blank=True, required=False)
    PrimaryField = serializers.CharField(required=False, allow_blank=True)
    Reason = serializers.CharField(required=False, allow_blank=True)
    Files = FileItemSerializer(many=True)


class DuplicateItemSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    file_url = serializers.CharField()
    title = serializers.CharField()


class ClassificationSaveSerializer(serializers.Serializer):
    Duplicates = serializers.DictField(required=False, allow_empty=True)
    Known = serializers.DictField(required=False, allow_empty=True)
    Unknown = serializers.DictField(required=False, allow_empty=True)
    error_documents = serializers.ListField(
        child=serializers.CharField(),
        required=False,
        allow_empty=True,
    )
    
    def validate_Known(self, value):
        """Validate Known dict structure"""
        validated = {}
        for key, data in value.items():
            group_serializer = ClassificationGroupSerializer(data=data)
            if group_serializer.is_valid(raise_exception=True):
                validated[key] = group_serializer.validated_data
        return validated
    
    def validate_Unknown(self, value):
        """Validate Unknown dict structure"""
        validated = {}
        for key, data in value.items():
            group_serializer = ClassificationGroupSerializer(data=data)
            if group_serializer.is_valid(raise_exception=True):
                validated[key] = group_serializer.validated_data
        return validated

