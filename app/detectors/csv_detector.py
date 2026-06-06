from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

from app.constants.parser_routes import PARSER_ROUTES
from app.utils.text_utils import printable_ratio


class CsvDetector:
    SAMPLE_SIZE = 65536

    def inspect(self, file_path: Path, file_meta: dict[str, Any]) -> dict[str, Any]:
        with open(file_path, "rb") as file:
            raw = file.read(self.SAMPLE_SIZE)
        encoding = self._detect_encoding(raw)
        text = raw.decode(encoding, errors="replace")
        if printable_ratio(text) < 0.85:
            return self._corrupted_result()

        try:
            dialect = csv.Sniffer().sniff(text, delimiters=",\t;|")
            delimiter = dialect.delimiter
        except csv.Error:
            delimiter = "\t" if file_meta["extension"] == ".tsv" else ","

        try:
            rows = list(csv.reader(text.splitlines(), delimiter=delimiter))
        except csv.Error:
            return self._corrupted_result()
        column_counts = [len(row) for row in rows if row]
        inconsistent = len(set(column_counts)) > 1 if column_counts else False
        has_header = self._has_header(text)
        subtype = self._subtype(file_meta["extension"], delimiter, inconsistent)

        inspection = {
            "encoding": encoding,
            "delimiter": delimiter,
            "header_present": has_header,
            "column_count": max(column_counts) if column_counts else 0,
            "sample_row_count": len(rows),
            "has_inconsistent_columns": inconsistent,
            "has_quoted_fields": '"' in text,
            "is_large": file_meta["size_bytes"] > 25 * 1024 * 1024,
        }

        if inspection["is_large"] and subtype not in {"malformed_csv"}:
            subtype = "large_csv"

        return {
            "detected_subtype": subtype,
            "recommended_parser": PARSER_ROUTES[subtype],
            "inspection": inspection,
            "warnings": [],
            "errors": [],
        }

    def _detect_encoding(self, raw: bytes) -> str:
        if raw.startswith(b"\xff\xfe") or raw.startswith(b"\xfe\xff"):
            return "utf-16"
        try:
            raw.decode("utf-8")
            return "utf-8"
        except UnicodeDecodeError:
            return "latin-1"

    def _has_header(self, text: str) -> bool | str:
        try:
            return csv.Sniffer().has_header(text)
        except csv.Error:
            return "maybe"

    def _subtype(self, extension: str, delimiter: str, inconsistent: bool) -> str:
        if inconsistent:
            return "malformed_csv"
        if extension == ".tsv" or delimiter == "\t":
            return "tsv"
        if delimiter == "|":
            return "pipe_delimited"
        if delimiter == ";":
            return "semicolon_csv"
        return "standard_csv"

    def _corrupted_result(self) -> dict[str, Any]:
        subtype = "corrupted_csv"
        return {
            "detected_subtype": subtype,
            "recommended_parser": PARSER_ROUTES[subtype],
            "inspection": {"is_corrupted": True},
            "warnings": [],
            "errors": [{"code": subtype, "message": "CSV contains invalid or binary content."}],
        }
