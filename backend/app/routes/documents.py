import hashlib
import uuid
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, Response, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.roles import Role
from app.core.security import validate_request_origin
from app.db.session import get_db
from app.models.bom import BomItem
from app.models.document import Document
from app.models.part import Part
from app.models.supplier import Supplier
from app.routes.auth import get_current_user
from app.schemas.auth import UserProfile
from app.schemas.documents import (
    BomItemResponse,
    DocumentItem,
    DocumentListResponse,
    DocumentUploadResponse,
    PartResponse,
    SupplierResponse,
)
from app.services.bom_parser import VALID_PART_IDS, ingest_structured_spreadsheet
from app.services.doc_extractor import extract_text
from app.services.document_hooks import on_document_uploaded
from app.services.folder_rbac import (
    allowed_upload_folders_for_role,
    can_archive_in_folder,
    can_read_folder,
    can_upload_to_folder,
    is_valid_folder,
    normalize_folder_prefix,
)
from app.services.storage import (
    StorageProvider,
    build_object_key,
    validate_upload_constraints,
)

router = APIRouter(prefix="/api", tags=["documents"])


def _to_document_item(doc: Document) -> DocumentItem:
    return DocumentItem(
        id=doc.id,
        filename=doc.filename,
        sanitized_filename=doc.sanitized_filename,
        folder_prefix=doc.folder_prefix,
        part_tags=list(doc.part_tags or []),
        content_type=doc.content_type,
        size_bytes=doc.size_bytes,
        sha256=doc.sha256,
        storage_uri=doc.storage_uri,
        object_key=doc.object_key,
        uploaded_by=doc.uploaded_by,
        allowed_roles=list(doc.allowed_roles or []),
        ingestion_status=doc.ingestion_status,
        error_message=doc.error_message,
        version=doc.version,
        is_deleted=doc.is_deleted,
        created_at=doc.created_at,
        updated_at=doc.updated_at,
    )


def _parse_part_tags(raw_part_tags: Optional[str]) -> List[str]:
    if not raw_part_tags or not raw_part_tags.strip():
        return ["ALL"]
    tags = [t.strip().upper() for t in raw_part_tags.split(",") if t.strip()]
    if not tags:
        return ["ALL"]
    if "ALL" in tags:
        return ["ALL"]
    invalid = [t for t in tags if t not in VALID_PART_IDS]
    if invalid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported part tag(s): {', '.join(invalid)}. Allowed: {', '.join(sorted(VALID_PART_IDS))} or ALL.",
        )
    return sorted(set(tags))


