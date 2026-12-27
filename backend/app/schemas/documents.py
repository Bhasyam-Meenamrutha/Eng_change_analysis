from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel


class DocumentItem(BaseModel):
    id: str
    filename: str
    sanitized_filename: str
    folder_prefix: str
    part_tags: List[str]
    content_type: str
    size_bytes: int
    sha256: str
    storage_uri: str
    object_key: str
    uploaded_by: str
    allowed_roles: List[str]
    ingestion_status: str
    error_message: Optional[str] = None
    version: int
    is_deleted: bool
    created_at: datetime
    updated_at: datetime


class DocumentUploadResponse(BaseModel):
    document: DocumentItem
    duplicate: bool = False
    parsed_bom_count: int = 0
    parsed_supplier_count: int = 0


class DocumentListResponse(BaseModel):
    items: List[DocumentItem]
    total: int
    allowed_upload_folders: List[str]


class PartResponse(BaseModel):
    part_id: str
    part_name: str
    category: str
    baseline_revision: str
    cad_metadata: Dict[str, Any]


class BomItemResponse(BaseModel):
    id: int
    part_number: str
    part_name: str
    parent_part_number: Optional[str]
    part_id: Optional[str]
    level: int
    material: str
    quantity: float
    vehicle_variants: List[str]
    tier1_supplier: Optional[str]
    tier2_supplier: Optional[str]
    revision: str
    unit_cost: float
    source_document_id: Optional[str]


class SupplierResponse(BaseModel):
    id: int
    name: str
    tier: int
    is_single_source: bool
    lead_time_days: int
    ppap_level: Optional[str]
    ppap_status: str
    parts_supplied: List[str]
    location: Optional[str]
    risk_notes: Optional[str]
    source_document_id: Optional[str]
