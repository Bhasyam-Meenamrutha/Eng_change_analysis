import math
from typing import Dict, List

from app.models.bom import BomItem
from app.models.document import Document
from app.models.supplier import Supplier


def approx_tokens(text: str) -> int:
    return max(1, math.ceil(len(text) / 4))


def chunk_text_with_overlap(
    text: str,
    chunk_size: int = 750,
    overlap: int = 120,
) -> List[str]:
    cleaned = (text or "").strip()
    if not cleaned:
        return []
    if len(cleaned) <= chunk_size:
        return [cleaned]

    chunks: List[str] = []
    start = 0
    step = max(1, chunk_size - overlap)
    while start < len(cleaned):
        end = min(len(cleaned), start + chunk_size)
        slice_text = cleaned[start:end].strip()
        if slice_text:
            chunks.append(slice_text)
        if end >= len(cleaned):
            break
        start += step
    return chunks


def build_document_chunks(
    doc: Document,
    bom_rows: List[BomItem],
    supplier_rows: List[Supplier],
) -> List[Dict]:
    """Produce structured chunks for uploaded docs + linked BOM/supplier rows."""
    base_meta = {
        "document_id": doc.id,
        "filename": doc.filename,
        "folder_prefix": doc.folder_prefix,
        "part_tags": list(doc.part_tags or ["ALL"]),
        "allowed_roles": list(doc.allowed_roles or []),
    }
    results: List[Dict] = []

    if bom_rows:
        for idx, row in enumerate(bom_rows, start=1):
            variants = ", ".join(row.vehicle_variants or [])
            content = (
                f"BOM Row: {row.part_number} | {row.part_name} | "
                f"part_id={row.part_id or 'N/A'} | parent={row.parent_part_number or 'ROOT'} | "
                f"level={row.level} | material={row.material} | qty={row.quantity} | "
                f"variants={variants} | Tier1={row.tier1_supplier or 'N/A'} | "
                f"Tier2={row.tier2_supplier or 'N/A'} | rev={row.revision} | unit_cost=${row.unit_cost:.2f}"
            )
            meta = {
                **base_meta,
                "location_label": f"row {idx}",
                "part_number": row.part_number,
                "part_id": row.part_id,
            }
            results.append(
                {
                    "chunk_index": len(results),
                    "content": content,
                    "metadata_json": meta,
                    "token_count": approx_tokens(content),
                }
            )

    if supplier_rows:
        for idx, s in enumerate(supplier_rows, start=1):
            parts = ", ".join(s.parts_supplied or [])
            content = (
                f"Supplier: {s.name} | Tier {s.tier} | "
                f"single_source={s.is_single_source} | lead_time_days={s.lead_time_days} | "
                f"ppap={s.ppap_level or 'N/A'} ({s.ppap_status}) | "
                f"parts_supplied={parts} | location={s.location or 'N/A'} | "
                f"notes={s.risk_notes or ''}"
            )
            meta = {
                **base_meta,
                "location_label": f"row {idx}",
                "supplier_name": s.name,
                "tier": s.tier,
            }
            results.append(
                {
                    "chunk_index": len(results),
                    "content": content,
                    "metadata_json": meta,
                    "token_count": approx_tokens(content),
                }
            )

    if not bom_rows and not supplier_rows:
        slices = chunk_text_with_overlap(doc.extracted_text or "")
        for idx, slice_text in enumerate(slices, start=1):
            meta = {**base_meta, "location_label": f"section {idx}"}
            results.append(
                {
                    "chunk_index": len(results),
                    "content": slice_text,
                    "metadata_json": meta,
                    "token_count": approx_tokens(slice_text),
                }
            )

    return results
