"""Write a SimulationResult into the database."""

import logging
import shutil
from collections.abc import Sequence
from typing import Any

from sqlalchemy import insert, text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.base import Base
from app.models import (
    Business,
    Customer,
    Delivery,
    Expense,
    InventoryItem,
    Invoice,
    Payment,
    Product,
    PurchaseOrder,
    PurchaseOrderItem,
    Sale,
    SaleItem,
    Supplier,
    User,
)
from app.seed.reference_data import DEMO_PASSWORD
from app.seed.simulation import SimulationResult

logger = logging.getLogger(__name__)
CHUNK_SIZE = 2_000


def reset_database(session: Session) -> None:
    """Delete ALL application data (keeps the schema and migration history)."""
    settings = get_settings()
    if settings.app_env == "production":
        raise RuntimeError("Refusing to reset the database when APP_ENV=production")
    table_names = ", ".join(f'"{t.name}"' for t in reversed(Base.metadata.sorted_tables))
    session.execute(text(f"TRUNCATE {table_names} RESTART IDENTITY CASCADE"))
    # Uploaded import files belong to the import records we just deleted.
    if settings.import_storage_dir.exists():
        shutil.rmtree(settings.import_storage_dir)
    logger.info("Database reset: all application tables truncated")


def _bulk_insert(session: Session, model: type[Any], rows: Sequence[dict[str, Any]]) -> None:
    for offset in range(0, len(rows), CHUNK_SIZE):
        session.execute(insert(model), list(rows[offset : offset + CHUNK_SIZE]))
    logger.info("Inserted %6d rows into %s", len(rows), model.__tablename__)


def load_simulation(session: Session, result: SimulationResult) -> None:
    """Insert in foreign-key dependency order."""
    _bulk_insert(session, Business, [result.business])
    password_hash = hash_password(DEMO_PASSWORD)
    _bulk_insert(session, User, [{**u, "password_hash": password_hash} for u in result.users])
    _bulk_insert(session, Supplier, result.suppliers)
    _bulk_insert(session, Product, result.products)
    _bulk_insert(session, InventoryItem, result.inventory_items)
    _bulk_insert(session, Customer, result.customers)
    _bulk_insert(session, Sale, result.sales)
    _bulk_insert(session, SaleItem, result.sale_items)
    _bulk_insert(session, Invoice, result.invoices)
    _bulk_insert(session, Payment, result.payments)
    _bulk_insert(session, Delivery, result.deliveries)
    _bulk_insert(session, PurchaseOrder, result.purchase_orders)
    _bulk_insert(session, PurchaseOrderItem, result.purchase_order_items)
    _bulk_insert(session, Expense, result.expenses)
