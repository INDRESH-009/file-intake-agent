from __future__ import annotations

from pathlib import Path

from app.constants.supported_extensions import FILE_FAMILY_BY_EXTENSION


def detect_file_family(file_path: str | Path, mime_type: str | None = None) -> dict[str, str | bool | None]:
    extension = Path(file_path).suffix.lower()
    family = FILE_FAMILY_BY_EXTENSION.get(extension, "unsupported")

    if family == "unsupported" and mime_type:
        if mime_type == "application/pdf":
            family = "pdf"
        elif mime_type.startswith("image/"):
            family = "image"
        elif mime_type.startswith("text/"):
            family = "text"

    return {
        "detected_family": family,
        "extension": extension,
        "is_supported": family != "unsupported",
    }
