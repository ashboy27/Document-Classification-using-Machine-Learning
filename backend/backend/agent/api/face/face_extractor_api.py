from ...domain.face.face_extractor import extract_and_store_faces as _extract_and_store_faces


def extract_and_store_faces(document, file_path, FaceEmbedding):
    """
    API layer for extracting faces from a document and persisting embeddings.
    """
    return _extract_and_store_faces(document, file_path, FaceEmbedding)
