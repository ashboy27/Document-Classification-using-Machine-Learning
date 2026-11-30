from rest_framework import serializers


class SearchByTextSerializer(serializers.Serializer):
    text = serializers.CharField(required=True, allow_blank=False)


class SearchByFaceSerializer(serializers.Serializer):
    file = serializers.FileField(required=True)


class SearchResultSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    file_path = serializers.CharField()
    title = serializers.CharField()
