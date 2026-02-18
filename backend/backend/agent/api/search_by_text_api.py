from ..domain.search_by_text import search_documents_by_text


def search_by_text(text, Document, document_classifications, classification_options, TextEmbedding):
    """
    API layer for text-based document search.
    
    Args:
        text (str): The search text
        Document: Document model
        document_classifications: QuerySet of DocumentClassification objects
        classification_options: QuerySet of ClassificationOption objects
        TextEmbedding: TextEmbedding model
    
    Returns:
        list: Array of matching document info dicts
    """
    results = search_documents_by_text(
        text, Document, document_classifications, classification_options, TextEmbedding
    )
    return results
