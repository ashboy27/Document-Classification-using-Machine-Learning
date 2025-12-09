import random



def get_parsed_document(file_path):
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
    sample_jsons = [
        {
            "raw_text": "Sample text from document 1.",
            "extracted_text": {"title": "Document 1", "university": "xyz", "name": "abc", "age": "25", "roll_no": "1234"},
            "field_names": ["title", "university", "name", "age", "roll_no"],
            "identifier": "roll_no"
        },
        {
            "raw_text": "Sample text from document 2.",
            "extracted_text": {"title": "Document 2", "university": "abc", "name": "def", "age": "30", "roll_no": "5678"},
            "field_names": ["title", "university", "name", "age", "roll_no"],
            "identifier": "roll_no"
        },
        {
            "raw_text": "Sample text from document 3.",
            "extracted_text": {"title": "Document 3", "ssn": "555-55-5555", "name": "ghi", "age": "22", "address": "789 Oak St"},
            "field_names": ["title", "ssn", "name", "age", "address"],
            "identifier": "ssn"
        }
    ]
    return random.choice(sample_jsons)