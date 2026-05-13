#!/usr/bin/env python3
"""Standalone script to extract faces and update `FaceEmbedding` rows for a user.

Usage examples:
  python3 backend/scripts/fix_face_embeddings.py --user-id 10 --mode preview --limit 5
  python3 backend/scripts/fix_face_embeddings.py --username asharfinal2 --mode full

This script configures Django, locates documents for the user, extracts faces
using DeepFace, saves cropped face images to `media/faces/{document_id}/` and
creates `FaceEmbedding` rows in bulk.
"""

import argparse
import io
import os
from uuid import uuid4

from pathlib import Path
import sys


def main():
    parser = argparse.ArgumentParser(description="Fix face embeddings for a user")
    parser.add_argument("--user-id", type=int, help="User id to process")
    parser.add_argument("--username", type=str, help="Username to process")
    parser.add_argument("--mode", choices=("preview", "full"), default="preview")
    parser.add_argument("--limit", type=int, default=5, help="Limit for preview mode")
    args = parser.parse_args()

    # Setup Django environment
    project_root = Path(__file__).resolve().parents[1]
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    # Ensure the project root is on sys.path so `import config` works
    sys.path.insert(0, str(project_root))

    import django

    django.setup()

    from django.core.files.base import ContentFile
    from django.core.files.storage import default_storage
    from PIL import Image

    from backend.models import Document, FaceEmbedding, User

    try:
        if args.user_id:
            user = User.objects.get(id=args.user_id)
        elif args.username:
            user = User.objects.get(username=args.username)
        else:
            raise SystemExit("Provide --user-id or --username")
    except Exception as exc:
        raise SystemExit(f"User lookup failed: {exc}")

    print(f"Processing user {user.id} / {user.username} mode={args.mode}")

    if args.mode == "preview":
        docs = Document.objects.filter(user_id=user).order_by("-Timestamp")[: args.limit]
    else:
        docs = Document.objects.filter(user_id=user).order_by("Timestamp")

    total_created = 0
    for doc in docs:
        created = _extract_and_store_faces_for_document(doc)
        print(f"Document {doc.id}: created {created} face embeddings")
        total_created += created

    print(f"Total face embeddings created: {total_created}")


def _extract_and_store_faces_for_document(document) -> int:
    """Extract faces for a single Document and persist FaceEmbedding rows."""
    try:
        from deepface import DeepFace
    except Exception as exc:
        print("DeepFace import failed:", exc)
        return 0

    from backend.model_cache import MODELS
    from django.core.files.base import ContentFile
    from django.core.files.storage import default_storage
    from PIL import Image
    from backend.models import FaceEmbedding
    import numpy as np

    def to_uint8_image(face_array: np.ndarray) -> np.ndarray:
        arr = np.asarray(face_array)
        if arr.dtype.kind == "f" and arr.size > 0 and arr.max() <= 1.0:
            arr = arr * 255.0
        arr = np.clip(arr, 0, 255).astype("uint8")
        return arr
    import numpy as np
    from pathlib import Path

    model_name = os.getenv("DEEPFACE_MODEL")
    detector_backend = os.getenv("DEEPFACE_DETECTOR_BACKEND", "opencv")
    model = MODELS.get(model_name)

    # Resolve file path on disk if default_storage supports it
    file_path = document.file_path
    try:
        disk_path = default_storage.path(file_path)
    except Exception:
        disk_path = file_path

    faces_sources = []

    suffix = Path(disk_path).suffix.lower()

    # If PDF, convert pages to images first (requires pdf2image + poppler)
    if suffix == ".pdf":
        try:
            from pdf2image import convert_from_path
        except Exception as exc:
            print(f"pdf2image not available, install it and poppler (apt install poppler-utils): {exc}")
            return 0

        try:
            pages = convert_from_path(disk_path)
        except Exception as exc:
            print(f"PDF to image conversion failed for document {document.id}: {exc}")
            return 0

        for page in pages:
            faces_sources.append(np.array(page))
    else:
        # For image files provide the disk path directly
        faces_sources.append(disk_path)

    # Collect all face detections from each source (page or image)
    all_faces = []  # list of tuples (face_data, src_shape)
    for src in faces_sources:
        try:
            faces = DeepFace.extract_faces(img_path=src, detector_backend=detector_backend, enforce_detection=False)
        except Exception as exc:
            print(f"Failed to extract faces for document {document.id} (source {type(src)}): {exc}")
            continue

        # determine source shape (h, w, c) for later sanity checks
        src_shape = None
        try:
            if isinstance(src, (list, tuple)):
                arr = np.asarray(src)
                src_shape = arr.shape
            elif isinstance(src, np.ndarray):
                src_shape = src.shape
            else:
                # assume path-like
                from PIL import Image as PILImage

                with PILImage.open(src) as pil_img:
                    pil_img = pil_img.convert("RGB")
                    arr = np.asarray(pil_img)
                    src_shape = arr.shape
        except Exception:
            src_shape = None

        for f in faces:
            all_faces.append((f, src_shape))

    if not all_faces:
        return 0

    rows = []
    for face_data, src_shape in all_faces:
        face_array = face_data.get("face")
        if face_array is None:
            continue

        # sanity: skip if DeepFace returned the whole image (no detected face)
        try:
            fa = np.asarray(face_array)
            if src_shape is not None:
                # normalize shapes to (h, w) or (h, w, c)
                fa_h, fa_w = fa.shape[0], fa.shape[1]
                src_h, src_w = src_shape[0], src_shape[1]

                # if the face crop equals source size or covers most of it, skip
                if (fa_h == src_h and fa_w == src_w) or (fa_h * fa_w) / (src_h * src_w) > 0.9:
                    # likely no face detected, DeepFace returned full image
                    continue
        except Exception:
            pass

        try:
            face_uint8 = to_uint8_image(face_array)
            image = Image.fromarray(face_uint8)
        except Exception:
            continue

        buffer = io.BytesIO()
        image.save(buffer, format="JPEG")
        buffer.seek(0)
        filename = f"faces/{document.id}/{uuid4().hex}.jpg"
        try:
            saved_face_path = default_storage.save(filename, ContentFile(buffer.read()))
        except Exception as exc:
            print(f"Failed to save face image for doc {document.id}: {exc}")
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
        except Exception as exc:
            print(f"Embedding failed for doc {document.id}: {exc}")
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


if __name__ == "__main__":
    main()
