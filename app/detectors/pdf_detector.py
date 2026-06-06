from __future__ import annotations

from pathlib import Path
from typing import Any

from app.config.settings import MAX_PDF_PAGES_TO_CHECK
from app.constants.parser_routes import PARSER_ROUTES


class PdfDetector:
    def inspect(self, file_path: Path, file_meta: dict[str, Any]) -> dict[str, Any]:
        try:
            import fitz
        except ImportError:
            subtype = "unknown_pdf"
            return {
                "detected_subtype": subtype,
                "recommended_parser": PARSER_ROUTES[subtype],
                "inspection": {"pdf_metadata_available": False},
                "warnings": ["Install pymupdf for PDF subtype, encryption, and page inspection."],
                "errors": [],
            }

        try:
            document = fitz.open(file_path)
        except Exception:
            subtype = "corrupted_pdf"
            return {
                "detected_subtype": subtype,
                "recommended_parser": PARSER_ROUTES[subtype],
                "inspection": {"is_corrupted": True},
                "warnings": [],
                "errors": [{"code": "corrupted_pdf", "message": "PDF could not be opened."}],
            }

        with document:
            if document.is_encrypted:
                subtype = "encrypted_pdf"
                return {
                    "detected_subtype": subtype,
                    "recommended_parser": PARSER_ROUTES[subtype],
                    "inspection": {"is_encrypted": True, "is_corrupted": False},
                    "warnings": ["PDF is encrypted or password protected."],
                    "errors": [],
                }

            page_indices = self._sample_page_indices(document.page_count, MAX_PDF_PAGES_TO_CHECK)
            pages_to_check = len(page_indices)
            text_pages = 0
            image_heavy_pages = 0
            rotated_pages = 0
            embedded_images = 0
            total_text_chars = 0

            for index in page_indices:
                page = document.load_page(index)
                text = page.get_text("text").strip()
                image_count = len(page.get_images(full=True))
                total_text_chars += len(text)
                text_pages += int(len(text) > 50)
                image_heavy_pages += int(image_count > 0 and len(text) < 200)
                rotated_pages += int(page.rotation != 0)
                embedded_images += image_count

            subtype = self._classify_subtype(pages_to_check, text_pages, image_heavy_pages)

            inspection = {
                "page_count": document.page_count,
                "pages_checked": pages_to_check,
                "page_indices_checked": page_indices,
                "has_extractable_text": text_pages > 0,
                "text_density": self._text_density(total_text_chars, pages_to_check),
                "is_image_heavy": image_heavy_pages > 0,
                "is_encrypted": False,
                "is_corrupted": False,
                "has_embedded_images": embedded_images > 0,
                "rotated_pages": rotated_pages > 0,
                "has_forms": bool(document.need_appearances() or document.is_form_pdf),
                "has_attachments": bool(document.embfile_count()),
                "is_large": document.page_count > 100 or file_meta["size_bytes"] > 50 * 1024 * 1024,
            }

        return {
            "detected_subtype": subtype,
            "recommended_parser": PARSER_ROUTES[subtype],
            "inspection": inspection,
            "warnings": [],
            "errors": [],
        }

    def _classify_subtype(self, pages_checked: int, text_pages: int, image_heavy_pages: int) -> str:
        if pages_checked == 0:
            return "unknown_pdf"
        if text_pages == 0 and image_heavy_pages > 0:
            return "scanned_pdf"
        if 0 < text_pages < pages_checked:
            return "mixed_pdf"
        if text_pages == pages_checked and image_heavy_pages == pages_checked:
            return "ocr_scanned_pdf"
        if text_pages == pages_checked:
            return "digital_pdf"
        return "unknown_pdf"

    def _text_density(self, total_text_chars: int, pages_checked: int) -> str:
        if pages_checked == 0:
            return "unknown"
        chars_per_page = total_text_chars / pages_checked
        if chars_per_page > 1500:
            return "high"
        if chars_per_page > 200:
            return "medium"
        return "low"

    def _sample_page_indices(self, page_count: int, max_pages: int) -> list[int]:
        if page_count <= 0 or max_pages <= 0:
            return []
        if page_count <= max_pages:
            return list(range(page_count))
        if max_pages == 1:
            return [0]
        return sorted({round(index * (page_count - 1) / (max_pages - 1)) for index in range(max_pages)})
