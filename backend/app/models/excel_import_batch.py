import uuid

from sqlalchemy import ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.types import MYSQL_TABLE_ARGS, UTCDateTime, utcnow


class ExcelImportBatch(Base):
    __tablename__ = "excel_import_batches"
    __table_args__ = (
        Index("ix_excel_import_batches_created_at", "created_at"),
        MYSQL_TABLE_ARGS,
    )

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    admin_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("admins.id", ondelete="SET NULL"),
        nullable=True,
    )
    admin_name: Mapped[str] = mapped_column(String(120), nullable=False)
    total_non_empty_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    valid_rows_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    assigned_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    pooled_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    replaced_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    skipped_conflicts_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    skipped_invalid_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    missing_slots_remaining: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    summary_message: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[UTCDateTime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
