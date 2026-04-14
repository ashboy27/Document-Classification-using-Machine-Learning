from ...domain.parsing.document_parser import get_parsed_document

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