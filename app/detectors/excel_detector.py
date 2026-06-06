from __future__ import annotations

import zipfile
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

from app.constants.parser_routes import PARSER_ROUTES
from app.utils.zip_utils import EncryptedArchiveError, UnsafeArchiveError, read_member, validate_archive


class ExcelDetector:
    def inspect(self, file_path: Path, file_meta: dict[str, Any]) -> dict[str, Any]:
        extension = file_meta["extension"]
        if extension == ".xls":
            return self._legacy_result()
        if str(file_meta.get("magic_signature", "")).startswith("d0cf11e0"):
            return self._password_result()

        try:
            with zipfile.ZipFile(file_path) as workbook:
                validate_archive(workbook)
                names = workbook.namelist()
                sheet_names = self._sheet_names(workbook)
                has_macros = "xl/vbaProject.bin" in names or extension == ".xlsm"
                hidden_sheets = self._has_hidden_sheets(workbook)
                has_formulas = self._has_text_in_members(workbook, names, "<f")
                has_merged_cells = self._has_text_in_members(workbook, names, "<mergeCell")
                has_content = self._has_worksheet_content(workbook, names)
        except EncryptedArchiveError:
            return self._password_result()
        except (zipfile.BadZipFile, KeyError, OSError, RuntimeError, UnsafeArchiveError, ElementTree.ParseError):
            return self._corrupted_result()

        subtype = "standard_excel"
        if has_macros:
            subtype = "macro_excel"
        elif not sheet_names or not has_content:
            subtype = "empty_excel"
        elif file_meta["size_bytes"] > 25 * 1024 * 1024 or len(sheet_names) > 25:
            subtype = "large_excel"

        is_empty_workbook = subtype == "empty_excel"
        return {
            "detected_subtype": subtype,
            "recommended_parser": PARSER_ROUTES[subtype],
            "inspection": {
                "sheet_count": len(sheet_names),
                "sheet_names": sheet_names,
                "has_macros": has_macros,
                "has_hidden_sheets": hidden_sheets,
                "has_formulas": has_formulas,
                "has_merged_cells": has_merged_cells,
                "is_empty_workbook": is_empty_workbook,
                "is_password_protected": False,
                "is_corrupted": False,
            },
            "warnings": ["Macro-enabled workbook detected."] if has_macros else [],
            "errors": (
                [{"code": subtype, "message": "Excel workbook contains no populated cells."}]
                if is_empty_workbook
                else []
            ),
        }

    def _legacy_result(self) -> dict[str, Any]:
        subtype = "legacy_excel"
        return {
            "detected_subtype": subtype,
            "recommended_parser": PARSER_ROUTES[subtype],
            "inspection": {"format": ".xls", "requires_legacy_parser": True},
            "warnings": ["Legacy .xls inspection is limited in V1."],
            "errors": [],
        }

    def _sheet_names(self, workbook: zipfile.ZipFile) -> list[str]:
        xml = read_member(workbook, "xl/workbook.xml")
        root = ElementTree.fromstring(xml)
        namespace = {"main": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
        sheets = root.findall(".//main:sheet", namespace)
        return [sheet.attrib.get("name", "") for sheet in sheets if sheet.attrib.get("name")]

    def _has_hidden_sheets(self, workbook: zipfile.ZipFile) -> bool:
        xml = read_member(workbook, "xl/workbook.xml")
        return b'state="hidden"' in xml or b'state="veryHidden"' in xml

    def _has_text_in_members(self, workbook: zipfile.ZipFile, names: list[str], needle: str) -> bool:
        encoded = needle.encode("utf-8")
        for name in names:
            if name.startswith("xl/worksheets/") and name.endswith(".xml"):
                if encoded in read_member(workbook, name):
                    return True
        return False

    def _has_worksheet_content(self, workbook: zipfile.ZipFile, names: list[str]) -> bool:
        namespace = {"main": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
        for name in names:
            if not (name.startswith("xl/worksheets/") and name.endswith(".xml")):
                continue
            root = ElementTree.fromstring(read_member(workbook, name))
            for cell in root.findall(".//main:c", namespace):
                formula = cell.find("main:f", namespace)
                value = cell.find("main:v", namespace)
                inline_text = cell.find(".//main:t", namespace)
                if formula is not None or value is not None or (inline_text is not None and inline_text.text):
                    return True
        return False

    def _password_result(self) -> dict[str, Any]:
        subtype = "password_excel"
        return {
            "detected_subtype": subtype,
            "recommended_parser": PARSER_ROUTES[subtype],
            "inspection": {"is_password_protected": True, "is_corrupted": False},
            "warnings": ["Excel workbook is encrypted or password protected."],
            "errors": [],
        }

    def _corrupted_result(self) -> dict[str, Any]:
        subtype = "corrupted_excel"
        return {
            "detected_subtype": subtype,
            "recommended_parser": PARSER_ROUTES[subtype],
            "inspection": {"is_corrupted": True},
            "warnings": [],
            "errors": [{"code": subtype, "message": "Excel workbook could not be safely opened."}],
        }
