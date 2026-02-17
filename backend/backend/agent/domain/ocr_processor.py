"""
OCR Processing Module
Handles text extraction from images using PaddleOCR.
"""
import os
from typing import Dict, Any

# Disable oneDNN to avoid compatibility issues on Windows
os.environ['FLAGS_use_mkldnn'] = '0'
os.environ['PADDLEOCR_USE_ONNX'] = '0'

from paddleocr import PaddleOCR


class OCRProcessor:
    """OCR processor using PaddleOCR for text extraction from images."""
    
    _instance = None
    _initialized = False
    
    def __new__(cls):
        """Singleton pattern to avoid reinitializing PaddleOCR multiple times."""
        if cls._instance is None:
            cls._instance = super(OCRProcessor, cls).__new__(cls)
        return cls._instance
    
    def __init__(self, use_angle_cls=True, lang='en', use_gpu=False):
        """
        Initialize PaddleOCR processor.
        
        Args:
            use_angle_cls: Whether to use angle classification
            lang: Language for OCR (default: 'en')
            use_gpu: Whether to use GPU acceleration (not used if not supported)
        """
        # Only initialize once (singleton pattern)
        if OCRProcessor._initialized:
            return
        
        # Try to initialize with minimal parameters for compatibility
        try:
            # Try with use_angle_cls and lang
            self.ocr = PaddleOCR(
                use_angle_cls=use_angle_cls,
                lang=lang,
                show_log=False
            )
        except TypeError:
            # If that fails, try with just lang
            try:
                self.ocr = PaddleOCR(lang=lang, show_log=False)
            except TypeError:
                # If that fails too, try with no parameters
                self.ocr = PaddleOCR(show_log=False)
        
        OCRProcessor._initialized = True
    
    def extract_text_from_image(self, image_path: str) -> str:
        """
        Extract text from an image file.
        
        Args:
            image_path: Path to the image file
            
        Returns:
            Extracted text as a string
        """
        try:
            # PaddleOCR can work directly with image paths
            result = self.ocr.ocr(image_path)
            
            # Extract text from results
            # PaddleOCR returns different structures in different versions:
            # Old: [[[box], (text, confidence)], ...]
            # New: [[[[x,y],[x,y],...], (text, confidence)], ...]
            extracted_lines = []
            
            if result:
                # Handle list of results (most common)
                if isinstance(result, list):
                    # Some versions wrap in extra list
                    data = result[0] if result and len(result) > 0 else []
                    
                    if data and isinstance(data, list):
                        for line in data:
                            if line and len(line) >= 2:
                                # line structure: [bbox, (text, confidence)]
                                text_info = line[1]
                                if isinstance(text_info, tuple) and len(text_info) >= 1:
                                    text = text_info[0]  # Get text
                                    extracted_lines.append(str(text))
                                elif isinstance(text_info, str):
                                    extracted_lines.append(text_info)
            
            # Join all lines with newline
            full_text = '\n'.join(extracted_lines)
            
            return full_text.strip()
            
        except Exception as e:
            return ""
    
    def process_document(self, image_path: str) -> Dict[str, Any]:
        """
        Process a single document and extract text.
        
        Args:
            image_path: Path to the document image
            
        Returns:
            Dictionary containing the raw extracted text
        """
        extracted_text = self.extract_text_from_image(image_path)
        
        result = {
            "raw_text": extracted_text
        }
        
        return result
