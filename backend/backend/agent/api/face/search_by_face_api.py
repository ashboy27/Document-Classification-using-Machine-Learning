from ...domain.face.search_by_face import search_documents_by_face


def search_by_face(
    file_path,
    Document,
    document_classifications,
    classification_options,
    FaceEmbedding,
    query_embedding=None,
):
    """
    API layer for face-based document search.

    Args:
        file_path (str): The path to the image/pdf file
        Document: Document model
        document_classifications: QuerySet of DocumentClassification objects
        classification_options: QuerySet of ClassificationOption objects

    Returns:
        list: Array of matching document info dicts
    """
    results = search_documents_by_face(
        file_path,
        Document,
        document_classifications,
        classification_options,
        FaceEmbedding,
        query_embedding=query_embedding,
    )
    return results
