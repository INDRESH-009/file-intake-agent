from __future__ import annotations

from pathlib import Path
from typing import Any

from app.constants.parser_routes import PARSER_ROUTES
from app.utils.text_utils import printable_ratio


class TextDetector:
    def inspect(self, file_path: Path, file_meta: dict[str, Any]) -> dict[str, Any]:
        with open(file_path, "rb") as file:
            sample = file.read(65536)
        encoding = "utf-16" if sample.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8"
        try:
            text = sample.decode(encoding)
        except UnicodeDecodeError:
            encoding = "latin-1"
            text = sample.decode(encoding)

        if printable_ratio(text) < 0.85:
            subtype = "corrupted_text"
            return {
                "detected_subtype": subtype,
                "recommended_parser": PARSER_ROUTES[subtype],
                "inspection": {"encoding": encoding, "is_binary": True, "is_corrupted": True},
                "warnings": [],
                "errors": [{"code": subtype, "message": "Text file contains binary content."}],
            }

        subtype = "standard_text"
        return {
            "detected_subtype": subtype,
            "recommended_parser": PARSER_ROUTES[subtype],
            "inspection": {
                "encoding": encoding,
                "line_count_sample": sample.count(b"\n") + int(bool(sample)),
                "is_binary": False,
                "is_corrupted": False,
            },
            "warnings": [],
            "errors": [],
        }
