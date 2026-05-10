import os
from typing import Any, Dict, List

import requests


DEFAULT_OCR_URL = os.getenv("PADDLE_OCR_SERVICE_URL", "http://139.59.28.55:8000/ocr")
DEFAULT_TIMEOUT = float(os.getenv("PADDLE_OCR_SERVICE_TIMEOUT", "120"))


def run_ocr_for_files(file_entries: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    if not file_entries:
        return {}

    results: Dict[str, Dict[str, Any]] = {}

    for entry in file_entries:
        file_id = entry.get("file_id")
        file_path = entry.get("file_path")
        filename = entry.get("filename") or os.path.basename(file_path or "")

        if not file_id or not file_path:
            continue

        try:
            with open(file_path, "rb") as handle:
                files = [("files", (filename, handle, "application/octet-stream"))]
                data = [("file_ids", file_id)]

                response = requests.post(
                    DEFAULT_OCR_URL,
                    files=files,
                    data=data,
                    timeout=DEFAULT_TIMEOUT,
                )
                response.raise_for_status()
                payload = response.json()

            print(f"[OCR-Service] POST {DEFAULT_OCR_URL} ({filename}) -> {response.status_code}")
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
        except Exception as exc:
            item = {
                "file_id": file_id,
                "filename": filename,
                "raw_text": "",
                "error": str(exc),
            }
            print(f"[OCR-Service] Error for {filename}: {exc}")

        results[file_id] = item
        raw_text = item.get("raw_text", "") or ""
        preview = raw_text[:120].replace("\n", " ")
        print(f"[OCR-Service] Result {file_id}: {len(raw_text)} chars. Preview: {preview}")

    return results
