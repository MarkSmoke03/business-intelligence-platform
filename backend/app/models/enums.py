"""Enumerations shared by models, schemas and services."""

from enum import StrEnum


class UserRole(StrEnum):
    OWNER = "owner"
    MANAGER = "manager"
    ANALYST = "analyst"
    VIEWER = "viewer"


class CustomerType(StrEnum):
    RETAIL = "retail"
    WHOLESALE = "wholesale"
    INSTITUTIONAL = "institutional"
    HOSPITALITY = "hospitality"
    AGRI_DEALER = "agri_dealer"


class SaleStatus(StrEnum):
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class InvoiceStatus(StrEnum):
    """Lifecycle status only. Payment status (paid/partial/overdue) is *derived* from payments."""

    ISSUED = "issued"
    VOID = "void"


class PaymentMethod(StrEnum):
    CASH = "cash"
    BANK_TRANSFER = "bank_transfer"
    MOBILE_MONEY = "mobile_money"
    CHEQUE = "cheque"


class DeliveryStatus(StrEnum):
    SCHEDULED = "scheduled"
    IN_TRANSIT = "in_transit"
    DELIVERED = "delivered"
    DELAYED = "delayed"
    FAILED = "failed"


class ExpenseCategory(StrEnum):
    TRANSPORT = "transport"
    SALARIES = "salaries"
    UTILITIES = "utilities"
    PROCUREMENT = "procurement"
    RENT = "rent"
    MARKETING = "marketing"
    OTHER = "other"


class PurchaseOrderStatus(StrEnum):
    ORDERED = "ordered"
    RECEIVED = "received"
    CANCELLED = "cancelled"


class ImportTarget(StrEnum):
    EXPENSES = "expenses"
    CUSTOMERS = "customers"
    PRODUCTS = "products"


class ImportStatus(StrEnum):
    UPLOADED = "uploaded"  # parsed successfully, awaiting mapping/validation
    VALIDATED = "validated"  # validation passed, ready to process
    VALIDATION_FAILED = "validation_failed"  # validation found errors
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"  # the file itself could not be parsed
