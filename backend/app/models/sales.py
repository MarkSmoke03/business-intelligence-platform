"""The order-to-cash cycle: sales, their line items, invoices, payments and deliveries."""

import uuid
from datetime import date

from sqlalchemy import (
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, Money, TimestampMixin, UUIDPrimaryKeyMixin, str_enum
from app.models.enums import DeliveryStatus, InvoiceStatus, PaymentMethod, SaleStatus


class Sale(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A customer order. `total_amount` is the sum of its items' line totals (kept in sync by
    the code that writes sales; stored to avoid re-aggregating items for every revenue query)."""

    __tablename__ = "sales"
    __table_args__ = (
        UniqueConstraint("business_id", "sale_number"),
        CheckConstraint("total_amount >= 0", name="total_non_negative"),
        Index("ix_sales_business_date", "business_id", "sale_date"),
    )

    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("businesses.id", ondelete="CASCADE"))
    customer_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("customers.id", ondelete="RESTRICT"), index=True
    )
    sale_number: Mapped[str] = mapped_column(String(32))
    sale_date: Mapped[date] = mapped_column(Date)
    status: Mapped[SaleStatus] = mapped_column(str_enum(SaleStatus, "sale_status"))
    total_amount: Mapped[Money]

    items: Mapped[list["SaleItem"]] = relationship(
        back_populates="sale", cascade="all, delete-orphan"
    )


class SaleItem(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "sale_items"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="quantity_positive"),
        CheckConstraint("unit_price >= 0", name="unit_price_non_negative"),
        CheckConstraint("unit_cost >= 0", name="unit_cost_non_negative"),
    )

    sale_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("sales.id", ondelete="CASCADE"), index=True
    )
    product_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("products.id", ondelete="RESTRICT"), index=True
    )
    quantity: Mapped[int] = mapped_column(Integer)
    unit_price: Mapped[Money]  # price actually charged (after any discount)
    unit_cost: Mapped[Money]  # cost snapshot at time of sale -> exact cost of goods sold
    line_total: Mapped[Money]

    sale: Mapped[Sale] = relationship(back_populates="items")


class Invoice(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "invoices"
    __table_args__ = (
        UniqueConstraint("business_id", "invoice_number"),
        UniqueConstraint("sale_id"),  # one invoice per sale
        CheckConstraint("total_amount >= 0", name="total_non_negative"),
        CheckConstraint("due_date >= issue_date", name="due_after_issue"),
        Index("ix_invoices_business_issue_date", "business_id", "issue_date"),
    )

    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("businesses.id", ondelete="CASCADE"))
    sale_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("sales.id", ondelete="RESTRICT"))
    customer_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("customers.id", ondelete="RESTRICT"), index=True
    )
    invoice_number: Mapped[str] = mapped_column(String(32))
    issue_date: Mapped[date] = mapped_column(Date)
    due_date: Mapped[date] = mapped_column(Date)
    total_amount: Mapped[Money]
    status: Mapped[InvoiceStatus] = mapped_column(str_enum(InvoiceStatus, "invoice_status"))

    payments: Mapped[list["Payment"]] = relationship(back_populates="invoice")


class Payment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint("amount > 0", name="amount_positive"),
        Index("ix_payments_business_date", "business_id", "payment_date"),
    )

    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("businesses.id", ondelete="CASCADE"))
    invoice_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("invoices.id", ondelete="RESTRICT"), index=True
    )
    payment_date: Mapped[date] = mapped_column(Date)
    amount: Mapped[Money]
    method: Mapped[PaymentMethod] = mapped_column(str_enum(PaymentMethod, "payment_method"))
    reference: Mapped[str | None] = mapped_column(String(64))

    invoice: Mapped[Invoice] = relationship(back_populates="payments")


class Delivery(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "deliveries"
    __table_args__ = (
        UniqueConstraint("business_id", "delivery_number"),
        Index("ix_deliveries_business_scheduled", "business_id", "scheduled_date"),
    )

    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("businesses.id", ondelete="CASCADE"))
    sale_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("sales.id", ondelete="CASCADE"), index=True
    )
    delivery_number: Mapped[str] = mapped_column(String(32))
    destination_city: Mapped[str] = mapped_column(String(100))
    scheduled_date: Mapped[date] = mapped_column(Date)
    delivered_date: Mapped[date | None] = mapped_column(Date)
    status: Mapped[DeliveryStatus] = mapped_column(str_enum(DeliveryStatus, "delivery_status"))
    vehicle_registration: Mapped[str | None] = mapped_column(String(20))
    delay_reason: Mapped[str | None] = mapped_column(String(200))
