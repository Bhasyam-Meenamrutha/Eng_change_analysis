import csv
import io
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from openpyxl import load_workbook
from sqlalchemy.orm import Session

from app.models.bom import BomItem
from app.models.supplier import Supplier

VALID_PART_IDS = {
    "PART-AID-001",
    "PART-RSP-002",
    "PART-FSP-003",
    "PART-SSH-004",
    "PART-FGR-005",
    "PART-SSK-006",
}

BOM_REQUIRED_COLS = {"part_number", "part_name", "level", "material", "quantity", "revision", "unit_cost"}
SUPPLIER_REQUIRED_COLS = {"name", "tier", "lead_time_days", "ppap_status", "parts_supplied"}


def _read_rows(filename: str, data: bytes) -> List[Dict[str, str]]:
    ext = Path(filename).suffix.lower()
    if ext == ".csv":
        reader = csv.DictReader(io.StringIO(data.decode("utf-8-sig")))
        if not reader.fieldnames:
            raise ValueError("CSV file is missing a header row.")
        return [
            {str(k).strip().lower(): ("" if v is None else str(v).strip()) for k, v in row.items() if k is not None}
            for row in reader
            if any(v for v in row.values())
        ]
    if ext == ".xlsx":
        wb = load_workbook(io.BytesIO(data), data_only=True, read_only=True)
        ws = wb.active
        all_rows = list(ws.iter_rows(values_only=True))
        wb.close()
        if not all_rows:
            raise ValueError("XLSX workbook is empty.")
        headers = [str(h or "").strip().lower() for h in all_rows[0]]
        result = []
        for raw in all_rows[1:]:
            if not any(cell is not None for cell in raw):
                continue
            row = {headers[i]: ("" if i >= len(raw) or raw[i] is None else str(raw[i]).strip()) for i in range(len(headers)) if headers[i]}
            result.append(row)
        return result
    raise ValueError(f"Spreadsheet parsing only supports .csv and .xlsx, got '{ext}'.")


def _split_list(value: str) -> List[str]:
    if not value:
        return []
    return [item.strip() for item in value.replace(";", ",").split(",") if item.strip()]


def _parse_bool(value: str) -> bool:
    return value.strip().lower() in {"true", "1", "yes", "y"}


def parse_bom_rows(filename: str, data: bytes) -> List[Dict]:
    rows = _read_rows(filename, data)
    if not rows:
        raise ValueError("BOM spreadsheet contains no data rows.")
    headers = set(rows[0].keys())
    missing = sorted(BOM_REQUIRED_COLS - headers)
    if missing:
        raise ValueError(f"BOM file missing required columns: {', '.join(missing)}")

    parsed = []
    for idx, row in enumerate(rows, start=2):
        part_number = row.get("part_number", "")
        part_name = row.get("part_name", "")
        if not part_number or not part_name:
            raise ValueError(f"BOM row {idx}: part_number and part_name are required.")
        try:
            level = int(float(row.get("level", "0")))
            quantity = float(row.get("quantity", "0"))
            unit_cost = float(row.get("unit_cost", "0"))
        except ValueError as exc:
            raise ValueError(f"BOM row {idx}: invalid numeric field ({exc}).") from exc
        if quantity <= 0:
            raise ValueError(f"BOM row {idx}: quantity must be > 0.")
        if unit_cost < 0:
            raise ValueError(f"BOM row {idx}: unit_cost must be >= 0.")

        part_id = (row.get("part_id") or "").strip().upper() or None
        if part_id and part_id not in VALID_PART_IDS:
            raise ValueError(f"BOM row {idx}: unsupported part_id '{part_id}'.")

        parsed.append(
            {
                "part_number": part_number,
                "part_name": part_name,
                "parent_part_number": row.get("parent_part_number") or None,
                "part_id": part_id,
                "level": level,
                "material": row.get("material", "Unknown"),
                "quantity": quantity,
                "vehicle_variants": _split_list(row.get("vehicle_variants", "")),
                "tier1_supplier": row.get("tier1_supplier") or None,
                "tier2_supplier": row.get("tier2_supplier") or None,
                "revision": row.get("revision", "Rev A"),
                "unit_cost": unit_cost,
            }
        )
    return parsed


def parse_supplier_rows(filename: str, data: bytes) -> List[Dict]:
    rows = _read_rows(filename, data)
    if not rows:
        raise ValueError("Supplier spreadsheet contains no data rows.")
    headers = set(rows[0].keys())
    missing = sorted(SUPPLIER_REQUIRED_COLS - headers)
    if missing:
        raise ValueError(f"Supplier file missing required columns: {', '.join(missing)}")

    parsed = []
    for idx, row in enumerate(rows, start=2):
        name = row.get("name", "")
        if not name:
            raise ValueError(f"Supplier row {idx}: name is required.")
        try:
            tier = int(float(row.get("tier", "0")))
            lead_time_days = int(float(row.get("lead_time_days", "0")))
        except ValueError as exc:
            raise ValueError(f"Supplier row {idx}: invalid numeric field ({exc}).") from exc
        if tier not in (1, 2):
            raise ValueError(f"Supplier row {idx}: tier must be 1 or 2.")
        if lead_time_days < 0:
            raise ValueError(f"Supplier row {idx}: lead_time_days must be >= 0.")

        parsed.append(
            {
                "name": name,
                "tier": tier,
                "is_single_source": _parse_bool(row.get("is_single_source", "false")),
                "lead_time_days": lead_time_days,
                "ppap_level": row.get("ppap_level") or None,
                "ppap_status": row.get("ppap_status") or "APPROVED",
                "parts_supplied": _split_list(row.get("parts_supplied", "")),
                "location": row.get("location") or None,
                "risk_notes": row.get("risk_notes") or None,
            }
        )
    return parsed


def detect_spreadsheet_kind(filename: str, data: bytes) -> Optional[str]:
    ext = Path(filename).suffix.lower()
    if ext not in {".csv", ".xlsx"}:
        return None
    rows = _read_rows(filename, data)
    if not rows:
        return "unknown"
    headers = set(rows[0].keys())
    if BOM_REQUIRED_COLS.issubset(headers):
        return "bom"
    if SUPPLIER_REQUIRED_COLS.issubset(headers):
        return "supplier"
    return "unknown"


def ingest_structured_spreadsheet(
    db: Session,
    document_id: str,
    folder_prefix: str,
    filename: str,
    data: bytes,
) -> Tuple[int, int]:
    """Atomically parse and persist BOM or supplier rows; returns (bom_count, supplier_count)."""
    ext = Path(filename).suffix.lower()
    if ext not in {".csv", ".xlsx"}:
        return 0, 0

    kind = detect_spreadsheet_kind(filename, data)
    if kind == "bom" or (folder_prefix == "bom" and kind != "supplier"):
        bom_dicts = parse_bom_rows(filename, data)
        for item in bom_dicts:
            db.add(BomItem(source_document_id=document_id, **item))
        return len(bom_dicts), 0

    if kind == "supplier":
        sup_dicts = parse_supplier_rows(filename, data)
        for item in sup_dicts:
            db.add(Supplier(source_document_id=document_id, **item))
        return 0, len(sup_dicts)

    return 0, 0
