
from typing import List, Dict, Any, Iterable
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


def _normalize_field_name(name: Any) -> str:
    if name is None:
        return ""
    value = str(name).strip().lower()
    if not value:
        return ""
    value = value.replace("_", " ")
    value = " ".join(value.split())
    return value


def _iter_field_names(field_names: Any) -> Iterable[str]:
    if field_names is None:
        return []
    if isinstance(field_names, dict):
        return list(field_names.keys())
    if isinstance(field_names, (list, tuple, set)):
        return list(field_names)
    return [field_names]


def embed_field_names(field_names: Any) -> List[Dict[str, Any]]:
    """
    Create a single embedding from normalized, sorted field names.
    """
    normalized = [_normalize_field_name(n) for n in _iter_field_names(field_names)]
    normalized = [n for n in normalized if n]
    if not normalized:
        return []

    normalized = sorted(set(normalized))
    joined = "\n".join(normalized)

    try:
        embedding = get_voyage_embedding(joined)
        return [{
            "chunk_text": joined,
            "embedding": embedding,
            "embedding_type": "field",
        }]
    except Exception as e:
        print(f"[TextEmbedder] Failed to embed field names: {e}")
        return []
