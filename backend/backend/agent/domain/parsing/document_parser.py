"""
Document Parser Module
Integrates remote OCR and LLM classification for document processing.
"""
import json
import logging
import os
from pathlib import Path
from typing import Any, Dict, List

from .llm_classifier import LLMClassifier
from ..ocr_service_client import run_ocr_for_files


PROJECT_ROOT = Path(__file__).resolve().parents[5]
CACHE_SERVICE_DIR = PROJECT_ROOT / "ocr_cache_service"
CACHE_LLM_RESULTS_DIR = Path(
    os.getenv("OCR_CACHE_LLM_RESULTS_DIR", str(CACHE_SERVICE_DIR / "llm_results"))
)
CACHE_OCR_RESULTS_DIR = Path(
    os.getenv("OCR_CACHE_OCR_RESULTS_DIR", str(CACHE_SERVICE_DIR / "ocr_results"))
)
CACHE_ENABLED = os.getenv("OCR_CACHE_ENABLED", "0").strip().lower() in {"1", "true", "yes", "on"}
CACHE_USER_IDS = {
    value.strip()
    for value in os.getenv("OCR_CACHE_USER_IDS", "").split(",")
    if value.strip()
}
CACHE_USERNAMES = {
    value.strip().lower()
    for value in os.getenv("OCR_CACHE_USERNAMES", "").split(",")
    if value.strip()
}

logger = logging.getLogger(__name__)


def _should_use_cache(entry: Dict[str, Any]) -> bool:
    if not CACHE_ENABLED:
        logger.info("[OCR-Cache] Disabled for %s", entry.get("safe_name") or entry.get("file_id") or "unknown")
        return False

    if not CACHE_USER_IDS and not CACHE_USERNAMES:
        logger.info("[OCR-Cache] No cache allowlist configured; skipping cache for %s", entry.get("safe_name") or entry.get("file_id") or "unknown")
        return False

    user_id = entry.get("user_id")
    username = str(entry.get("username") or "").strip().lower()

    if user_id is not None and str(user_id) in CACHE_USER_IDS:
        logger.info("[OCR-Cache] Cache allowed by user id for %s", entry.get("safe_name") or entry.get("file_id") or "unknown")
        return True

    if username and username in CACHE_USERNAMES:
        logger.info("[OCR-Cache] Cache allowed by username for %s", entry.get("safe_name") or entry.get("file_id") or "unknown")
        return True

    logger.info(
        "[OCR-Cache] Cache not allowed for %s (user_id=%s, username=%s)",
        entry.get("safe_name") or entry.get("file_id") or "unknown",
        user_id,
        username or "",
    )
    return False


def _candidate_cache_names(entry: Dict[str, Any]) -> List[str]:
    candidates: List[str] = []
    for raw_name in [
        entry.get("safe_name"),
        entry.get("filename"),
        Path(str(entry.get("file_path") or "")).name,
        entry.get("file_id"),
    ]:
        if not raw_name:
            continue

        name = str(raw_name).strip()
        if not name:
            continue

        if name not in candidates:
            candidates.append(name)

        if not name.lower().endswith(".json"):
            json_name = f"{name}.json"
            if json_name not in candidates:
                candidates.append(json_name)

        stem = Path(name).stem
        if stem and stem not in candidates:
            candidates.append(stem)

        stem_json = f"{stem}.json"
        if stem and stem_json not in candidates:
            candidates.append(stem_json)

    return candidates


def _read_json(path: Path) -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def _load_cached_file(folder: Path, candidates: List[str]) -> Dict[str, Any] | None:
    for candidate in candidates:
        candidate_path = folder / candidate
        if candidate_path.exists():
            try:
                logger.info("[OCR-Cache] Found cache file: %s", candidate_path)
                return _read_json(candidate_path)
            except Exception:
                logger.exception("[OCR-Cache] Failed reading cache file: %s", candidate_path)
                return None

    return None


