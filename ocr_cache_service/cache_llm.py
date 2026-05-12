"""
LLM Cache Service
Standalone service to pre-compute Groq LLM results from OCR JSON files.
Results are saved as JSON files ready for downstream use.
"""

import json
import os
import time
from pathlib import Path
from typing import Any, Dict, Optional

import requests
from dotenv import load_dotenv


load_dotenv()


# Try to import winsound for Windows, fallback to terminal beep.
try:
    import winsound

    SOUND_AVAILABLE = True
except ImportError:
    SOUND_AVAILABLE = False


def play_error_sound() -> None:
    """Play a beep sound to alert on error."""
    try:
        if SOUND_AVAILABLE:
            winsound.Beep(1000, 500)
        else:
            print("\a", end="", flush=True)
    except Exception:
        pass


# Configuration
OCR_RESULTS_FOLDER = Path(__file__).parent / "ocr_results"
LLM_RESULTS_FOLDER = Path(__file__).parent / "llm_results"
WAIT_BETWEEN_FILES = 10  # seconds

GROQ_BASE_URL = os.getenv("GROQ_BASE_URL", "https://api.groq.com/openai/v1")
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.1-8b-instant")
GROQ_TIMEOUT = float(os.getenv("GROQ_TIMEOUT", "60"))



def _load_api_keys() -> list[str]:
    primary_key = os.getenv("GROQ_API_KEY")
    secondary_key = os.getenv("GROQ_API_KEY_1")
    tertiary_key = os.getenv("GROQ_API_KEY_2")
    return [key for key in [primary_key, secondary_key, tertiary_key] if key]


API_KEYS = _load_api_keys()
print(API_KEYS)
ROUND_ROBIN_INDEX = 1

LLM_RESULTS_FOLDER.mkdir(exist_ok=True)


def build_classification_prompt() -> str:
    """Return the same classification prompt used by the backend."""
    return (
        "Analyze the following document text and extract key information.\n"
        "Identify ALL field names/labels present in the document.\n\n"
        "Return the results in JSON format with these fields:\n"
        "- extracted_text: (dictionary of field_name: field_value pairs)\n"
        "- field_names: (list of just the field names for clustering purposes)\n"
        "- identifier: (name of a key field to identify the document, e.g., \"ID Number\")\n\n"
        "Document text:\n"
    )


def _request_completion(api_key: str, payload: Dict[str, Any]) -> requests.Response:
    return requests.post(
        f"{GROQ_BASE_URL}/chat/completions",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=GROQ_TIMEOUT,
    )


def _should_retry_with_next_key(status_code: Optional[int]) -> bool:
    return status_code is not None and (status_code == 404 or status_code >= 500)


def _get_round_robin_api_keys() -> list[str]:
    """Return API keys rotated so each processed file starts with the next key."""
    global ROUND_ROBIN_INDEX

    if len(API_KEYS) <= 1:
        return API_KEYS

    start_index = ROUND_ROBIN_INDEX % len(API_KEYS)
    ROUND_ROBIN_INDEX += 1
    return API_KEYS[start_index:] + API_KEYS[:start_index]


def _extract_response_text(response: requests.Response) -> str:
    data = response.json()
    choices = data.get("choices", [])
    response_text = ""
    if choices:
        response_text = (choices[0].get("message") or {}).get("content", "")
    response_text = response_text.strip()

    if response_text.startswith("```"):
        first_newline = response_text.find("\n")
        if first_newline != -1:
            response_text = response_text[first_newline + 1 :]
        if response_text.endswith("```"):
            response_text = response_text[:-3].strip()

    return response_text


