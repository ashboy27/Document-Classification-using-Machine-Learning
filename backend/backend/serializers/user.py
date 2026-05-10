from rest_framework import serializers

from ..models import User


class UserSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True)

    class Meta:
        model = User
        fields = ["id", "username", "email", "password"]
        extra_kwargs = {
            "password": {"write_only": True}
        }

    def create(self, validated_data):
        user = User.objects.create_user(
            username=validated_data["username"],
            email=validated_data["email"],
            password=validated_data["password"]
        )
        return user

    def validate_username(self, value):
        # Enforce Django's username rules: 3-150 chars and allowed characters
        import re

        if not (3 <= len(value) <= 150):
            raise serializers.ValidationError("Username must be between 3 and 150 characters.")

        if not re.match(r"^[\w.@+-]+$", value):
            raise serializers.ValidationError(
                "Username may contain only letters, numbers, and @/./+/-/_ characters."
            )

        if User.objects.filter(username=value).exists():
            raise serializers.ValidationError("This username is already taken.")

        return value

    def validate_email(self, value):
        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return value
