from __future__ import annotations

import zipfile
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

from app.constants.parser_routes import PARSER_ROUTES
from app.utils.zip_utils import EncryptedArchiveError, UnsafeArchiveError, read_member, validate_archive


class PowerPointDetector:
    def inspect(self, file_path: Path, file_meta: dict[str, Any]) -> dict[str, Any]:
        extension = file_meta["extension"]
        if extension == ".ppt":
            subtype = "legacy_powerpoint"
            return {
                "detected_subtype": subtype,
                "recommended_parser": PARSER_ROUTES[subtype],
                "inspection": {"format": ".ppt", "requires_legacy_parser": True},
                "warnings": ["Legacy .ppt inspection is limited in V1."],
                "errors": [],
            }
        if str(file_meta.get("magic_signature", "")).startswith("d0cf11e0"):
            return self._password_result()

        try:
            with zipfile.ZipFile(file_path) as presentation:
                validate_archive(presentation)
                names = presentation.namelist()
                slide_files = [
                    name
                    for name in names
                    if name.startswith("ppt/slides/slide") and name.endswith(".xml")
                ]
                note_files = [
                    name
                    for name in names
                    if name.startswith("ppt/notesSlides/notesSlide") and name.endswith(".xml")
                ]
                if not slide_files:
                    raise KeyError("Presentation contains no slides.")
                notes_slide_count = self._meaningful_notes_count(presentation, note_files)
                media_files = [name for name in names if name.startswith("ppt/media/")]
                has_macros = "ppt/vbaProject.bin" in names or extension == ".pptm"
                has_tables = self._has_text_in_members(presentation, slide_files, "<a:tbl")
                has_embedded_video = any(
                    name.lower().endswith((".mp4", ".mov", ".m4v", ".avi", ".wmv"))
                    for name in media_files
                )
        except EncryptedArchiveError:
            return self._password_result()
        except (zipfile.BadZipFile, KeyError, OSError, RuntimeError, UnsafeArchiveError, ElementTree.ParseError):
            return self._corrupted_result()

        subtype = "standard_powerpoint"
        if has_macros:
            subtype = "macro_powerpoint"
        elif notes_slide_count:
            subtype = "powerpoint_with_notes"
        elif media_files:
            subtype = "powerpoint_with_images"

        return {
            "detected_subtype": subtype,
            "recommended_parser": PARSER_ROUTES[subtype],
            "inspection": {
                "slide_count": len(slide_files),
                "notes_slide_count": notes_slide_count,
                "notes_file_count": len(note_files),
                "media_count": len(media_files),
                "has_images_or_media": bool(media_files),
                "has_embedded_video": has_embedded_video,
                "has_tables": has_tables,
                "has_macros": has_macros,
                "is_corrupted": False,
                "is_large": file_meta["size_bytes"] > 50 * 1024 * 1024 or len(slide_files) > 100,
            },
            "warnings": ["Macro-enabled PowerPoint detected."] if has_macros else [],
            "errors": [],
        }

    def _has_text_in_members(self, presentation: zipfile.ZipFile, names: list[str], needle: str) -> bool:
        encoded = needle.encode("utf-8")
        for name in names:
            if encoded in read_member(presentation, name):
                return True
        return False

    def _meaningful_notes_count(self, presentation: zipfile.ZipFile, note_files: list[str]) -> int:
        count = 0
        for name in note_files:
            root = ElementTree.fromstring(read_member(presentation, name))
            if any(element.text and element.text.strip() for element in root.iter() if element.tag.endswith("}t")):
                count += 1
        return count

    def _password_result(self) -> dict[str, Any]:
        subtype = "password_powerpoint"
        return {
            "detected_subtype": subtype,
            "recommended_parser": PARSER_ROUTES[subtype],
            "inspection": {"is_password_protected": True, "is_corrupted": False},
            "warnings": ["PowerPoint presentation is encrypted or password protected."],
            "errors": [],
        }

    def _corrupted_result(self) -> dict[str, Any]:
        subtype = "corrupted_powerpoint"
        return {
            "detected_subtype": subtype,
            "recommended_parser": PARSER_ROUTES[subtype],
            "inspection": {"is_corrupted": True},
            "warnings": [],
            "errors": [{"code": subtype, "message": "PowerPoint file could not be safely opened."}],
        }
