<<<<<<< HEAD:backend/backend/agent/api/document_parser_api.py
from ..domain.document_parser import get_parsed_document, get_parsed_documents
=======
from ...domain.parsing.document_parser import get_parsed_document
>>>>>>> 3c4823f88dfae8f4fc865be2a2de772f1dfd8d62:backend/backend/agent/api/parsing/document_parser_api.py

def parse_document(file_path):
    """
    Parses the document at the given file path and extracts text content.
    
    Args:
        file_path (str): The path to the document file.
    returns (dict): A dictionary containing extracted text and metadata.
            {
                "raw_text": str,
                "extracted_text": dict,
                "field_names": list,
                "identifier": str
        }
    """
    
    parsed_content = get_parsed_document(file_path)
    return parsed_content


def parse_documents(file_entries):
    """
    Parses a list of document entries and extracts text + metadata.

    Args:
        file_entries (list): items with file_id and file_path.

    returns (dict): file_id -> parsed content
    """
    return get_parsed_documents(file_entries)