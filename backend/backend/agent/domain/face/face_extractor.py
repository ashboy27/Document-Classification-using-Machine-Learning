import io
import os
from uuid import uuid4

import numpy as np
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from PIL import Image


def _to_uint8_image(face_array):
    face_np = np.asarray(face_array)
    if face_np.size == 0:
        return None

    face_np = np.nan_to_num(face_np)
    if face_np.dtype.kind == "f":
        max_val = float(face_np.max()) if face_np.size > 0 else 0.0
        min_val = float(face_np.min()) if face_np.size > 0 else 0.0
        if min_val >= 0.0 and max_val <= 1.0:
            face_np = face_np * 255.0
        elif min_val >= -1.0 and max_val <= 1.0:
            face_np = ((face_np + 1.0) * 127.5)

    face_np = np.clip(face_np, 0, 255).astype("uint8")
    if face_np.ndim == 2:
        return face_np
    if face_np.ndim == 3 and face_np.shape[2] in (3, 4):
        return face_np
    return None


def extract_and_store_faces(document, file_path, FaceEmbedding):
    from deepface import DeepFace
    from ....model_cache import MODELS

    model_name = (os.getenv("DEEPFACE_MODEL") or "").strip().strip("\"'")
    detector_backend = os.getenv("DEEPFACE_DETECTOR_BACKEND", "opencv")
    model = MODELS.get(model_name)

    if not model_name:
        return

    try:
        faces = DeepFace.extract_faces(
            img_path=file_path,
            detector_backend=detector_backend,
            enforce_detection=False,
            normalize_face=False,
        )
    except Exception:
        return

    for face_data in faces:
        face_array = face_data.get("face")
        if face_array is None:
            continue

        confidence = face_data.get("confidence")
        if confidence is not None and confidence < 0.5:
            continue

        try:
            face_np = _to_uint8_image(face_array)
            if face_np is None:
                continue
            image = Image.fromarray(face_np)
        except Exception:
            continue

        represent_kwargs = {
            "img_path": face_np,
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

        buffer = io.BytesIO()
        image.save(buffer, format="JPEG")
        buffer.seek(0)
        filename = f"faces/{document.id}/{uuid4().hex}.jpg"
        saved_face_path = default_storage.save(filename, ContentFile(buffer.read()))

        FaceEmbedding.objects.create(
            document=document,
            face_image=saved_face_path,
            embedding=embedding,
        )
