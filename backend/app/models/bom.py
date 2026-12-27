from sqlalchemy import JSON, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class BomItem(Base):
    __tablename__ = "bom_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    part_number: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    part_name: Mapped[str] = mapped_column(String(160), nullable=False)
    parent_part_number: Mapped[str | None] = mapped_column(String(64), nullable=True)
    part_id: Mapped[str | None] = mapped_column(
        String(32), ForeignKey("parts.part_id"), nullable=True, index=True
    )
    level: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    material: Mapped[str] = mapped_column(String(120), nullable=False)
    quantity: Mapped[float] = mapped_column(Float, nullable=False)
    vehicle_variants: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    tier1_supplier: Mapped[str | None] = mapped_column(String(160), nullable=True)
    tier2_supplier: Mapped[str | None] = mapped_column(String(160), nullable=True)
    revision: Mapped[str] = mapped_column(String(32), nullable=False)
    unit_cost: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    source_document_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("documents.id"), nullable=True, index=True
    )
