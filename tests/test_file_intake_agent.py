from pathlib import Path
import zipfile

from app.agents.file_intake_agent import FileIntakeAgent


def test_missing_file_returns_error(tmp_path: Path) -> None:
    result = FileIntakeAgent().inspect_file(str(tmp_path / "missing.pdf"))

    assert result["status"] == "error"
    assert result["errors"][0]["code"] == "file_not_found"


def test_empty_file_returns_error(tmp_path: Path) -> None:
    file_path = tmp_path / "empty.csv"
    file_path.write_bytes(b"")

    result = FileIntakeAgent().inspect_file(str(file_path))

    assert result["status"] == "error"
    assert result["errors"][0]["code"] == "empty_file"


def test_csv_routes_to_csv_parser(tmp_path: Path) -> None:
    file_path = tmp_path / "sample.csv"
    file_path.write_text("name,amount\nA,10\nB,20\n", encoding="utf-8")

    result = FileIntakeAgent().inspect_file(str(file_path))

    assert result["status"] == "success"
    assert result["classification"]["detected_family"] == "csv"
    assert result["classification"]["recommended_parser"] == "csv_parser_agent"
    assert result["inspection"]["column_count"] == 2


def test_tsv_detects_tab_delimiter(tmp_path: Path) -> None:
    file_path = tmp_path / "sample.tsv"
    file_path.write_text("name\tamount\nA\t10\n", encoding="utf-8")

    result = FileIntakeAgent().inspect_file(str(file_path))

    assert result["classification"]["detected_subtype"] == "tsv"
    assert result["inspection"]["delimiter"] == "\t"


def test_unsupported_file_routes_to_unsupported_handler(tmp_path: Path) -> None:
    file_path = tmp_path / "sample.xyz"
    file_path.write_bytes(b"not empty")

    result = FileIntakeAgent().inspect_file(str(file_path))

    assert result["status"] == "unsupported"
    assert result["classification"]["recommended_parser"] == "unsupported_handler"


def test_pptx_routes_to_powerpoint_parser(tmp_path: Path) -> None:
    file_path = tmp_path / "sample.pptx"
    with zipfile.ZipFile(file_path, "w") as pptx:
        pptx.writestr("ppt/slides/slide1.xml", "<p:sld></p:sld>")

    result = FileIntakeAgent().inspect_file(str(file_path))

    assert result["status"] == "success"
    assert result["classification"]["detected_family"] == "powerpoint"
    assert result["classification"]["recommended_parser"] == "powerpoint_parser_agent"
    assert result["inspection"]["slide_count"] == 1


def test_pptx_ignores_empty_notes_files(tmp_path: Path) -> None:
    file_path = tmp_path / "sample.pptx"
    with zipfile.ZipFile(file_path, "w") as pptx:
        pptx.writestr("ppt/slides/slide1.xml", "<p:sld></p:sld>")
        pptx.writestr(
            "ppt/notesSlides/notesSlide1.xml",
            '<p:notes xmlns:p="notes" xmlns:a="drawing"><a:t>  </a:t></p:notes>',
        )

    result = FileIntakeAgent().inspect_file(str(file_path))

    assert result["classification"]["detected_subtype"] == "standard_powerpoint"
    assert result["inspection"]["notes_slide_count"] == 0
    assert result["inspection"]["notes_file_count"] == 1


def test_mp4_routes_to_video_parser(tmp_path: Path) -> None:
    file_path = tmp_path / "sample.mp4"
    file_path.write_bytes(
        b"\x00\x00\x00\x18ftypisom\x00\x00\x02\x00isomiso2"
        b"\x00\x00\x00\x08mdat"
    )

    result = FileIntakeAgent().inspect_file(str(file_path))

    assert result["status"] == "success"
    assert result["classification"]["detected_family"] == "video"
    assert result["classification"]["recommended_parser"] == "video_parser_agent"
    assert result["inspection"]["major_brand"] == "isom"
