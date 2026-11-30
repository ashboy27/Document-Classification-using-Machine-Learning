from rest_framework import serializers

from ..models import RequiredFieldConfig


class RequiredFieldConfigSerializer(serializers.ModelSerializer):
    classification_name = serializers.CharField(source="classification_option.name", read_only=True)

    class Meta:
        model = RequiredFieldConfig
        fields = "__all__"
        read_only_fields = ["id", "user_id", "classification_name"]
