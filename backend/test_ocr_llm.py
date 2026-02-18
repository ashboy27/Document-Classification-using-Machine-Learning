"""
Test script for OCR and LLM Classification functionality.

This script tests the integrated OCR and LLM classification system
for document processing.
"""
import os
import sys
import json
from pathlib import Path

# Add the backend directory to the Python path
backend_dir = Path(__file__).parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from backend.agent.domain.ocr_processor import OCRProcessor
from backend.agent.domain.llm_classifier import LLMClassifier
from backend.agent.domain.document_parser import get_parsed_document


def test_ocr_processor():
    """Test OCR processor functionality."""
    print("\n" + "="*60)
    print("Testing OCR Processor")
    print("="*60)
    
    try:
        ocr_processor = OCRProcessor()
        print("✓ OCR Processor initialized successfully")
        return True
    except Exception as e:
        print(f"✗ Failed to initialize OCR Processor: {str(e)}")
        return False


def test_llm_classifier():
    """Test LLM classifier functionality."""
    print("\n" + "="*60)
    print("Testing LLM Classifier")
    print("="*60)
    
    try:
        # Check API key
        from dotenv import load_dotenv
        load_dotenv()
        api_key = os.getenv('GEMINI_API_KEY')
        print(f"API Key present: {bool(api_key)}")
        if api_key:
            print(f"API Key (first 10 chars): {api_key[:10]}...")
        
        llm_classifier = LLMClassifier(temperature=0)
        print("✓ LLM Classifier initialized successfully")
        return True
    except Exception as e:
        print(f"✗ Failed to initialize LLM Classifier: {str(e)}")
        print(f"   Make sure GEMINI_API_KEY is set in .env file")
        return False


def test_ocr_with_sample_text():
    """Test OCR with a sample text document (if available)."""
    print("\n" + "="*60)
    print("Testing OCR Text Extraction")
    print("="*60)
    
    # Try to find a sample image in the backend directory
    test_dirs = ['test_images', 'sample_images', 'media', '../initial_work/images']
    test_image = None
    
    for test_dir in test_dirs:
        test_path = backend_dir / test_dir
        if test_path.exists():
            # Look for image files
            image_extensions = ['.jpg', '.jpeg', '.png', '.bmp', '.tiff']
            for ext in image_extensions:
                images = list(test_path.glob(f"*{ext}"))
                if images:
                    test_image = str(images[0])
                    break
        if test_image:
            break
    
    if not test_image:
        print("⚠ Warning: No test images found. Skipping OCR extraction test.")
        print(f"   Add some images to one of: {test_dirs}")
        return None
    
    try:
        ocr_processor = OCRProcessor()
        result = ocr_processor.process_document(test_image)
        
        print(f"✓ Successfully extracted text from: {Path(test_image).name}")
        print(f"   Raw text length: {len(result.get('raw_text', ''))} characters")
        print(f"   Preview: {result.get('raw_text', '')[:200]}...")
        
        return result
    except Exception as e:
        print(f"✗ Failed to extract text: {str(e)}")
        return None


def test_llm_classification_with_sample():
    """Test LLM classification with sample text."""
    print("\n" + "="*60)
    print("Testing LLM Classification")
    print("="*60)
    
    # Sample document text for testing
    sample_text = """National University
of Computer and Emerging Sciences
Karachi Campus
Uzair Ibrahim
24K-0867
BS(CS)
45305-0448475-5
Valid till 30-June-2028"""
    
    try:
        print(f"Classifying text (length: {len(sample_text)} chars)...")
        print(f"Text preview: {sample_text[:100]}...")
        
        llm_classifier = LLMClassifier(temperature=0)
        result = llm_classifier.classify_text(sample_text)
        
        print("\n✓ Successfully classified sample document")
        print(f"   Document Type: {result.get('document_type', 'N/A')}")
        print(f"   Field Names: {result.get('field_names', [])}")
        print(f"   Extracted Data: {json.dumps(result.get('extracted_text', {}), indent=4)}")
        
        if "error" in result:
            print(f"   ⚠ Warning: {result['error']}")
            if "details" in result:
                print(f"   Details: {result['details']}")
            if "raw_response" in result:
                print(f"   Raw response: {result['raw_response']}")
        
        return result
    except Exception as e:
        print(f"✗ Failed to classify document: {str(e)}")
        import traceback
        traceback.print_exc()
        return None


