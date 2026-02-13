def search_documents_by_text(text, Document, document_classifications, classification_options):
    """
    Dummy search function that searches documents by text.
    
    Args:
        text (str): The search text
        Document: Document model
        document_classifications: QuerySet of DocumentClassification objects
        classification_options: QuerySet of ClassificationOption objects
    
    Returns:
        list: Array of matching document info dicts with id, file_path, title
    """
    result = [
        {"id": 1, "file_path": "documents/1/doc1.pdf", "title": "Document 1"},
        {"id": 3, "file_path": "documents/1/doc3.pdf", "title": "Document 3"},
    ]
    return result
