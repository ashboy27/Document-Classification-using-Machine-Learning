from rest_framework import serializers

from ..models import RequiredFieldConfig


class RequiredFieldConfigSerializer(serializers.ModelSerializer):
    class Meta:
        model = RequiredFieldConfig
        fields = "__all__"
        read_only_fields = ["id", "user_id"]
