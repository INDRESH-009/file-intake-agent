from pathlib import Path
import zipfile

from app.agents.file_intake_agent import FileIntakeAgent


def test_rejects_oversized_file_before_hashing(tmp_path: Path, monkeypatch) -> None:
    file_path = tmp_path / "large.txt"
    file_path.write_bytes(b"12345")
    monkeypatch.setattr("app.agents.file_intake_agent.MAX_FILE_SIZE_BYTES", 4)
    monkeypatch.setattr(
        "app.agents.file_intake_agent.sha256_file",
        lambda _: (_ for _ in ()).throw(AssertionError("oversized file should not be hashed")),
    )

    result = FileIntakeAgent().inspect_file(str(file_path))

    assert result["status"] == "error"
    assert result["errors"][0]["code"] == "file_too_large"
    assert result["file"]["sha256"] is None


def test_malformed_excel_xml_returns_corrupted_response(tmp_path: Path) -> None:
    file_path = tmp_path / "bad.xlsx"
    with zipfile.ZipFile(file_path, "w") as workbook:
        workbook.writestr("xl/workbook.xml", "<broken")

    result = FileIntakeAgent().inspect_file(str(file_path))

    assert result["status"] == "error"
    assert result["classification"]["detected_subtype"] == "corrupted_excel"


def test_empty_excel_package_returns_corrupted_response(tmp_path: Path) -> None:
    file_path = tmp_path / "empty.xlsx"
    with zipfile.ZipFile(file_path, "w"):
        pass

    result = FileIntakeAgent().inspect_file(str(file_path))

    assert result["status"] == "error"
    assert result["classification"]["detected_subtype"] == "corrupted_excel"


def test_excel_with_blank_sheet_returns_empty_response(tmp_path: Path) -> None:
    file_path = tmp_path / "blank.xlsx"
    workbook_xml = (
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<sheets><sheet name="Sheet1"/></sheets></workbook>'
    )
    worksheet_xml = (
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        "<sheetData/></worksheet>"
    )
    with zipfile.ZipFile(file_path, "w") as workbook:
        workbook.writestr("xl/workbook.xml", workbook_xml)
        workbook.writestr("xl/worksheets/sheet1.xml", worksheet_xml)

    result = FileIntakeAgent().inspect_file(str(file_path))

    assert result["status"] == "error"
    assert result["classification"]["detected_subtype"] == "empty_excel"
    assert result["inspection"]["is_empty_workbook"] is True


def test_excel_with_populated_cell_is_not_empty(tmp_path: Path) -> None:
    file_path = tmp_path / "populated.xlsx"
    workbook_xml = (
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<sheets><sheet name="Sheet1"/></sheets></workbook>'
    )
    worksheet_xml = (
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<sheetData><row r="1"><c r="A1" t="n"><v>1</v></c></row></sheetData></worksheet>'
    )
    with zipfile.ZipFile(file_path, "w") as workbook:
        workbook.writestr("xl/workbook.xml", workbook_xml)
        workbook.writestr("xl/worksheets/sheet1.xml", worksheet_xml)

    result = FileIntakeAgent().inspect_file(str(file_path))

    assert result["status"] == "success"
    assert result["classification"]["detected_subtype"] == "standard_excel"
    assert result["inspection"]["is_empty_workbook"] is False


def test_malformed_powerpoint_notes_return_corrupted_response(tmp_path: Path) -> None:
    file_path = tmp_path / "bad.pptx"
    with zipfile.ZipFile(file_path, "w") as presentation:
        presentation.writestr("ppt/slides/slide1.xml", "<p:sld/>")
        presentation.writestr("ppt/notesSlides/notesSlide1.xml", "<broken")

    result = FileIntakeAgent().inspect_file(str(file_path))

    assert result["status"] == "error"
    assert result["classification"]["detected_subtype"] == "corrupted_powerpoint"


def test_empty_powerpoint_package_returns_corrupted_response(tmp_path: Path) -> None:
    file_path = tmp_path / "empty.pptx"
    with zipfile.ZipFile(file_path, "w"):
        pass

    result = FileIntakeAgent().inspect_file(str(file_path))

    assert result["status"] == "error"
    assert result["classification"]["detected_subtype"] == "corrupted_powerpoint"


def test_macro_word_routing_takes_priority_over_tables(tmp_path: Path) -> None:
    file_path = tmp_path / "macro.docm"
    with zipfile.ZipFile(file_path, "w") as document:
        document.writestr("word/document.xml", "<w:document><w:tbl/></w:document>")
        document.writestr("word/vbaProject.bin", b"macro")

    result = FileIntakeAgent().inspect_file(str(file_path))

    assert result["classification"]["detected_subtype"] == "macro_word"
    assert result["classification"]["recommended_parser"] == "word_parser_agent_with_macro_warning"