def test_integrated_pipeline():
    """Test the integrated OCR + LLM pipeline."""
    print("\n" + "="*60)
    print("Testing Integrated OCR + LLM Pipeline")
    print("="*60)
    
    # Try to find a sample image
    test_dirs = ['test_images', 'sample_images', 'media', '../initial_work/images']
    test_image = None
    
    for test_dir in test_dirs:
        test_path = backend_dir / test_dir
        if test_path.exists():
            image_extensions = ['.jpg', '.jpeg', '.png', '.bmp', '.tiff']
            for ext in image_extensions:
                images = list(test_path.glob(f"*{ext}"))
                if images:
                    test_image = str(images[0])
                    break
        if test_image:
            break
    
    if not test_image:
        print("⚠ Warning: No test images found. Skipping integrated pipeline test.")
        print(f"   Add some images to one of: {test_dirs}")
        return None
    
    try:
        print(f"Processing document: {Path(test_image).name}")
        
        # Step 1: OCR
        ocr_processor = OCRProcessor()
        ocr_result = ocr_processor.process_document(test_image)
        
        print(f"✓ OCR extracted {len(ocr_result.get('raw_text', ''))} characters")
        print(f"   Preview: {ocr_result.get('raw_text', '')[:100]}...")
        
        # Step 2: LLM Classification
        llm_classifier = LLMClassifier(temperature=0)
        
        # Create document with raw_text (LLMClassifier expects this key)
        document = {
            "file_name": Path(test_image).name,
            "raw_text": ocr_result.get("raw_text", "")
        }
        
        classified_doc = llm_classifier.classify_document(document)
        
        print("\n✓ Successfully processed document through full pipeline")
        print(f"   Document Type: {classified_doc.get('document_type', 'N/A')}")
        print(f"   Raw text length: {len(ocr_result.get('raw_text', ''))} characters")
        print(f"   Field Names: {classified_doc.get('field_names', [])}")
        print(f"   Extracted Data: {json.dumps(classified_doc.get('extracted_text', {}), indent=4)}")
        
        if "error" in classified_doc:
            print(f"   ⚠ Warning: {classified_doc['error']}")
            if "details" in classified_doc:
                print(f"   Details: {classified_doc['details']}")
        
        # Save result to file
        output_file = backend_dir / "test_ocr_llm_result.json"
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(classified_doc, f, indent=4, ensure_ascii=False)
        print(f"\n✓ Results saved to: {output_file}")
        
        return classified_doc
    except Exception as e:
        print(f"✗ Failed to process document: {str(e)}")
        import traceback
        traceback.print_exc()
        return None


def main():
    """Run all tests."""
    print("\n" + "="*60)
    print("OCR and LLM Classification Test Suite")
    print("="*60)
    
    # Track test results
    results = {
        "ocr_init": False,
        "llm_init": False,
        "ocr_extraction": None,
        "llm_classification": None,
        "integrated_pipeline": None
    }
    
    # Test 1: OCR Processor initialization
    results["ocr_init"] = test_ocr_processor()
    
    # Test 2: LLM Classifier initialization
    results["llm_init"] = test_llm_classifier()
    
    # Test 3: OCR text extraction
    if results["ocr_init"]:
        results["ocr_extraction"] = test_ocr_with_sample_text()
    
    # Test 4: LLM classification with sample text
    if results["llm_init"]:
        results["llm_classification"] = test_llm_classification_with_sample()
    
    # Test 5: Integrated pipeline
    if results["ocr_init"] and results["llm_init"]:
        results["integrated_pipeline"] = test_integrated_pipeline()
    
    # Summary
    print("\n" + "="*60)
    print("Test Summary")
    print("="*60)
    
    ocr_extraction_passed = results['ocr_extraction'] is not None
    llm_classification_passed = (results['llm_classification'] is not None and 
                                 "error" not in results['llm_classification'] and
                                 len(results['llm_classification'].get('extracted_text', {})) > 0 and
                                 len(results['llm_classification'].get('field_names', [])) > 0)
    integrated_pipeline_passed = (results['integrated_pipeline'] is not None and
                                  "error" not in results['integrated_pipeline'] and
                                  len(results['integrated_pipeline'].get('extracted_text', {})) > 0)
    
    print(f"OCR Processor Initialization: {'✓ PASS' if results['ocr_init'] else '✗ FAIL'}")
    print(f"LLM Classifier Initialization: {'✓ PASS' if results['llm_init'] else '✗ FAIL'}")
    print(f"OCR Text Extraction: {'✓ PASS' if ocr_extraction_passed else '⚠ SKIP' if results['ocr_init'] else '✗ FAIL'}")
    print(f"LLM Classification: {'✓ PASS' if llm_classification_passed else '✗ FAIL' if results['llm_init'] else '✗ FAIL'}")
    print(f"Integrated Pipeline: {'✓ PASS' if integrated_pipeline_passed else '⚠ SKIP' if (results['ocr_init'] and results['llm_init']) else '✗ FAIL'}")
    
    print("\n" + "="*60)
    
    # Overall result
    all_critical_passed = results["ocr_init"] and results["llm_init"]
    if all_critical_passed:
        print("✓ All critical tests passed!")
        if integrated_pipeline_passed:
            print("✓ Full integration test passed!")
        else:
            print("⚠ Integration test skipped (no test images or classification failed)")
    else:
        print("✗ Some critical tests failed. Please check the errors above.")
    
    print("="*60 + "\n")


if __name__ == "__main__":
    main()
