from __future__ import annotations

from pathlib import Path
from typing import Any

from app.constants.parser_routes import PARSER_ROUTES


class ImageDetector:
    def inspect(self, file_path: Path, file_meta: dict[str, Any]) -> dict[str, Any]:
        try:
            from PIL import Image
        except ImportError:
            return self._limited_result(file_meta)

        try:
            with Image.open(file_path) as image:
                width, height = image.size
                image_format = image.format.lower() if image.format else file_meta["extension"].lstrip(".")
                image.verify()
        except Exception:
            return {
                "detected_subtype": "corrupted_image",
                "recommended_parser": "error_handler",
                "inspection": {"is_corrupted": True},
                "warnings": [],
                "errors": [{"code": "corrupted_image", "message": "Image could not be opened."}],
            }

        subtype = "standard_image"
        if width < 800 or height < 800:
            subtype = "low_resolution_image"

        return {
            "detected_subtype": subtype,
            "recommended_parser": PARSER_ROUTES[subtype],
            "inspection": {
                "image_format": image_format,
                "width": width,
                "height": height,
                "is_low_resolution": subtype == "low_resolution_image",
                "is_corrupted": False,
            },
            "warnings": ["Low resolution image may need preprocessing before OCR."] if subtype == "low_resolution_image" else [],
            "errors": [],
        }

    def _limited_result(self, file_meta: dict[str, Any]) -> dict[str, Any]:
        subtype = "standard_image"
        return {
            "detected_subtype": subtype,
            "recommended_parser": PARSER_ROUTES[subtype],
            "inspection": {"image_format": file_meta["extension"].lstrip("."), "metadata_available": False},
            "warnings": ["Install Pillow for image dimension and corruption checks."],
            "errors": [],
        }
