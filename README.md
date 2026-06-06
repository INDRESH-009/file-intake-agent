# File Intake Agent

Stateless classifier, validator, and router for uploaded files.

The agent does not fully parse document content. It validates a file, detects its family and subtype, identifies special handling needs, and recommends the next downstream parser.

Files larger than the configured maximum are rejected before hashing or inspection. Office ZIP packages are also checked for entry-count, member-size, expanded-size, and encryption limits before their contents are read.

## Supported MVP Types

- PDF: `.pdf`
- Excel: `.xlsx`, `.xls`, `.xlsm`
- CSV/TSV: `.csv`, `.tsv`
- Word: `.docx`, `.doc`, `.docm`
- PowerPoint: `.pptx`, `.pptm`, `.ppt`
- Images: `.png`, `.jpg`, `.jpeg`, `.webp`, `.tiff`, `.bmp`
- Text: `.txt`, `.log`
- Video: `.mp4`, `.mov`, `.m4v`

## Run

```bash
python -m app.main sample_files/sample.csv
```

## Test

```bash
pytest
```

## Example Output

```json
{
  "status": "success",
  "agent_name": "file_intake_agent",
  "file": {
    "file_name": "invoice.pdf",
    "extension": ".pdf",
    "mime_type": "application/pdf",
    "size_bytes": 245120,
    "sha256": "..."
  },
  "classification": {
    "detected_family": "pdf",
    "detected_subtype": "digital_pdf",
    "is_supported": true,
    "recommended_parser": "pdf_parser_agent"
  },
  "inspection": {},
  "warnings": [],
  "errors": []
}
```