def classify_text(text: str, classification_prompt: Optional[str] = None) -> Dict[str, Any]:
    """Send OCR text to Groq and return the parsed classification result."""
    if not text or text.strip() == "":
        return {
            "extracted_text": {},
            "field_names": [],
            "identifier": "",
        }

    if not API_KEYS:
        return {
            "error": "Groq API key required",
            "reason": "Set GROQ_API_KEY or GROQ_API_KEY_1 in .env",
            "extracted_text": {},
            "field_names": [],
            "identifier": "",
        }

    if not classification_prompt:
        classification_prompt = build_classification_prompt()

    prompt = (
        f"{classification_prompt}\n\n{text}\n\n"
        "Provide response in valid JSON format only. Do not wrap in markdown code blocks."
    )

    payload = {
        "model": GROQ_MODEL,
        "messages": [
            {
                "role": "system",
                "content": "Return only valid JSON. Do not wrap in markdown code blocks.",
            },
            {"role": "user", "content": prompt},
        ],
        "temperature": 0,
        "top_p": 1,
        "stream": False,
    }

    last_error: Optional[Exception] = None
    response_text = ""

    api_keys = _get_round_robin_api_keys()
    print(api_keys)
    for index, api_key in enumerate(api_keys):
        try:
            response = _request_completion(api_key, payload)

            if _should_retry_with_next_key(getattr(response, "status_code", None)):
                last_error = Exception(f"Groq error ({response.status_code}) on key {index + 1}")
                if index < len(api_keys) - 1:
                    continue
                response.raise_for_status()

            response.raise_for_status()
            response_text = _extract_response_text(response)

            if not response_text:
                return {
                    "error": "Empty response from LLM",
                    "reason": f"Groq returned no content using key {index + 1}",
                    "extracted_text": {},
                    "field_names": [],
                    "identifier": "",
                }

            json_start = response_text.find("{")
            json_end = response_text.rfind("}") + 1

            if json_start != -1 and json_end > json_start:
                json_str = response_text[json_start:json_end]
                parsed_json = json.loads(json_str)

                if "field_names" not in parsed_json:
                    parsed_json["field_names"] = list(parsed_json.get("extracted_text", {}).keys())
                if "identifier" not in parsed_json:
                    parsed_json["identifier"] = ""

                return parsed_json

            parsed_json = json.loads(response_text)
            if "field_names" not in parsed_json:
                parsed_json["field_names"] = list(parsed_json.get("extracted_text", {}).keys())
            if "identifier" not in parsed_json:
                parsed_json["identifier"] = ""
            return parsed_json

        except json.JSONDecodeError as exc:
            try:
                json_start = response_text.find("{")
                if json_start != -1:
                    open_braces = response_text.count("{")
                    close_braces = response_text.count("}")
                    if open_braces > close_braces:
                        response_text = response_text + ("}" * (open_braces - close_braces))
                        parsed_json = json.loads(response_text[json_start:])
                        if "field_names" not in parsed_json:
                            parsed_json["field_names"] = list(parsed_json.get("extracted_text", {}).keys())
                        if "identifier" not in parsed_json:
                            parsed_json["identifier"] = ""
                        return parsed_json
            except Exception:
                pass

            return {
                "error": "Failed to parse JSON response",
                "reason": str(exc),
                "raw_response": response_text[:500],
                "extracted_text": {},
                "field_names": [],
                "identifier": "",
            }
        except requests.HTTPError as exc:
            status_code = getattr(response, "status_code", None)
            if _should_retry_with_next_key(status_code) and index < len(api_keys) - 1:
                last_error = exc
                continue
            return {
                "error": "LLM classification failed",
                "reason": str(exc),
                "status_code": status_code,
                "extracted_text": {},
                "field_names": [],
                "identifier": "",
            }
        except Exception as exc:
            last_error = exc
            if index < len(api_keys) - 1:
                continue
            return {
                "error": "LLM classification failed",
                "reason": str(exc),
                "extracted_text": {},
                "field_names": [],
                "identifier": "",
            }

    return {
        "error": "LLM classification failed",
        "reason": str(last_error) if last_error else "Unknown error",
        "extracted_text": {},
        "field_names": [],
        "identifier": "",
    }


def _load_ocr_payload(input_file: Path) -> Dict[str, Any]:
    with open(input_file, "r", encoding="utf-8") as handle:
        return json.load(handle)


def _load_existing_llm_result(input_file: Path) -> Optional[Dict[str, Any]]:
    """Load an existing cached LLM result for the same source file, if present."""
    output_file = LLM_RESULTS_FOLDER / input_file.name
    if not output_file.exists():
        return None

    try:
        with open(output_file, "r", encoding="utf-8") as handle:
            return json.load(handle)
    except Exception:
        return None


