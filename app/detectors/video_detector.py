from __future__ import annotations

from pathlib import Path
from typing import Any

from app.constants.parser_routes import PARSER_ROUTES


class VideoDetector:
    def inspect(self, file_path: Path, file_meta: dict[str, Any]) -> dict[str, Any]:
        try:
            is_mp4_like, major_brand = self._inspect_container(file_path, file_meta["size_bytes"])
        except OSError:
            subtype = "corrupted_video"
            return {
                "detected_subtype": subtype,
                "recommended_parser": PARSER_ROUTES[subtype],
                "inspection": {"is_corrupted": True},
                "warnings": [],
                "errors": [{"code": "corrupted_video", "message": "Video file could not be opened."}],
            }

        if not is_mp4_like:
            return self._corrupted_result(file_meta)
        subtype = "large_video" if file_meta["size_bytes"] > 100 * 1024 * 1024 else "standard_video"

        return {
            "detected_subtype": subtype,
            "recommended_parser": PARSER_ROUTES[subtype],
            "inspection": {
                "container": file_meta["extension"].lstrip("."),
                "mime_type": file_meta.get("mime_type"),
                "is_mp4_like": is_mp4_like,
                "major_brand": major_brand,
                "duration_seconds": None,
                "has_audio": "unknown",
                "has_video": "unknown",
                "is_corrupted": False,
                "is_large": subtype == "large_video",
            },
            "warnings": ["Install/use ffprobe later for duration, codec, audio-track inspection."],
            "errors": [],
        }

    def _inspect_container(self, file_path: Path, file_size: int) -> tuple[bool, str | None]:
        offset = 0
        box_count = 0
        has_ftyp = False
        has_media_box = False
        major_brand = None

        with open(file_path, "rb") as file:
            while offset + 8 <= file_size and box_count < 10000:
                file.seek(offset)
                header = file.read(16)
                if len(header) < 8:
                    return False, major_brand

                box_size = int.from_bytes(header[:4], "big")
                box_type = header[4:8]
                header_size = 8
                if box_size == 1:
                    if len(header) < 16:
                        return False, major_brand
                    box_size = int.from_bytes(header[8:16], "big")
                    header_size = 16
                elif box_size == 0:
                    box_size = file_size - offset

                if box_size < header_size or offset + box_size > file_size:
                    return False, major_brand

                if box_type == b"ftyp":
                    file.seek(offset + header_size)
                    brand = file.read(4)
                    if len(brand) != 4:
                        return False, major_brand
                    major_brand = brand.decode("ascii", errors="replace").strip() or None
                    has_ftyp = True
                elif box_type in {b"moov", b"mdat"}:
                    has_media_box = True

                offset += box_size
                box_count += 1

        return has_ftyp and has_media_box and offset == file_size, major_brand

    def _corrupted_result(self, file_meta: dict[str, Any]) -> dict[str, Any]:
        subtype = "corrupted_video"
        return {
            "detected_subtype": subtype,
            "recommended_parser": PARSER_ROUTES[subtype],
            "inspection": {
                "container": file_meta["extension"].lstrip("."),
                "is_mp4_like": False,
                "is_corrupted": True,
            },
            "warnings": [],
            "errors": [{"code": subtype, "message": "Video container signature is invalid."}],
        }
