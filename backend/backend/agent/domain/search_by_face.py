def search_documents_by_face(file_path, Document, document_classifications, classification_options):
    """
    Dummy search function that searches documents by face from an image/pdf.
    
    Args:
        file_path (str): The path to the image/pdf file
        Document: Document model
        document_classifications: QuerySet of DocumentClassification objects
        classification_options: QuerySet of ClassificationOption objects
    
    Returns:
        list: Array of matching document info dicts with id, file_path, title
    """
    result = [
        {"id": 2, "file_path": "documents/1/doc2.pdf", "title": "Document 2"},
        {"id": 4, "file_path": "documents/1/doc4.pdf", "title": "Document 4"},
    ]
    return result