@router.post(
    "/documents/upload",
    response_model=DocumentUploadResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_document(
    request: Request,
    response: Response,
    file: UploadFile = File(...),
    folder_prefix: str = Form(...),
    part_tags: Optional[str] = Form(default="ALL"),
    current_user: UserProfile = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DocumentUploadResponse:
    settings: Settings = request.app.state.settings
    validate_request_origin(request, settings)

    folder = normalize_folder_prefix(folder_prefix)
    if not is_valid_folder(folder):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid managed folder '{folder_prefix}'.",
        )
    if not can_upload_to_folder(current_user.role, folder):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Role '{current_user.role.value}' cannot upload to '{folder}/'.",
        )

    validated_tags = _parse_part_tags(part_tags)
    raw_bytes = await file.read()
    sanitized_name, _ext = validate_upload_constraints(
        filename=file.filename or "",
        size_bytes=len(raw_bytes),
        max_doc_mb=settings.MAX_UPLOAD_MB,
        max_cad_mb=settings.MAX_CAD_UPLOAD_MB,
    )

    sha256_hex = hashlib.sha256(raw_bytes).hexdigest()

    # Exact SHA-256 deduplication within same folder (active documents only)
    duplicate_doc = db.scalar(
        select(Document).where(
            Document.folder_prefix == folder,
            Document.sha256 == sha256_hex,
            Document.is_deleted.is_(False),
        )
    )
    if duplicate_doc:
        response.status_code = status.HTTP_200_OK
        return DocumentUploadResponse(
            document=_to_document_item(duplicate_doc),
            duplicate=True,
        )

    max_version = db.scalar(
        select(func.max(Document.version)).where(
            Document.folder_prefix == folder,
            Document.sanitized_filename == sanitized_name,
        )
    )
    next_version = int(max_version or 0) + 1

    doc_id = str(uuid.uuid4())
    object_key = build_object_key(folder, doc_id, sanitized_name)
    content_type = file.content_type or "application/octet-stream"

    storage: StorageProvider = request.app.state.storage_provider
    storage_uri = storage.put_bytes(object_key, raw_bytes, content_type)

    extracted_text, extract_err = extract_text(sanitized_name, raw_bytes)
    now = datetime.now(timezone.utc)

    doc = Document(
        id=doc_id,
        filename=file.filename or sanitized_name,
        sanitized_filename=sanitized_name,
        folder_prefix=folder,
        part_tags=validated_tags,
        content_type=content_type,
        size_bytes=len(raw_bytes),
        sha256=sha256_hex,
        storage_uri=storage_uri,
        object_key=object_key,
        uploaded_by=current_user.username,
        allowed_roles=[r.value for r in Role],
        ingestion_status="PROCESSING",
        error_message=None,
        version=next_version,
        is_deleted=False,
        extracted_text=extracted_text,
        created_at=now,
        updated_at=now,
    )
    db.add(doc)
    db.flush()

    bom_count = 0
    supplier_count = 0
    if extract_err:
        doc.ingestion_status = "FAILED"
        doc.error_message = extract_err
    else:
        try:
            with db.begin_nested():
                bom_count, supplier_count = ingest_structured_spreadsheet(
                    db=db,
                    document_id=doc_id,
                    folder_prefix=folder,
                    filename=sanitized_name,
                    data=raw_bytes,
                )
            doc.ingestion_status = "INDEXED"
        except Exception as exc:
            doc.ingestion_status = "FAILED"
            doc.error_message = str(exc)

    db.commit()
    db.refresh(doc)

    if doc.ingestion_status == "INDEXED":
        indexing = getattr(request.app.state, "indexing_service", None)
        if indexing is not None:
            indexing.index_document(db, doc.id)
        on_document_uploaded(doc.id)

    return DocumentUploadResponse(
        document=_to_document_item(doc),
        duplicate=False,
        parsed_bom_count=bom_count,
        parsed_supplier_count=supplier_count,
    )


