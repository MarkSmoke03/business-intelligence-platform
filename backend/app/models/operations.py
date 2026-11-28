"""Purchasing (stock coming in) and operating expenses (money going out)."""

import uuid
from datetime import date

from sqlalchemy import CheckConstraint, Date, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, Money, TimestampMixin, UUIDPrimaryKeyMixin, str_enum
from app.models.enums import ExpenseCategory, PaymentMethod, PurchaseOrderStatus


class PurchaseOrder(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Stock bought from a supplier. Receiving a PO increases inventory.

    Inventory purchases are deliberately NOT expenses: they become cost of goods sold
    only when the stock is sold (via SaleItem.unit_cost)."""

    __tablename__ = "purchase_orders"
    __table_args__ = (
        UniqueConstraint("business_id", "po_number"),
        CheckConstraint("total_amount >= 0", name="total_non_negative"),
        Index("ix_purchase_orders_business_received", "business_id", "received_date"),
    )

    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("businesses.id", ondelete="CASCADE"))
    supplier_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("suppliers.id", ondelete="RESTRICT"), index=True
    )
    po_number: Mapped[str] = mapped_column(String(32))
    order_date: Mapped[date] = mapped_column(Date)
    expected_date: Mapped[date] = mapped_column(Date)
    received_date: Mapped[date | None] = mapped_column(Date)
    # Date the supplier was paid in full (None = not yet paid). Unpaid received orders are
    # accounts payable; payments are cash out.
    paid_date: Mapped[date | None] = mapped_column(Date)
    status: Mapped[PurchaseOrderStatus] = mapped_column(
        str_enum(PurchaseOrderStatus, "purchase_order_status")
    )
    total_amount: Mapped[Money]

    items: Mapped[list["PurchaseOrderItem"]] = relationship(
        back_populates="purchase_order", cascade="all, delete-orphan"
    )


class PurchaseOrderItem(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "purchase_order_items"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="quantity_positive"),
        CheckConstraint("unit_cost >= 0", name="unit_cost_non_negative"),
    )

    purchase_order_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("purchase_orders.id", ondelete="CASCADE"), index=True
    )
    product_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("products.id", ondelete="RESTRICT"), index=True
    )
    quantity: Mapped[int] = mapped_column(Integer)
    unit_cost: Mapped[Money]
    line_total: Mapped[Money]

    purchase_order: Mapped[PurchaseOrder] = relationship(back_populates="items")


class Expense(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """An operating expense (rent, salaries, fuel, ...)."""

    __tablename__ = "expenses"
    __table_args__ = (
        CheckConstraint("amount > 0", name="amount_positive"),
        Index("ix_expenses_business_date", "business_id", "expense_date"),
        Index("ix_expenses_business_category", "business_id", "category"),
    )

    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("businesses.id", ondelete="CASCADE"))
    supplier_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("suppliers.id", ondelete="SET NULL"), index=True
    )
    data_import_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("data_imports.id", ondelete="SET NULL"), index=True
    )
    category: Mapped[ExpenseCategory] = mapped_column(str_enum(ExpenseCategory, "expense_category"))
    description: Mapped[str] = mapped_column(String(300))
    amount: Mapped[Money]
    expense_date: Mapped[date] = mapped_column(Date)
    # Nullable: imported expenses may not record how they were paid.
    payment_method: Mapped[PaymentMethod | None] = mapped_column(
        str_enum(PaymentMethod, "payment_method")
    )
    reference: Mapped[str | None] = mapped_column(String(64))
