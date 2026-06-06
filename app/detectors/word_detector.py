from __future__ import annotations

import zipfile
from pathlib import Path
from typing import Any

from app.constants.parser_routes import PARSER_ROUTES
from app.utils.zip_utils import EncryptedArchiveError, UnsafeArchiveError, read_member, validate_archive


class WordDetector:
    def inspect(self, file_path: Path, file_meta: dict[str, Any]) -> dict[str, Any]:
        extension = file_meta["extension"]
        if extension == ".doc":
            subtype = "legacy_word"
            return {
                "detected_subtype": subtype,
                "recommended_parser": PARSER_ROUTES[subtype],
                "inspection": {"format": ".doc", "requires_legacy_parser": True},
                "warnings": ["Legacy .doc inspection is limited in V1."],
                "errors": [],
            }
        if str(file_meta.get("magic_signature", "")).startswith("d0cf11e0"):
            return self._password_result()

        try:
            with zipfile.ZipFile(file_path) as document:
                validate_archive(document)
                names = document.namelist()
                main_xml = read_member(document, "word/document.xml")
        except EncryptedArchiveError:
            return self._password_result()
        except (zipfile.BadZipFile, KeyError, OSError, RuntimeError, UnsafeArchiveError):
            return self._corrupted_result()

        has_tables = b"<w:tbl" in main_xml
        has_images = any(name.startswith("word/media/") for name in names)
        has_macros = "word/vbaProject.bin" in names or extension == ".docm"
        subtype = "standard_word"
        if has_macros:
            subtype = "macro_word"
        elif has_tables:
            subtype = "word_with_tables"
        elif has_images:
            subtype = "word_with_images"

        return {
            "detected_subtype": subtype,
            "recommended_parser": PARSER_ROUTES[subtype],
            "inspection": {
                "has_tables": has_tables,
                "has_images": has_images,
                "has_macros": has_macros,
                "has_headers_or_footers": any(name.startswith(("word/header", "word/footer")) for name in names),
                "has_comments": "word/comments.xml" in names,
                "is_password_protected": False,
                "is_corrupted": False,
                "is_large": file_meta["size_bytes"] > 25 * 1024 * 1024,
            },
            "warnings": ["Macro-enabled Word document detected."] if has_macros else [],
            "errors": [],
        }

    def _password_result(self) -> dict[str, Any]:
        subtype = "password_word"
        return {
            "detected_subtype": subtype,
            "recommended_parser": PARSER_ROUTES[subtype],
            "inspection": {"is_password_protected": True, "is_corrupted": False},
            "warnings": ["Word document is encrypted or password protected."],
            "errors": [],
        }

    def _corrupted_result(self) -> dict[str, Any]:
        subtype = "corrupted_word"
        return {
            "detected_subtype": subtype,
            "recommended_parser": PARSER_ROUTES[subtype],
            "inspection": {"is_corrupted": True},
            "warnings": [],
            "errors": [{"code": subtype, "message": "Word document could not be safely opened."}],
        }
