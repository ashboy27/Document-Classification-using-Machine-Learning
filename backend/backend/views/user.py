from rest_framework import viewsets
from rest_framework.response import Response
from rest_framework.exceptions import APIException

from ..models import User
from ..serializers import UserSerializer


class UserViewSet(viewsets.ModelViewSet):
    queryset = User.objects.all().order_by("id")
    serializer_class = UserSerializer

    def create(self, request, *args, **kwargs):
        """
        Override create to ensure we don't leak internal server errors to the client.
        Validation errors from the serializer are returned as-is (friendly),
        but unexpected exceptions are caught and a generic message is returned.
        """
        try:
            return super().create(request, *args, **kwargs)
        except APIException:
            # Re-raise known DRF/API exceptions so they return proper 4xx responses
            raise
        except Exception as e:
            # Log the exception server-side but return a generic message to client
            try:
                import logging

                logging.exception("Error creating user: %s", e)
            except Exception:
                pass
            return Response({"detail": "Registration failed. Please try again later."}, status=500)
