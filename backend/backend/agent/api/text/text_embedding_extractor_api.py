from ...domain.text.text_embedding_extractor import (
    extract_and_store_text_embeddings as _extract_and_store_text_embeddings,
)


def extract_and_store_text_embeddings(document, TextEmbedding):
    """
    API layer for extracting text embeddings from a document.
    """
    return _extract_and_store_text_embeddings(document, TextEmbedding)
