"""
OCR Processing Module
Handles text extraction from images and PDFs using PaddleOCR 3.x (PaddleX backend).

PaddleOCR 3.x returns ``OCRResult`` objects (dict-like) with keys such as
``rec_texts`` and ``rec_scores`` instead of the legacy ``[[bbox, (text, conf)], …]``
format.  On Windows the default oneDNN (MKL-DNN) backend can crash with a
``NotImplementedError`` in PaddlePaddle's PIR executor, so we explicitly pass
``enable_mkldnn=False``.
"""
import os
import traceback
from typing import Dict, Any, List

os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")

from paddleocr import PaddleOCR


class OCRProcessor:
    """OCR processor using PaddleOCR for text extraction from images."""

    _instance = None
    _initialized = False

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(OCRProcessor, cls).__new__(cls)
        return cls._instance

    def __init__(self, lang: str = "en"):
        if OCRProcessor._initialized:
            return

        # ``enable_mkldnn=False`` avoids the oneDNN PIR crash on Windows.
        # Skipping doc-orientation / unwarping pre-processing speeds up
        # inference when documents are already upright scans.
        self.ocr = PaddleOCR(
            lang=lang,
            enable_mkldnn=False,
            use_doc_orientation_classify=False,
            use_doc_unwarping=False,
            use_textline_orientation=False,
        )
        OCRProcessor._initialized = True

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def extract_text_from_image(self, image_path: str) -> str:
        """Return all text recognised in *image_path* (image **or** PDF)."""
        if not os.path.isfile(image_path):
            print(f"[OCR] File not found: {image_path}")
            return ""

        try:
            results: list = self.ocr.predict(image_path)
            return self._parse_results(results)
        except Exception as e:
            print(f"[OCR] Error processing {image_path}: {e}")
            traceback.print_exc()
            return ""

    def process_document(self, image_path: str) -> Dict[str, Any]:
        """Extract text and return ``{"raw_text": ...}``."""
        extracted_text = self.extract_text_from_image(image_path)
        print(f"[OCR] Extracted {len(extracted_text)} chars from {os.path.basename(image_path)}")
        return {"raw_text": extracted_text}

    # ------------------------------------------------------------------
    # Result parsing helpers
    # ------------------------------------------------------------------
    def _parse_results(self, results) -> str:
        """Parse a list of ``OCRResult`` / legacy results into a single string."""
        if not results:
            return ""

        all_lines: List[str] = []
        for page_result in results:
            all_lines.extend(self._parse_single_page(page_result))

        return "\n".join(all_lines).strip()

    @staticmethod
    def _parse_single_page(page) -> List[str]:
        """Extract lines of text from one page / result object."""
        if page is None:
            return []

        # ----- PaddleOCR 3.x (PaddleX OCRResult, dict-like) -----
        if hasattr(page, "get") or isinstance(page, dict):
            texts = page.get("rec_texts", [])
            if texts:
                return [str(t) for t in texts]
            return []

        # ----- Legacy PaddleOCR 2.x format: list of [bbox, (text, conf)] -----
        lines: List[str] = []
        if isinstance(page, list):
            for line in page:
                if line and len(line) >= 2:
                    text_info = line[1]
                    if isinstance(text_info, tuple) and len(text_info) >= 1:
                        lines.append(str(text_info[0]))
                    elif isinstance(text_info, str):
                        lines.append(text_info)
        return lines
