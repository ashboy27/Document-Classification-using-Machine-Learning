
from typing import List, Dict, Any
from config.settings import get_voyage_embedding
_MAX_CHUNK_CHARS = 2500
_OVERLAP_CHARS = 1000 



def chunk_text(text: str, max_chars: int = _MAX_CHUNK_CHARS, overlap: int = _OVERLAP_CHARS) -> List[str]:

    if not text or not text.strip():
        return []

    text = text.strip()
    if len(text) <= max_chars:
        return [text]

    chunks: List[str] = []
    start = 0
    while start < len(text):
        end = start + max_chars

        if end < len(text):

            newline_pos = text.rfind("\n", start, end)
            if newline_pos > start:
                end = newline_pos + 1
            else:
                space_pos = text.rfind(" ", start, end)
                if space_pos > start:
                    end = space_pos + 1

        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        start = end - overlap if end < len(text) else end

    return chunks



def embed_document_text(raw_text: str, embedding_type: str = "raw") -> List[Dict[str, Any]]:
    """
    Chunk the document's text and generate an embedding for each chunk.

    Args:
        raw_text: the text to embed
        embedding_type: "raw" or "extracted" — stored alongside each result

    Returns a list of dicts:
        [
            { "chunk_text": "...", "embedding": [...], "embedding_type": "..."},
            ...
        ]
    """

    chunks = chunk_text(raw_text)
    if not chunks:
        return []

    results: List[Dict[str, Any]] = []
    for idx, chunk in enumerate(chunks):
        try:
            embedding = get_voyage_embedding(chunk)
            results.append({
                "chunk_text": chunk,
                "embedding": embedding,
                "embedding_type": embedding_type,
            })
        except Exception as e:
            print(f"[TextEmbedder] Failed to embed chunk {idx}: {e}")
            continue

    return results
