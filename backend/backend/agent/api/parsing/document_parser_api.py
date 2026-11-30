from ...domain.parsing.document_parser import get_parsed_document, get_parsed_documents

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