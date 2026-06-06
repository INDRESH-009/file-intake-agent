from __future__ import annotations

from pathlib import Path
from typing import Any

from app.config.settings import MAX_FILE_SIZE_BYTES
from app.constants.error_codes import (
    EMPTY_FILE,
    FILE_NOT_FOUND,
    FILE_TOO_LARGE,
    INSPECTION_FAILED,
    NOT_A_FILE,
    UNREADABLE_FILE,
    UNSUPPORTED_FILE_TYPE,
)
from app.constants.parser_routes import PARSER_ROUTES
from app.detectors.csv_detector import CsvDetector
from app.detectors.excel_detector import ExcelDetector
from app.detectors.file_type_detector import detect_file_family
from app.detectors.image_detector import ImageDetector
from app.detectors.pdf_detector import PdfDetector
from app.detectors.powerpoint_detector import PowerPointDetector
from app.detectors.text_detector import TextDetector
from app.detectors.video_detector import VideoDetector
from app.detectors.word_detector import WordDetector
from app.schemas.file_intake_response_schema import Classification, FileIntakeResponse, FileMetadata
from app.utils.error_utils import error
from app.utils.file_utils import normalize_extension, read_magic_signature, safe_file_name
from app.utils.hash_utils import sha256_file
from app.utils.mime_utils import detect_mime_type


class FileIntakeAgent:
    def __init__(self) -> None:
        self.detectors = {
            "pdf": PdfDetector(),
            "excel": ExcelDetector(),
            "csv": CsvDetector(),
            "word": WordDetector(),
            "powerpoint": PowerPointDetector(),
            "image": ImageDetector(),
            "text": TextDetector(),
            "video": VideoDetector(),
        }

    def inspect_file(self, file_path: str) -> dict[str, Any]:
        path = Path(file_path)
        try:
            validation = self._validate_path(path)
        except OSError:
            return FileIntakeResponse(
                status="error",
                errors=[error(UNREADABLE_FILE, "File metadata could not be read.")],
            ).model_dump()
        if validation:
            return validation.model_dump()

        try:
            file_meta = self._build_file_metadata(path)
        except OSError:
            return FileIntakeResponse(
                status="error",
                errors=[error(UNREADABLE_FILE, "File could not be read.")],
            ).model_dump()
        family_info = detect_file_family(path, file_meta.mime_type)

        if not family_info["is_supported"]:
            response = FileIntakeResponse(
                status="unsupported",
                file=file_meta,
                classification=Classification(
                    detected_family="unsupported",
                    detected_subtype="unsupported",
                    is_supported=False,
                    recommended_parser=PARSER_ROUTES["unsupported"],
                ),
                errors=[error(UNSUPPORTED_FILE_TYPE, f"Extension {file_meta.extension or '(none)'} is not supported.")],
            )
            return response.model_dump()

        detector = self.detectors[str(family_info["detected_family"])]
        try:
            detector_result = detector.inspect(path, file_meta.model_dump())
        except Exception:
            detector_result = {
                "detected_subtype": "inspection_failed",
                "recommended_parser": PARSER_ROUTES["inspection_failed"],
                "inspection": {},
                "warnings": [],
                "errors": [error(INSPECTION_FAILED, "File inspection failed unexpectedly.")],
            }
        warnings = detector_result.get("warnings", [])

        response = FileIntakeResponse(
            status="success" if not detector_result.get("errors") else "error",
            file=file_meta,
            classification=Classification(
                detected_family=str(family_info["detected_family"]),
                detected_subtype=detector_result["detected_subtype"],
                is_supported=True,
                recommended_parser=detector_result["recommended_parser"],
            ),
            inspection=detector_result.get("inspection", {}),
            warnings=warnings,
            errors=detector_result.get("errors", []),
        )
        return response.model_dump()

    def _validate_path(self, path: Path) -> FileIntakeResponse | None:
        if not path.exists():
            return FileIntakeResponse(status="error", errors=[error(FILE_NOT_FOUND, "File path does not exist.")])
        if not path.is_file():
            return FileIntakeResponse(status="error", errors=[error(NOT_A_FILE, "Path exists but is not a file.")])
        size_bytes = path.stat().st_size
        if size_bytes == 0:
            file_meta = FileMetadata(
                file_name=safe_file_name(path),
                file_path=str(path),
                extension=normalize_extension(path),
                mime_type=None,
                magic_signature=None,
                size_bytes=0,
                sha256=None,
            )
            return FileIntakeResponse(status="error", file=file_meta, errors=[error(EMPTY_FILE, "File is empty.")])
        if size_bytes > MAX_FILE_SIZE_BYTES:
            file_meta = FileMetadata(
                file_name=safe_file_name(path),
                file_path=str(path),
                extension=normalize_extension(path),
                mime_type=detect_mime_type(path),
                magic_signature=read_magic_signature(path),
                size_bytes=size_bytes,
                sha256=None,
            )
            return FileIntakeResponse(
                status="error",
                file=file_meta,
                errors=[error(FILE_TOO_LARGE, f"File exceeds configured max size of {MAX_FILE_SIZE_BYTES} bytes.")],
            )
        return None

    def _build_file_metadata(self, path: Path) -> FileMetadata:
        return FileMetadata(
            file_name=safe_file_name(path),
            file_path=str(path),
            extension=normalize_extension(path),
            mime_type=detect_mime_type(path),
            magic_signature=read_magic_signature(path),
            size_bytes=path.stat().st_size,
            sha256=sha256_file(path),
        )
