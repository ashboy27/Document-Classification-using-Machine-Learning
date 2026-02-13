from rest_framework import serializers

from ..models import ClassificationOption


class ClassificationOptionSerializer(serializers.ModelSerializer):
    class Meta:
        model = ClassificationOption
        fields = "__all__"
        read_only_fields = ["id", "user_id"]