def _load_cached_parsed_result(entry: Dict[str, Any]) -> Dict[str, Any] | None:
    if not _should_use_cache(entry):
        return None

    candidates = _candidate_cache_names(entry)
    if not candidates:
        logger.info("[OCR-Cache] No cache candidates for %s", entry.get("safe_name") or entry.get("file_id") or "unknown")
        return None

    llm_payload = _load_cached_file(CACHE_LLM_RESULTS_DIR, candidates)
    if not llm_payload:
        logger.info("[OCR-Cache] No LLM cache match for %s", entry.get("safe_name") or entry.get("file_id") or "unknown")
        return None

    metadata = llm_payload.get("metadata", {}) if isinstance(llm_payload, dict) else {}
    llm_result = llm_payload.get("llm_result", {}) if isinstance(llm_payload, dict) else {}

    ocr_payload = _load_cached_file(CACHE_OCR_RESULTS_DIR, candidates) or {}
    ocr_result = ocr_payload.get("ocr_result", {}) if isinstance(ocr_payload, dict) else {}
    synthesized_raw_text = ""

    if not ocr_result.get("raw_text"):
        extracted_text = llm_result.get("extracted_text", {}) if isinstance(llm_result, dict) else {}
        if extracted_text:
            synthesized_raw_text = json.dumps(extracted_text, ensure_ascii=False)
            logger.info(
                "[OCR-Cache] Synthesized raw_text from llm_results for %s",
                entry.get("safe_name") or entry.get("file_id") or "unknown",
            )

    if metadata.get("success") is False:
        logger.info(
            "[OCR-Cache] Cached LLM result marked failed for %s",
            entry.get("safe_name") or entry.get("file_id") or "unknown",
        )
        return {
            "raw_text": ocr_result.get("raw_text", "") or "",
            "extracted_text": {},
            "field_names": [],
            "identifier": "",
            "error": metadata.get("error") or metadata.get("reason") or "Cached LLM result failed",
            "processing_source": "cache",
            "cache_hit": True,
            "cache_name": metadata.get("source_file") or "",
        }

    logger.info(
        "[OCR-Cache] Cache hit for %s",
        entry.get("safe_name") or entry.get("file_id") or "unknown",
    )
    return {
        "raw_text": ocr_result.get("raw_text", "") or llm_result.get("raw_text", "") or synthesized_raw_text,
        "extracted_text": llm_result.get("extracted_text", {}) or {},
        "field_names": llm_result.get("field_names", []) or [],
        "identifier": llm_result.get("identifier", "") or "",
        "processing_source": "cache",
        "cache_hit": True,
        "cache_name": metadata.get("source_file") or "",
    }


def get_parsed_documents(file_entries: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """
    Parses a batch of documents using remote OCR, then classifies with LLM.

    Args:
        file_entries (list): Each item must include file_id and file_path.

    Returns:
        dict: file_id -> parsed content
    """
    try:
        llm_classifier = LLMClassifier(temperature=0)
        parsed: Dict[str, Dict[str, Any]] = {}

        ocr_entries = [entry for entry in file_entries if entry.get("file_id")]
        logger.info("[OCR-Parse] Received %s file(s)", len(ocr_entries))
        live_ocr_entries = []
        live_ocr_results: Dict[str, Dict[str, Any]] = {}

        for entry in ocr_entries:
            cached_result = _load_cached_parsed_result(entry)
            if cached_result is not None:
                parsed[entry["file_id"]] = cached_result
                continue

            live_ocr_entries.append(entry)

        if live_ocr_entries:
            logger.info(
                "[OCR-Parse] Falling back to live OCR for: %s",
                ", ".join(
                    str(entry.get("safe_name") or entry.get("file_id") or "unknown")
                    for entry in live_ocr_entries
                ),
            )

        if live_ocr_entries:
            live_ocr_results = run_ocr_for_files(live_ocr_entries)
            ocr_error = live_ocr_results.pop("__error__", None)
            if ocr_error:
                logger.error("[OCR-Service] %s", ocr_error.get("error"))

        for entry in live_ocr_entries:
            file_id = entry["file_id"]

            ocr_item = live_ocr_results.get(file_id, {})
            raw_text = ocr_item.get("raw_text", "")
            error = ocr_item.get("error")

            if error or not str(raw_text).strip():
                logger.warning(
                    "[OCR-Parse] Live OCR empty/error for %s: %s",
                    entry.get("safe_name") or file_id,
                    error or "Empty OCR text",
                )
                parsed[file_id] = {
                    "raw_text": raw_text or "",
                    "extracted_text": {},
                    "field_names": [],
                    "identifier": "",
                    "error": error or "Empty OCR text",
                    "processing_source": "live",
                    "cache_hit": False,
                }
                continue

            logger.info("[OCR-Parse] Running live LLM classification for %s", entry.get("safe_name") or file_id)
            live_result = llm_classifier.classify_document({"raw_text": raw_text})
            live_result["processing_source"] = "live"
            live_result["cache_hit"] = False
            parsed[file_id] = live_result

        return parsed
    except Exception as exc:
        return {
            entry.get("file_id", "") or "unknown": {
                "raw_text": "",
                "extracted_text": {},
                "field_names": [],
                "identifier": "",
                "error": str(exc),
                "processing_source": "error",
                "cache_hit": False,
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