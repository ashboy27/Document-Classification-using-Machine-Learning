import json
from concurrent.futures import ThreadPoolExecutor

from .text_embedder import embed_document_text, embed_field_names


def extract_and_store_text_embeddings(document, TextEmbedding):
    """
    Store raw and extracted text embeddings for a document.
    """
    rows = []

    def _embed_raw():
        raw_text = document.raw_text
        if raw_text and raw_text.strip():
            try:
                raw_chunks = embed_document_text(raw_text, embedding_type="raw")
                return [
                    TextEmbedding(
                        document=document,
                        chunk_text=chunk_data["chunk_text"],
                        embedding=chunk_data["embedding"],
                        embedding_type="raw",
                    )
                    for chunk_data in raw_chunks
                ]
            except Exception as e:
                print(f"[TextEmbedding-raw] Failed for document {document.id}: {e}")
        return []

    def _embed_extracted():
        extracted = document.extracted_text
        if extracted:
            if isinstance(extracted, (dict, list)):
                extracted_str = json.dumps(extracted, ensure_ascii=False)
            else:
                extracted_str = str(extracted)

            if extracted_str.strip():
                try:
                    ext_chunks = embed_document_text(extracted_str, embedding_type="extracted")
                    return [
                        TextEmbedding(
                            document=document,
                            chunk_text=chunk_data["chunk_text"],
                            embedding=chunk_data["embedding"],
                            embedding_type="extracted",
                        )
                        for chunk_data in ext_chunks
                    ]
                except Exception as e:
                    print(f"[TextEmbedding-extracted] Failed for document {document.id}: {e}")
        return []

    def _embed_field():
        extracted = document.extracted_text
        field_names = document.field_names
        if not field_names and isinstance(extracted, dict):
            field_names = list(extracted.keys())

        if field_names:
            try:
                field_chunks = embed_field_names(field_names)
                return [
                    TextEmbedding(
                        document=document,
                        chunk_text=chunk_data["chunk_text"],
                        embedding=chunk_data["embedding"],
                        embedding_type="field",
                    )
                    for chunk_data in field_chunks
                ]
            except Exception as e:
                print(f"[TextEmbedding-field] Failed for document {document.id}: {e}")
        return []

    with ThreadPoolExecutor(max_workers=3) as executor:
        futures = [executor.submit(_embed_raw), executor.submit(_embed_extracted), executor.submit(_embed_field)]
        for future in futures:
            rows.extend(future.result())

    if rows:
        TextEmbedding.objects.bulk_create(rows)
