import uuid

from sqlalchemy import Boolean, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, str_enum
from app.models.enums import UserRole


class Business(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A tenant. Every operational record belongs to exactly one business."""

    __tablename__ = "businesses"

    name: Mapped[str] = mapped_column(String(200))
    slug: Mapped[str] = mapped_column(String(100), unique=True)
    industry: Mapped[str] = mapped_column(String(100))
    city: Mapped[str] = mapped_column(String(100))
    country_code: Mapped[str] = mapped_column(String(2), default="ZM")
    currency_code: Mapped[str] = mapped_column(String(3), default="ZMW")
    timezone: Mapped[str] = mapped_column(String(64), default="Africa/Lusaka")
    date_format: Mapped[str] = mapped_column(String(20), default="DD/MM/YYYY")
    fiscal_year_start_month: Mapped[int] = mapped_column(Integer, default=1)

    users: Mapped[list["User"]] = relationship(back_populates="business")


class User(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A person who uses LedgerLens. Authentication is not implemented yet (see PROJECT_STATUS)."""

    __tablename__ = "users"

    business_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("businesses.id", ondelete="CASCADE"), index=True
    )
    email: Mapped[str] = mapped_column(String(254), unique=True)
    full_name: Mapped[str] = mapped_column(String(200))
    job_title: Mapped[str | None] = mapped_column(String(100))
    role: Mapped[UserRole] = mapped_column(str_enum(UserRole, "user_role"))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    business: Mapped[Business] = relationship(back_populates="users")
