import csv
import io
import json
from pathlib import Path
from typing import Tuple

from docx import Document as DocxDocument
from openpyxl import load_workbook
from pypdf import PdfReader


def extract_text(filename: str, data: bytes) -> Tuple[str, str | None]:
    """Extract readable text from supported formats. Never crashes on corrupt bytes."""
    ext = Path(filename).suffix.lower()
    try:
        if ext in {".txt", ".md"}:
            return data.decode("utf-8", errors="replace"), None
        if ext == ".json":
            parsed = json.loads(data.decode("utf-8"))
            return json.dumps(parsed, indent=2), None
        if ext == ".csv":
            reader = csv.reader(io.StringIO(data.decode("utf-8-sig")))
            lines = [" | ".join(row) for row in reader]
            return "\n".join(lines), None
        if ext == ".xlsx":
            wb = load_workbook(io.BytesIO(data), data_only=True, read_only=True)
            parts = []
            for sheet in wb.worksheets:
                parts.append(f"## Sheet: {sheet.title}")
                for row in sheet.iter_rows(values_only=True):
                    if any(cell is not None for cell in row):
                        parts.append(" | ".join("" if c is None else str(c) for c in row))
            wb.close()
            return "\n".join(parts), None
        if ext == ".pdf":
            reader = PdfReader(io.BytesIO(data))
            pages = [page.extract_text() or "" for page in reader.pages]
            return "\n\n".join(pages).strip(), None
        if ext == ".docx":
            doc = DocxDocument(io.BytesIO(data))
            return "\n".join(p.text for p in doc.paragraphs).strip(), None
        # Binary CAD formats carry metadata only in BL-003 (processed in BL-005)
        return f"CAD binary asset: {filename} ({len(data)} bytes)", None
    except Exception as exc:
        return "", f"Failed to extract text from {filename}: {exc}"
