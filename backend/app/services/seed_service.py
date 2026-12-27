import hashlib
import json
from pathlib import Path
from typing import Dict

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.roles import Role
from app.models.bom import BomItem
from app.models.document import Document
from app.models.part import Part
from app.models.supplier import Supplier
from app.services.bom_parser import parse_bom_rows, parse_supplier_rows
from app.services.doc_extractor import extract_text
from app.services.storage import StorageProvider, build_object_key

SEED_DIR = Path(__file__).resolve().parents[2] / "seed"
ALL_ROLE_VALUES = [r.value for r in Role]


def seed_parts_and_mock_data(db: Session, storage: StorageProvider) -> Dict[str, int]:
    """Idempotently seed the 6 parts, sample ECR, BOM hierarchy, and Tier 1/2 suppliers."""
    counts = {"parts": 0, "documents": 0, "bom_items": 0, "suppliers": 0}

    catalog_path = SEED_DIR / "parts_catalog.json"
    if catalog_path.exists():
        catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
        for entry in catalog:
            existing = db.get(Part, entry["part_id"])
            if not existing:
                db.add(Part(**entry))
                counts["parts"] += 1
        db.commit()

    seed_docs = [
        ("seed-bom-001", "bom", "sample_bom.csv", "text/csv", ["ALL"]),
        ("seed-sup-001", "reference", "sample_suppliers.csv", "text/csv", ["ALL"]),
        (
            "seed-ecr-001",
            "ecr",
            "sample_ecr_front_splitter.md",
            "text/markdown",
            ["PART-FSP-003"],
        ),
    ]

    for doc_id, folder, filename, content_type, part_tags in seed_docs:
        path = SEED_DIR / filename
        if not path.exists():
            continue
        existing_doc = db.get(Document, doc_id)
        if existing_doc:
            continue

        data = path.read_bytes()
        sha = hashlib.sha256(data).hexdigest()
        object_key = build_object_key(folder, doc_id, filename)
        storage_uri = storage.put_bytes(object_key, data, content_type)
        extracted, err = extract_text(filename, data)

        doc = Document(
            id=doc_id,
            filename=filename,
            sanitized_filename=filename,
            folder_prefix=folder,
            part_tags=part_tags,
            content_type=content_type,
            size_bytes=len(data),
            sha256=sha,
            storage_uri=storage_uri,
            object_key=object_key,
            uploaded_by="system_seed",
            allowed_roles=ALL_ROLE_VALUES,
            ingestion_status="FAILED" if err else "INDEXED",
            error_message=err,
            version=1,
            is_deleted=False,
            extracted_text=extracted,
        )
        db.add(doc)
        db.flush()
        counts["documents"] += 1

        if filename == "sample_bom.csv":
            if db.scalar(select(BomItem.id).limit(1)) is None:
                for row in parse_bom_rows(filename, data):
                    db.add(BomItem(source_document_id=doc_id, **row))
                    counts["bom_items"] += 1
        elif filename == "sample_suppliers.csv":
            if db.scalar(select(Supplier.id).limit(1)) is None:
                for row in parse_supplier_rows(filename, data):
                    db.add(Supplier(source_document_id=doc_id, **row))
                    counts["suppliers"] += 1

    db.commit()
    return counts
