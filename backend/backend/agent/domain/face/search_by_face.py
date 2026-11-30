import os
from pathlib import Path

from django.conf import settings
from django.db.models import Case, When
from pgvector.django import CosineDistance


def _extract_query_embedding(file_path: str):
    from ....model_cache import MODELS
    from deepface import DeepFace

    model_name = os.getenv("DEEPFACE_MODEL")
    detector_backend = os.getenv("DEEPFACE_DETECTOR_BACKEND", "opencv")
    model = MODELS.get(model_name)

    if model_name is None:
        raise ValueError("DEEPFACE_MODEL is not set.")

    represent_kwargs = {
        "img_path": file_path,
        "model_name": model_name,
        "detector_backend": detector_backend,
        "enforce_detection": False,
    }

    try:
        if model is not None:
            result = DeepFace.represent(model=model, **represent_kwargs)
        else:
            result = DeepFace.represent(**represent_kwargs)
    except TypeError:
        result = DeepFace.represent(**represent_kwargs)
    if not result:
        return None

    embedding = result[0].get("embedding")
    return embedding


def search_documents_by_face(
    file_path,
    Document,
    document_classifications,
    classification_options,
    FaceEmbedding,
    query_embedding=None,
    top_k=5,
    distance_threshold=0.35,
    original_filename=None,
    user=None,
):
    """
    Search documents by face from an image/pdf.

    Args:
        file_path (str): The path to the image/pdf file
        Document: Document model
        document_classifications: QuerySet of DocumentClassification objects
        classification_options: QuerySet of ClassificationOption objects
        FaceEmbedding: FaceEmbedding model
        query_embedding (list[float] | None): Optional precomputed embedding
        top_k (int): Number of candidates to return
        distance_threshold (float | None): Optional cosine distance threshold
        original_filename (str): Optional original filename
        user: Optional current user to filter results by

    Returns:
        list: Array of matching document info dicts with id, file_path, title
    """
    if query_embedding is None:
        resolved_path = str(Path(file_path))
        query_embedding = _extract_query_embedding(resolved_path)

    if not query_embedding:
        return []

    embedding_dim = getattr(settings, "FACE_EMBEDDING_DIM", 512)
    if len(query_embedding) != embedding_dim:
        raise ValueError(
            f"Embedding dimension {len(query_embedding)} does not match settings {embedding_dim}."
        )

    # Filter face embeddings by user's documents only
    face_qs = FaceEmbedding.objects.filter(embedding__isnull=False)
    if user:
        face_qs = face_qs.filter(document__user_id=user)
    
    face_qs = face_qs.annotate(
        distance=CosineDistance("embedding", query_embedding)
    ).order_by("distance")

    if distance_threshold is not None:
        face_qs = face_qs.filter(distance__lte=distance_threshold)

    face_qs = face_qs[:top_k]

    document_ids = []
    seen_ids = set()
    for face in face_qs:
        if face.document_id in seen_ids:
            continue
        seen_ids.add(face.document_id)
        document_ids.append(face.document_id)

    if not document_ids:
        return []

    ordering = Case(*[When(id=doc_id, then=pos) for pos, doc_id in enumerate(document_ids)])
    documents = Document.objects.filter(id__in=document_ids).order_by(ordering)

    results = [
        {"id": doc.id, "file_path": doc.file_path, "title": doc.title}
        for doc in documents
    ]
    
    return results
