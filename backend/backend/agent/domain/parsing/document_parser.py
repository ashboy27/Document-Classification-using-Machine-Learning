"""
Document Parser Module
Integrates remote OCR and LLM classification for document processing.
"""
import os
from typing import Any, Dict, List

from .llm_classifier import LLMClassifier
from ..ocr_service_client import run_ocr_for_files


def get_parsed_documents(file_entries: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """
    Parses a batch of documents using remote OCR, then classifies with LLM.

    Args:
        file_entries (list): Each item must include file_id and file_path.

    Returns:
        dict: file_id -> parsed content
    """
    try:
        ocr_results = run_ocr_for_files(file_entries)
        ocr_error = ocr_results.pop("__error__", None)
        if ocr_error:
            print(f"[OCR-Service] {ocr_error.get('error')}")

        llm_classifier = LLMClassifier(temperature=0)
        parsed: Dict[str, Dict[str, Any]] = {}

        for entry in file_entries:
            file_id = entry.get("file_id")
            if not file_id:
                continue

            ocr_item = ocr_results.get(file_id, {})
            raw_text = ocr_item.get("raw_text", "")
            error = ocr_item.get("error")

            if error or not str(raw_text).strip():
                parsed[file_id] = {
                    "raw_text": raw_text or "",
                    "extracted_text": {},
                    "field_names": [],
                    "identifier": "",
                    "error": error or "Empty OCR text",
                }
                continue

            parsed[file_id] = llm_classifier.classify_document({"raw_text": raw_text})

        return parsed
    except Exception as exc:
        return {
            entry.get("file_id", "") or "unknown": {
                "raw_text": "",
                "extracted_text": {},
                "field_names": [],
                "identifier": "",
                "error": str(exc),
            }
            for entry in file_entries
        }


def get_parsed_document(file_path: str) -> Dict[str, Any]:
    """
    Parses a single document using remote OCR and LLM.

    Args:
        file_path (str): The path to the document file.
    """
    file_id = "single"
    entries = [
        {
            "file_id": file_id,
            "file_path": file_path,
            "filename": os.path.basename(file_path),
        }
    ]
    parsed_map = get_parsed_documents(entries)
    return parsed_map.get(
        file_id,
        {
            "raw_text": "",
            "extracted_text": {},
            "field_names": [],
            "identifier": "",
            "error": "Missing OCR result",
        },
    )