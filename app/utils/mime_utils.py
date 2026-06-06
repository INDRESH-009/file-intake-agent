from __future__ import annotations

import mimetypes
from pathlib import Path


SIGNATURE_MIME_TYPES = (
    (b"%PDF", "application/pdf"),
    (b"PK\x03\x04", "application/zip"),
    (b"\x89PNG\r\n\x1a\n", "image/png"),
    (b"\xff\xd8\xff", "image/jpeg"),
    (b"\x00\x00\x00", "video/mp4"),
    (b"GIF87a", "image/gif"),
    (b"GIF89a", "image/gif"),
    (b"BM", "image/bmp"),
)


def detect_mime_type(file_path: str | Path) -> str | None:
    with open(file_path, "rb") as file:
        header = file.read(16)

    for signature, mime_type in SIGNATURE_MIME_TYPES:
        if header.startswith(signature):
            return mime_type

    guessed_type, _ = mimetypes.guess_type(str(file_path))
    return guessed_type
