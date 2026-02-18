from django.conf import settings
from django.db.models import Case, When
from pgvector.django import CosineDistance
from config.settings import get_voyage_embedding


def search_documents_by_text(
    text,
    Document,
    document_classifications,
    classification_options,
    TextEmbedding,
    top_k=10,
    distance_threshold=1.0,
):
    """
    Semantic search: embed the user's query, then find the closest
    document chunks via cosine distance on the TextEmbedding table.

    Args:
        text (str): The natural-language search query.
        Document: Document model class.
        document_classifications: QuerySet (currently unused, kept for API compat).
        classification_options: QuerySet (currently unused, kept for API compat).
        TextEmbedding: TextEmbedding model class.
        top_k (int): Max results to return.
        distance_threshold (float): Maximum cosine distance (lower = more similar).

    Returns:
        list[dict]: Matching documents with id, file_path, title.
    """
    # 1. Generate an embedding for the query
    query_embedding = get_voyage_embedding(text)
    if not query_embedding:
        return []

    embedding_dim = getattr(settings, "TEXT_EMBEDDING_DIM", 768)
    if len(query_embedding) != embedding_dim:
        raise ValueError(
            f"Query embedding dim {len(query_embedding)} != settings {embedding_dim}."
        )

    chunk_qs = (
        TextEmbedding.objects.filter(embedding__isnull=False)
        .annotate(distance=CosineDistance("embedding", query_embedding))
        .order_by("distance")
    )

    if distance_threshold is not None:
        chunk_qs = chunk_qs.filter(distance__lte=distance_threshold)

    chunk_qs = chunk_qs[: top_k * 3]
    document_ids = []
    visited = set()
    for chunk in chunk_qs:
        print(chunk.distance, chunk.chunk_text[:50])  # Debug: print distance and chunk preview
        doc_id = chunk.document_id
        if doc_id not in visited:
            visited.add(doc_id)
            document_ids.append(doc_id)
        if len(document_ids) >= top_k:
            break

    if not document_ids:
        return []
    ordering = Case(
        *[When(id=doc_id, then=pos) for pos, doc_id in enumerate(document_ids)]
    )
    documents = Document.objects.filter(id__in=document_ids).order_by(ordering)

    return [
        {"id": doc.id, "file_path": doc.file_path, "title": doc.title}
        for doc in documents
    ]
