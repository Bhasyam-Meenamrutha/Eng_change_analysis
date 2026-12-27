from sqlalchemy import JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Part(Base):
    __tablename__ = "parts"

    part_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    part_name: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    baseline_revision: Mapped[str] = mapped_column(String(32), nullable=False)
    cad_metadata: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
