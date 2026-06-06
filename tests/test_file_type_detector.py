from app.detectors.file_type_detector import detect_file_family


def test_detects_pdf_by_extension() -> None:
    result = detect_file_family("invoice.pdf", None)

    assert result["detected_family"] == "pdf"
    assert result["is_supported"] is True


def test_detects_unsupported_extension() -> None:
    result = detect_file_family("invoice.bin", None)

    assert result["detected_family"] == "unsupported"
    assert result["is_supported"] is False
