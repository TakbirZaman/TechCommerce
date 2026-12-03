"""
Operational Request Models

Employee-initiated operational workflows (e.g. restock requests) that
require admin review. Prefer soft status transitions (CANCELLED) over
physical deletion so history is preserved for audit purposes.
"""
import enum
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, Integer, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from core.database import Base


class OperationalRequestType(str, enum.Enum):
    RESTOCK = "restock"
    ADJUSTMENT = "adjustment"
    OTHER = "other"


class OperationalRequestStatus(str, enum.Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    CANCELLED = "cancelled"
    COMPLETED = "completed"


# Valid status transitions for operational requests.
ALLOWED_REQUEST_TRANSITIONS: dict[OperationalRequestStatus, set[OperationalRequestStatus]] = {
    OperationalRequestStatus.PENDING: {
        OperationalRequestStatus.APPROVED,
        OperationalRequestStatus.REJECTED,
        OperationalRequestStatus.CANCELLED,
    },
    OperationalRequestStatus.APPROVED: {
        OperationalRequestStatus.COMPLETED,
        OperationalRequestStatus.CANCELLED,
    },
    OperationalRequestStatus.REJECTED: set(),
    OperationalRequestStatus.CANCELLED: set(),
    OperationalRequestStatus.COMPLETED: set(),
}


class OperationalRequest(Base):
    """An employee-initiated request (e.g. restock) awaiting admin review."""
    __tablename__ = "operational_requests"

    id: Mapped[int] = mapped_column(primary_key=True)

    request_type: Mapped[OperationalRequestType] = mapped_column(
        Enum(OperationalRequestType, native_enum=False), nullable=False
    )
    status: Mapped[OperationalRequestStatus] = mapped_column(
        Enum(OperationalRequestStatus, native_enum=False),
        default=OperationalRequestStatus.PENDING,
        nullable=False,
    )

    product_id: Mapped[int | None] = mapped_column(ForeignKey("products.id"), nullable=True, index=True)
    quantity: Mapped[int | None] = mapped_column(Integer, nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    requested_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    reviewed_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    product: Mapped["Product"] = relationship("Product")
    requested_by: Mapped["User"] = relationship("User", foreign_keys=[requested_by_id])
    reviewed_by: Mapped["User | None"] = relationship("User", foreign_keys=[reviewed_by_id])
