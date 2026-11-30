# OCR Cache Service

Standalone service to pre-compute OCR results from your `test_document` folder without the risk of timeout or connection errors affecting your main pipeline.

## Overview

This service:
1. Reads all supported image/PDF files from the `test_document` folder
2. Sends each file to your OCR service endpoint one-by-one
3. Waits 1 minute between each request (to avoid overwhelming the OCR service)
4. Saves each OCR result as a JSON file in the `ocr_results/` folder
5. The JSON format is ready to be passed directly to the LLM classifier

## Usage

### Setup

```bash
cd ocr_cache_service
pip install -r requirements.txt
```

### Run the cache service

```bash
python cache_ocr.py
```

The service will:
- Scan `../test_document/` for supported files (bmp, dib, jpeg, jpg, png, webp, pbm, pgm, ppm, pnm, sr, ras, tiff, tif, pdf)
- Send each file to the OCR service
- Save results in `ocr_results/` as JSON files

Example output:

```
[INFO] Found 5 supported files in d:\...\test_document

--- Processing file 1/5 ---
File: document1.pdf
[OCR] Sending document1.pdf (id: abc123def456)...
[OCR] Received response (200)
[OCR] Result: 2543 chars. Preview: Lorem ipsum dolor sit amet...
[SAVE] Saved to ocr_results/document1.json
[INFO] Waiting 60s before next file...

--- Processing file 2/5 ---
...
```

## Output Format

Each JSON file in `ocr_results/` contains:

```json
{
  "ocr_result": {
    "raw_text": "The extracted text from OCR...",
    "extracted_text": {},
    "field_names": [],
    "identifier": ""
  },
  "metadata": {
    "file_id": "unique-id",
    "filename": "document.pdf",
    "timestamp": "2026-05-11 10:30:45",
    "success": true
  }
}
```

The `ocr_result` section is ready to be passed directly to your LLM classifier.

## Hardcoding Backend to Use Cached Results

Later, when you want to skip OCR and use these pre-computed results:

1. Copy the `ocr_results/` folder somewhere accessible to your backend
2. In `backend/backend/agent/domain/document_parser.py`, modify `get_parsed_documents()` to:
   - Check if a cached JSON exists for the file
   - If yes, load it directly instead of calling `run_ocr_for_files()`
   - Skip to LLM classification with the cached `raw_text`

Example logic:

```python
def get_parsed_documents(file_entries):
    # Try to load from cache first
    ocr_results = {}
    uncached_files = []
    
    for entry in file_entries:
        cache_file = Path("path/to/ocr_results") / f"{entry['filename']}.json"
        if cache_file.exists():
            with open(cache_file) as f:
                cached_data = json.load(f)
                ocr_results[entry['file_id']] = cached_data['ocr_result']
        else:
            uncached_files.append(entry)
    
    # Run OCR only for uncached files
    if uncached_files:
        fresh_results = run_ocr_for_files(uncached_files)
        ocr_results.update(fresh_results)
    
    # Continue with LLM classification as normal...
```

## Troubleshooting

### 404 Error from OCR Service

If you get `404 Client Error: Not Found`, check:
- Is `PADDLE_OCR_SERVICE_URL` set correctly in your `.env`?
- Is the OCR service running?
- Can you test the endpoint directly: `curl -X POST http://your-ocr-endpoint/ocr`?

### Connection Errors

The 1-minute delay between files is to avoid connection/rate-limit issues. If you still get errors:
- Increase `WAIT_BETWEEN_FILES` in `cache_ocr.py`
- Reduce `OCR_TIMEOUT` to fail faster on problematic requests
- Check your OCR service logs

## Configuration

Set these environment variables in your `.env`:

```
PADDLE_OCR_SERVICE_URL=http://139.59.28.55:8000/ocr
PADDLE_OCR_SERVICE_TIMEOUT=120
```

Or they will use sensible defaults.
