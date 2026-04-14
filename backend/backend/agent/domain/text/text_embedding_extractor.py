import json

from .text_embedder import embed_document_text


def extract_and_store_text_embeddings(document, TextEmbedding):
    """
    Store raw and extracted text embeddings for a document.
    """
    raw_text = document.raw_text
    if raw_text and raw_text.strip():
        try:
            raw_chunks = embed_document_text(raw_text, embedding_type="raw")
            for chunk_data in raw_chunks:
                TextEmbedding.objects.create(
                    document=document,
                    chunk_text=chunk_data["chunk_text"],
                    embedding=chunk_data["embedding"],
                    embedding_type="raw",
                )
        except Exception as e:
            print(f"[TextEmbedding-raw] Failed for document {document.id}: {e}")

    extracted = document.extracted_text
    if extracted:
        if isinstance(extracted, (dict, list)):
            extracted_str = json.dumps(extracted, ensure_ascii=False)
        else:
            extracted_str = str(extracted)

        if extracted_str.strip():
            try:
                ext_chunks = embed_document_text(extracted_str, embedding_type="extracted")
                for chunk_data in ext_chunks:
                    TextEmbedding.objects.create(
                        document=document,
                        chunk_text=chunk_data["chunk_text"],
                        embedding=chunk_data["embedding"],
                        embedding_type="extracted",
                    )
            except Exception as e:
                print(f"[TextEmbedding-extracted] Failed for document {document.id}: {e}")
