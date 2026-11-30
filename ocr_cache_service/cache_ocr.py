"""
OCR Cache Service
Standalone service to pre-compute OCR results from test_document folder.
Results are saved as JSON files ready for LLM classification.
"""

import os
import json
import time
from pathlib import Path
from uuid import uuid4
import requests
import sys

# Try to import winsound for Windows, fallback to terminal beep
try:
    import winsound
    SOUND_AVAILABLE = True
except ImportError:
    SOUND_AVAILABLE = False


def play_error_sound():
    """Play a beep sound to alert on error."""
    try:
        if SOUND_AVAILABLE:
            # Beep at 1000 Hz for 500 ms
            winsound.Beep(1000, 500)
        else:
            # Fallback: print a bell character
            print("\a", end="", flush=True)
    except Exception:
        # Silent fallback if sound fails
        pass


# Configuration
TEST_DOCUMENT_FOLDER = Path(__file__).parent.parent / "unlabelled"
OCR_RESULTS_FOLDER = Path(__file__).parent / "ocr_results"
OCR_SERVICE_URL = os.getenv("PADDLE_OCR_SERVICE_URL", "http://139.59.28.55:8000/ocr")
OCR_TIMEOUT = float(os.getenv("PADDLE_OCR_SERVICE_TIMEOUT", "120"))
WAIT_BETWEEN_FILES = 10  # seconds

# Create output folder
OCR_RESULTS_FOLDER.mkdir(exist_ok=True)


def get_allowed_suffixes():
    """Return the set of allowed file suffixes."""
    return {
        ".bmp",
        ".dib",
        ".jpeg",
        ".jpg",
        ".png",
        ".webp",
        ".pbm",
        ".pgm",
        ".ppm",
        ".pnm",
        ".sr",
        ".ras",
        ".tiff",
        ".tif",
        ".pdf",
    }


def is_allowed_file(filename):
    """Check if file suffix is allowed."""
    _, ext = os.path.splitext(filename or "")
    return ext.lower() in get_allowed_suffixes()


def _load_existing_ocr_result(file_path):
    """Load an existing OCR result for the given source file, if present."""
    output_file = OCR_RESULTS_FOLDER / f"{file_path.stem}.json"
    if not output_file.exists():
        return None

    try:
        with open(output_file, "r", encoding="utf-8") as handle:
            return json.load(handle)
    except Exception:
        return None


def send_file_to_ocr(file_path, filename):
    """Send a single file to OCR service and return the result."""
    file_id = uuid4().hex
    
    try:
        with open(file_path, "rb") as handle:
            files = [("files", (filename, handle, "application/octet-stream"))]
            data = [("file_ids", file_id)]
            
            print(f"[OCR] Sending {filename} (id: {file_id})...")
            response = requests.post(
                OCR_SERVICE_URL,
                files=files,
                data=data,
                timeout=OCR_TIMEOUT,
            )
            response.raise_for_status()
            payload = response.json()
            
        print(f"[OCR] Received response ({response.status_code})")
        
        payload_results = payload.get("results", [])
        item = None
        if isinstance(payload_results, list):
            for candidate in payload_results:
                if candidate.get("file_id") == file_id or candidate.get("filename") == filename:
                    item = candidate
                    break
            if not item and payload_results:
                item = payload_results[0]
        
        if not item:
            item = {
                "file_id": file_id,
                "filename": filename,
                "raw_text": "",
                "error": "Missing OCR result",
            }
        
        raw_text = item.get("raw_text", "") or ""
        preview = raw_text[:100].replace("\n", " ")
        print(f"[OCR] Result: {len(raw_text)} chars. Preview: {preview}")
        
        return {
            "success": True,
            "file_id": file_id,
            "filename": filename,
            "raw_text": raw_text,
            "error": item.get("error"),
        }
    
    except Exception as exc:
        print(f"[OCR] Error for {filename}: {exc}")
        play_error_sound()
        return {
            "success": False,
            "file_id": file_id,
            "filename": filename,
            "raw_text": "",
            "error": str(exc),
        }


def save_ocr_result(result):
    """Save OCR result as JSON file in the format LLM classifier expects."""
    filename = result["filename"]
    base_name = os.path.splitext(filename)[0]
    output_file = OCR_RESULTS_FOLDER / f"{base_name}.json"
    
    # Format for LLM classifier input
    llm_input = {
        "raw_text": result.get("raw_text", ""),
        "extracted_text": {},
        "field_names": [],
        "identifier": "",
    }
    
    # Add error if present
    if result.get("error"):
        llm_input["error"] = result["error"]
    
    # Also save original OCR metadata for reference
    metadata = {
        "file_id": result["file_id"],
        "filename": result["filename"],
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "success": result["success"],
    }
    
    try:
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump({
                "ocr_result": llm_input,
                "metadata": metadata,
            }, f, indent=2, ensure_ascii=False)
        print(f"[SAVE] Saved to {output_file}")
        return True
    except Exception as e:
        print(f"[SAVE] Error saving {output_file}: {e}")
        play_error_sound()
        return False


def main():
    """Main entry point: process all files in test_document folder."""
    if not TEST_DOCUMENT_FOLDER.exists():
        print(f"[ERROR] test_document folder not found at {TEST_DOCUMENT_FOLDER}")
        return
    
    files = [f for f in TEST_DOCUMENT_FOLDER.iterdir() if f.is_file()]
    allowed_files = [f for f in files if is_allowed_file(f.name)]
    
    print(f"\n[INFO] Found {len(allowed_files)} supported files in {TEST_DOCUMENT_FOLDER}")
    print(f"[INFO] OCR results will be saved to {OCR_RESULTS_FOLDER}\n")
    
    if not allowed_files:
        print("[ERROR] No supported files found.")
        return
    
    success_count = 0
    error_count = 0
    skipped_count = 0
    
    for idx, file_path in enumerate(allowed_files, 1):
        existing_result = _load_existing_ocr_result(file_path)
        if existing_result and existing_result.get("metadata", {}).get("success") is True:
            skipped_count += 1
            print(f"\n--- Skipping file {idx}/{len(allowed_files)} ---")
            print(f"File: {file_path.name}")
            print("[INFO] Successful OCR result already exists, skipping.")
            continue

        if existing_result:
            print(f"\n--- Reprocessing file {idx}/{len(allowed_files)} ---")
            print(f"File: {file_path.name}")
            print("[INFO] Existing OCR result was unsuccessful or incomplete, retrying.")
        else:
            print(f"\n--- Processing file {idx}/{len(allowed_files)} ---")
            print(f"File: {file_path.name}")
        
        result = send_file_to_ocr(file_path, file_path.name)
        if save_ocr_result(result):
            if result["success"]:
                success_count += 1
            else:
                error_count += 1
        
        # Wait between files (except after the last one)
        if idx < len(allowed_files):
            print(f"[INFO] Waiting {WAIT_BETWEEN_FILES}s before next file...")
            time.sleep(WAIT_BETWEEN_FILES)
    
    print(f"\n{'='*60}")
    print(f"[COMPLETE] Processed {len(allowed_files)} files")
    print(f"  Success: {success_count}")
    print(f"  Errors:  {error_count}")
    print(f"  Skipped: {skipped_count}")
    print(f"[INFO] Results saved to {OCR_RESULTS_FOLDER}")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    main()
