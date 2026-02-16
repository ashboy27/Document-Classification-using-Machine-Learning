"""
OCR Processing Module
Handles text extraction from images using PaddleOCR.
"""
import os
from pathlib import Path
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
            
        print("Initializing PaddleOCR...")
        
        # Build kwargs for PaddleOCR, only including supported parameters
        ocr_kwargs = {}
        
        # Try to initialize with minimal parameters for compatibility
        try:
            # Try with use_angle_cls and lang
            self.ocr = PaddleOCR(
                use_angle_cls=use_angle_cls,
                lang=lang
            )
        except TypeError as e:
            # If that fails, try with just lang
            try:
                self.ocr = PaddleOCR(lang=lang)
            except TypeError:
                # If that fails too, try with no parameters
                self.ocr = PaddleOCR()
        
        OCRProcessor._initialized = True
        print("PaddleOCR initialized successfully")
    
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
            
            # Debug: Print result structure
            print(f"OCR Result type: {type(result)}")
            if result:
                print(f"OCR Result length: {len(result) if hasattr(result, '__len__') else 'N/A'}")
                if isinstance(result, list) and len(result) > 0:
                    print(f"OCR Result[0] type: {type(result[0])}")
                    if result[0]:
                        print(f"OCR Result[0] length: {len(result[0]) if hasattr(result[0], '__len__') else 'N/A'}")
            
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
            
            print(f"Extracted text from {Path(image_path).name}: {len(full_text)} characters")
            if len(full_text) > 0:
                print(f"First 100 chars: {full_text[:100]}")
            return full_text.strip()
            
        except Exception as e:
            print(f"Error extracting text from {image_path}: {str(e)}")
            import traceback
            traceback.print_exc()
            return ""
    
    def process_document(self, image_path: str) -> Dict[str, Any]:
        """
        Process a single document and extract text.
        
        Args:
            image_path: Path to the document image
            
        Returns:
            Dictionary containing the raw extracted text
        """
        print(f"Processing document: {image_path}")
        extracted_text = self.extract_text_from_image(image_path)
        
        result = {
            "raw_text": extracted_text
        }
        
        return result
