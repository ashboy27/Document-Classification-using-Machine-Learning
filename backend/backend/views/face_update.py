import io
import os
from uuid import uuid4

from PIL import Image
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from ..models import Document, FaceEmbedding


class UpdateFaceEmbeddingsView(APIView):
    """
    POST endpoint to update face embeddings for documents of a given user.

    Body (JSON):
      - user_id: integer (required)
      - mode: "preview" (first N documents) or "full" (all documents). Default: "preview"
      - limit: integer for preview mode, default 5

    Only authenticated staff users are allowed to run this endpoint.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request, *args, **kwargs):
        if not request.user.is_staff and not request.user.is_superuser:
            return Response({"detail": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)

        user_id = request.data.get("user_id")
        if not user_id:
            return Response({"detail": "user_id is required"}, status=status.HTTP_400_BAD_REQUEST)

        mode = request.data.get("mode", "preview")
        limit = int(request.data.get("limit", 5))

        try:
            if mode == "preview":
                created = process_first_n_documents(int(user_id), n=limit)
            else:
                created = process_all_documents(int(user_id))
        except Exception as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        return Response({"created_face_embeddings": created}, status=status.HTTP_200_OK)


def _extract_and_store_faces_for_document(document) -> int:
    """Extract faces from a document's file, store face images under media/faces/,
    create FaceEmbedding objects and save them. Returns number of embeddings created.
    """
    from deepface import DeepFace
    from ..model_cache import MODELS

    model_name = os.getenv("DEEPFACE_MODEL")
    detector_backend = os.getenv("DEEPFACE_DETECTOR_BACKEND", "opencv")
    model = MODELS.get(model_name)

    # Resolve file path on disk if possible
    file_path = document.file_path
    try:
        disk_path = default_storage.path(file_path)
    except Exception:
        disk_path = file_path

    try:
        faces = DeepFace.extract_faces(
            img_path=disk_path,
            detector_backend=detector_backend,
            enforce_detection=False,
        )
    except Exception:
        return 0

    rows = []
    for face_data in faces:
        face_array = face_data.get("face")
        if face_array is None:
            continue

        try:
            image = Image.fromarray(face_array.astype("uint8"))
        except Exception:
            continue

        buffer = io.BytesIO()
        image.save(buffer, format="JPEG")
        buffer.seek(0)
        filename = f"faces/{document.id}/{uuid4().hex}.jpg"
        try:
            saved_face_path = default_storage.save(filename, ContentFile(buffer.read()))
        except Exception:
            continue

        represent_kwargs = {
            "img_path": face_array,
            "model_name": model_name,
            "detector_backend": "skip",
            "enforce_detection": False,
        }

        try:
            if model is not None:
                embedding_result = DeepFace.represent(model=model, **represent_kwargs)
            else:
                embedding_result = DeepFace.represent(**represent_kwargs)
        except TypeError:
            embedding_result = DeepFace.represent(**represent_kwargs)
        except Exception:
            continue

        if not embedding_result:
            continue

        embedding = embedding_result[0].get("embedding")
        if not embedding:
            continue

        rows.append(
            FaceEmbedding(document=document, face_image=saved_face_path, embedding=embedding)
        )

    if rows:
        FaceEmbedding.objects.bulk_create(rows)

    return len(rows)


def process_first_n_documents(user_id: int, n: int = 5) -> int:
    """Process only the first `n` documents for the given user. Returns number of embeddings created."""
    docs = Document.objects.filter(user_id__id=user_id).order_by("Timestamp")[:n]
    total = 0
    for doc in docs:
        total += _extract_and_store_faces_for_document(doc)
    return total


def process_all_documents(user_id: int) -> int:
    """Process all documents for the given user. Returns number of embeddings created."""
    docs = Document.objects.filter(user_id__id=user_id).order_by("Timestamp")
    total = 0
    for doc in docs:
        total += _extract_and_store_faces_for_document(doc)
    return total