@router.get("/documents", response_model=DocumentListResponse)
def list_documents(
    folder_prefix: Optional[str] = Query(default=None),
    part_id: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    search: Optional[str] = Query(default=None),
    current_user: UserProfile = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DocumentListResponse:
    stmt = (
        select(Document)
        .where(Document.is_deleted.is_(False))
        .order_by(Document.created_at.desc())
    )
    if folder_prefix:
        stmt = stmt.where(Document.folder_prefix == normalize_folder_prefix(folder_prefix))
    if status_filter:
        stmt = stmt.where(Document.ingestion_status == status_filter.strip().upper())

    rows = list(db.scalars(stmt).all())
    filtered: List[Document] = []
    search_q = (search or "").strip().lower()
    part_q = (part_id or "").strip().upper()

    for doc in rows:
        if not can_read_folder(current_user.role, doc.folder_prefix):
            continue
        if doc.allowed_roles and current_user.role.value not in doc.allowed_roles:
            continue
        if part_q and part_q != "ALL":
            tags = [str(t).upper() for t in (doc.part_tags or [])]
            if "ALL" not in tags and part_q not in tags:
                continue
        if search_q and search_q not in doc.filename.lower():
            continue
        filtered.append(doc)

    return DocumentListResponse(
        items=[_to_document_item(d) for d in filtered],
        total=len(filtered),
        allowed_upload_folders=allowed_upload_folders_for_role(current_user.role),
    )


@router.get("/documents/{document_id}/download")
def download_document(
    document_id: str,
    request: Request,
    current_user: UserProfile = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    doc = db.get(Document, document_id)
    if not doc or doc.is_deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found.",
        )
    if not can_read_folder(current_user.role, doc.folder_prefix) or (
        doc.allowed_roles and current_user.role.value not in doc.allowed_roles
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to download this document.",
        )

    storage: StorageProvider = request.app.state.storage_provider
    try:
        data = storage.get_bytes(doc.object_key)
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Stored file content is missing.",
        ) from exc

    return Response(
        content=data,
        media_type=doc.content_type or "application/octet-stream",
        headers={
            "Content-Disposition": f'attachment; filename="{doc.sanitized_filename}"',
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.delete("/documents/{document_id}")
def archive_document(
    document_id: str,
    request: Request,
    current_user: UserProfile = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    settings: Settings = request.app.state.settings
    validate_request_origin(request, settings)

    doc = db.get(Document, document_id)
    if not doc or doc.is_deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found.",
        )
    if not can_archive_in_folder(current_user.role, doc.folder_prefix):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Role '{current_user.role.value}' cannot archive documents in '{doc.folder_prefix}/'.",
        )

    doc.is_deleted = True
    doc.updated_at = datetime.now(timezone.utc)
    db.commit()
    return {"status": "archived", "id": doc.id}


@router.get("/data/parts", response_model=List[PartResponse])
def list_parts(
    current_user: UserProfile = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[PartResponse]:
    parts = db.scalars(select(Part).order_by(Part.part_id)).all()
    return [
        PartResponse(
            part_id=p.part_id,
            part_name=p.part_name,
            category=p.category,
            baseline_revision=p.baseline_revision,
            cad_metadata=p.cad_metadata or {},
        )
        for p in parts
    ]


@router.get("/data/bom", response_model=List[BomItemResponse])
def list_bom_items(
    part_id: Optional[str] = Query(default=None),
    current_user: UserProfile = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[BomItemResponse]:
    stmt = select(BomItem).order_by(BomItem.part_id, BomItem.level, BomItem.part_number)
    if part_id:
        stmt = stmt.where(BomItem.part_id == part_id.strip().upper())
    items = db.scalars(stmt).all()
    return [
        BomItemResponse(
            id=i.id,
            part_number=i.part_number,
            part_name=i.part_name,
            parent_part_number=i.parent_part_number,
            part_id=i.part_id,
            level=i.level,
            material=i.material,
            quantity=i.quantity,
            vehicle_variants=list(i.vehicle_variants or []),
            tier1_supplier=i.tier1_supplier,
            tier2_supplier=i.tier2_supplier,
            revision=i.revision,
            unit_cost=i.unit_cost,
            source_document_id=i.source_document_id,
        )
        for i in items
    ]


@router.get("/data/suppliers", response_model=List[SupplierResponse])
def list_suppliers(
    tier: Optional[int] = Query(default=None, ge=1, le=2),
    single_source: Optional[bool] = Query(default=None),
    current_user: UserProfile = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[SupplierResponse]:
    stmt = select(Supplier).order_by(Supplier.tier, Supplier.name)
    if tier is not None:
        stmt = stmt.where(Supplier.tier == tier)
    if single_source is not None:
        stmt = stmt.where(Supplier.is_single_source.is_(single_source))
    items = db.scalars(stmt).all()
    return [
        SupplierResponse(
            id=s.id,
            name=s.name,
            tier=s.tier,
            is_single_source=s.is_single_source,
            lead_time_days=s.lead_time_days,
            ppap_level=s.ppap_level,
            ppap_status=s.ppap_status,
            parts_supplied=list(s.parts_supplied or []),
            location=s.location,
            risk_notes=s.risk_notes,
            source_document_id=s.source_document_id,
        )
        for s in items
    ]
