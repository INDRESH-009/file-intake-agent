from app.detectors.pdf_detector import PdfDetector


def test_classifies_text_pages_with_some_images_as_digital() -> None:
    assert PdfDetector()._classify_subtype(pages_checked=5, text_pages=5, image_heavy_pages=1) == "digital_pdf"


def test_classifies_text_and_scanned_pages_as_mixed() -> None:
    assert PdfDetector()._classify_subtype(pages_checked=2, text_pages=1, image_heavy_pages=1) == "mixed_pdf"


def test_classifies_image_pages_without_text_as_scanned() -> None:
    assert PdfDetector()._classify_subtype(pages_checked=5, text_pages=0, image_heavy_pages=5) == "scanned_pdf"


def test_samples_pages_across_entire_document() -> None:
    assert PdfDetector()._sample_page_indices(page_count=10, max_pages=5) == [0, 2, 4, 7, 9]