def test_macro_excel_routing_takes_priority_over_size(tmp_path: Path) -> None:
    file_path = tmp_path / "macro.xlsm"
    sheets = "".join(f'<sheet name="Sheet{index}"/>' for index in range(26))
    workbook_xml = (
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f"<sheets>{sheets}</sheets></workbook>"
    )
    with zipfile.ZipFile(file_path, "w") as workbook:
        workbook.writestr("xl/workbook.xml", workbook_xml)
        workbook.writestr("xl/vbaProject.bin", b"macro")

    result = FileIntakeAgent().inspect_file(str(file_path))

    assert result["classification"]["detected_subtype"] == "macro_excel"
    assert result["classification"]["recommended_parser"] == "excel_parser_agent_with_macro_warning"


def test_macro_powerpoint_routing_takes_priority_over_notes(tmp_path: Path) -> None:
    file_path = tmp_path / "macro.pptm"
    with zipfile.ZipFile(file_path, "w") as presentation:
        presentation.writestr("ppt/slides/slide1.xml", "<p:sld/>")
        presentation.writestr(
            "ppt/notesSlides/notesSlide1.xml",
            '<p:notes xmlns:p="notes" xmlns:a="drawing"><a:t>note</a:t></p:notes>',
        )
        presentation.writestr("ppt/vbaProject.bin", b"macro")

    result = FileIntakeAgent().inspect_file(str(file_path))

    assert result["classification"]["detected_subtype"] == "macro_powerpoint"
    assert result["classification"]["recommended_parser"] == "powerpoint_parser_agent_with_macro_warning"


def test_unsafe_archive_returns_corrupted_response(tmp_path: Path, monkeypatch) -> None:
    file_path = tmp_path / "unsafe.docx"
    with zipfile.ZipFile(file_path, "w") as document:
        document.writestr("word/document.xml", "<w:document/>")
        document.writestr("word/extra.xml", "<extra/>")
    monkeypatch.setattr("app.utils.zip_utils.MAX_ARCHIVE_ENTRIES", 1)

    result = FileIntakeAgent().inspect_file(str(file_path))

    assert result["status"] == "error"
    assert result["classification"]["detected_subtype"] == "corrupted_word"


def test_modern_office_ole_signature_routes_to_password_handler(tmp_path: Path) -> None:
    file_path = tmp_path / "encrypted.xlsx"
    file_path.write_bytes(bytes.fromhex("d0cf11e0a1b11ae1") + b"encrypted")

    result = FileIntakeAgent().inspect_file(str(file_path))

    assert result["classification"]["detected_subtype"] == "password_excel"
    assert result["classification"]["recommended_parser"] == "password_required_handler"


def test_fake_video_returns_corrupted_response(tmp_path: Path) -> None:
    file_path = tmp_path / "fake.mp4"
    file_path.write_bytes(b"\x00\x01\x02not-a-video")

    result = FileIntakeAgent().inspect_file(str(file_path))

    assert result["status"] == "error"
    assert result["classification"]["detected_subtype"] == "corrupted_video"


def test_truncated_video_with_ftyp_returns_corrupted_response(tmp_path: Path) -> None:
    file_path = tmp_path / "truncated.mp4"
    file_path.write_bytes(b"\x00\x00\x00\x18ftypisom\x00\x00\x02\x00isomiso2")

    result = FileIntakeAgent().inspect_file(str(file_path))

    assert result["status"] == "error"
    assert result["classification"]["detected_subtype"] == "corrupted_video"


def test_binary_text_returns_corrupted_response(tmp_path: Path) -> None:
    file_path = tmp_path / "binary.txt"
    file_path.write_bytes(b"\x00\x01\x02\x03binary")

    result = FileIntakeAgent().inspect_file(str(file_path))

    assert result["status"] == "error"
    assert result["classification"]["detected_subtype"] == "corrupted_text"


def test_binary_csv_returns_corrupted_response(tmp_path: Path) -> None:
    file_path = tmp_path / "binary.csv"
    file_path.write_bytes(b"\x00\x01\x02\x03binary")

    result = FileIntakeAgent().inspect_file(str(file_path))

    assert result["status"] == "error"
    assert result["classification"]["detected_subtype"] == "corrupted_csv"


def test_unexpected_detector_exception_returns_structured_error(tmp_path: Path, monkeypatch) -> None:
    file_path = tmp_path / "sample.txt"
    file_path.write_text("hello", encoding="utf-8")
    agent = FileIntakeAgent()
    monkeypatch.setattr(agent.detectors["text"], "inspect", lambda *_: 1 / 0)

    result = agent.inspect_file(str(file_path))

    assert result["status"] == "error"
    assert result["classification"]["detected_subtype"] == "inspection_failed"
