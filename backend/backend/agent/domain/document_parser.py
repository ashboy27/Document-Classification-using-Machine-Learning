"""
Document Parser Module
Integrates OCR and LLM classification for document processing.
"""
from .ocr_processor import OCRProcessor
from .llm_classifier import LLMClassifier


def get_parsed_document(file_path):
    """
    Parses the document at the given file path and extracts text content using OCR and LLM.
    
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
    try:
        # Initialize OCR processor (singleton pattern)
        ocr_processor = OCRProcessor()
        
        # Extract text from document using OCR
        ocr_result = ocr_processor.process_document(file_path)
        
        # Initialize LLM classifier (singleton pattern)
        llm_classifier = LLMClassifier(temperature=0)
        
        # Classify the document using LLM
        classified_result = llm_classifier.classify_document(ocr_result)
        
        return classified_result
        
    except Exception as e:
        print(f"Error parsing document {file_path}: {str(e)}")
        # Return a minimal structure on error
        return {
            "raw_text": "",
            "extracted_text": {},
            "field_names": [],
            "identifier": "",
            "error": str(e)
        }