def process_ocr_file(input_file: Path) -> Dict[str, Any]:
    """Process one OCR JSON file and return the Groq result."""
    data = _load_ocr_payload(input_file)
    ocr_result = data.get("ocr_result", {}) if isinstance(data, dict) else {}
    metadata = data.get("metadata", {}) if isinstance(data, dict) else {}

    raw_text = ocr_result.get("raw_text", "") or ""
    source_error = ocr_result.get("error")

    if source_error and not raw_text.strip():
        return {
            "success": False,
            "error": "OCR input error",
            "reason": str(source_error),
            "llm_result": {
                "extracted_text": {},
                "field_names": [],
                "identifier": "",
            },
            "source_metadata": metadata,
        }

    llm_result = classify_text(raw_text, build_classification_prompt())
    success = not bool(llm_result.get("error"))

    return {
        "success": success,
        "error": llm_result.get("error"),
        "reason": llm_result.get("reason") or llm_result.get("details"),
        "llm_result": llm_result,
        "source_metadata": metadata,
    }


def save_llm_result(input_file: Path, result: Dict[str, Any]) -> bool:
    """Save the LLM result as JSON."""
    output_file = LLM_RESULTS_FOLDER / input_file.name

    payload = {
        "llm_result": result.get("llm_result", {}),
        "metadata": {
            "source_file": input_file.name,
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "success": result.get("success", False),
            "error": result.get("error"),
            "reason": result.get("reason"),
            "source_metadata": result.get("source_metadata", {}),
        },
    }

    try:
        with open(output_file, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, ensure_ascii=False)
        print(f"[SAVE] Saved to {output_file}")
        return True
    except Exception as exc:
        print(f"[SAVE] Error saving {output_file}: {exc}")
        play_error_sound()
        return False


def main() -> None:
    """Process all OCR JSON files and cache the LLM responses."""
    if not OCR_RESULTS_FOLDER.exists():
        print(f"[ERROR] OCR results folder not found at {OCR_RESULTS_FOLDER}")
        return

    files = sorted(
        [
            file_path
            for file_path in OCR_RESULTS_FOLDER.iterdir()
            if file_path.is_file() and file_path.suffix.lower() == ".json"
        ],
        key=lambda path: path.name.lower(),
    )

    print(f"\n[INFO] Found {len(files)} OCR JSON files in {OCR_RESULTS_FOLDER}")
    print(f"[INFO] LLM results will be saved to {LLM_RESULTS_FOLDER}\n")

    if not files:
        print("[ERROR] No OCR JSON files found.")
        return

    success_count = 0
    error_count = 0
    skipped_count = 0

    for index, input_file in enumerate(files, 1):
        existing_result = _load_existing_llm_result(input_file)
        if existing_result and existing_result.get("metadata", {}).get("success") is True:
            skipped_count += 1
            print(f"\n--- Skipping file {index}/{len(files)} ---")
            print(f"File: {input_file.name}")
            print("[INFO] Successful LLM result already exists, skipping.")
            continue

        # Check if source OCR already failed - skip immediately without waiting
        try:
            ocr_data = _load_ocr_payload(input_file)
            ocr_metadata = ocr_data.get("metadata", {}) if isinstance(ocr_data, dict) else {}
            if ocr_metadata.get("success") is False:
                skipped_count += 1
                print(f"\n--- Skipping file {index}/{len(files)} ---")
                print(f"File: {input_file.name}")
                print("[INFO] Source OCR failed, skipping without processing.")
                continue
        except Exception:
            pass

        if existing_result:
            print(f"\n--- Reprocessing file {index}/{len(files)} ---")
            print(f"File: {input_file.name}")
            print("[INFO] Existing LLM result was unsuccessful, retrying.")
        else:
            print(f"\n--- Processing file {index}/{len(files)} ---")
            print(f"File: {input_file.name}")

        try:
            result = process_ocr_file(input_file)
            if result.get("success"):
                success_count += 1
            else:
                error_count += 1
                play_error_sound()

            if not save_llm_result(input_file, result):
                error_count += 1
        except Exception as exc:
            error_count += 1
            play_error_sound()
            print(f"[LLM] Error for {input_file.name}: {exc}")

        if index < len(files):
            print(f"[INFO] Waiting {WAIT_BETWEEN_FILES}s before next file...")
            time.sleep(WAIT_BETWEEN_FILES)

    print(f"\n{'='*60}")
    print(f"[COMPLETE] Processed {len(files)} OCR files")
    print(f"  Success: {success_count}")
    print(f"  Errors:  {error_count}")
    print(f"  Skipped: {skipped_count}")
    print(f"[INFO] Results saved to {LLM_RESULTS_FOLDER}")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    main()