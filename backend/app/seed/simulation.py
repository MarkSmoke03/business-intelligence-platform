"""Deterministic simulation of ~2 years of operations for the demo business.

Rather than writing scenario numbers by hand, we simulate the mechanisms that produce them:

* Orders arrive daily (Poisson), with weekday, seasonal and customer-specific patterns.
* Orders consume real stock. If stock runs out, the sale is reduced or lost.
* Low stock triggers purchase orders; suppliers deliver after a lead time (sometimes late).
* Every completed sale is invoiced; customers pay according to their payment behaviour.
* Deliveries are scheduled by distance; rainy-season routes are delayed more often.
* Operating expenses follow business rhythms (payroll, rent, fuel linked to deliveries...).

The dashboard therefore reports what the data *implies*, including uncomfortable results.
The same `seed` and `anchor` always produce identical data (including UUIDs).
"""

import math
import random
import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from app.models.enums import (
    CustomerType,
    DeliveryStatus,
    ExpenseCategory,
    InvoiceStatus,
    PaymentMethod,
    PurchaseOrderStatus,
    SaleStatus,
)
from app.seed import reference_data as ref

Row = dict[str, Any]
CENT = Decimal("0.01")

WEEKDAY_FACTOR = (1.1, 1.0, 1.0, 1.0, 1.15, 0.75, 0.12)  # Mon..Sun
ORDERS_PER_WEIGHT_UNIT = 0.42
CANCELLATION_RATE = 0.015
ANNUAL_PRICE_INFLATION = Decimal("1.125")

LINES_PER_ORDER = {
    CustomerType.RETAIL: (2, 4),
    CustomerType.WHOLESALE: (3, 7),
    CustomerType.INSTITUTIONAL: (3, 6),
    CustomerType.HOSPITALITY: (2, 5),
    CustomerType.AGRI_DEALER: (1, 3),
}
QUANTITY_MULTIPLIER = {
    CustomerType.RETAIL: 0.35,
    CustomerType.WHOLESALE: 1.6,
    CustomerType.INSTITUTIONAL: 1.1,
    CustomerType.HOSPITALITY: 0.45,
    CustomerType.AGRI_DEALER: 1.0,
}
DISCOUNT = {
    CustomerType.RETAIL: Decimal("0"),
    CustomerType.WHOLESALE: Decimal("0.03"),
    CustomerType.INSTITUTIONAL: Decimal("0.015"),
    CustomerType.HOSPITALITY: Decimal("0"),
    CustomerType.AGRI_DEALER: Decimal("0.02"),
}
CATEGORY_AFFINITY: dict[CustomerType, dict[str, float]] = {
    CustomerType.RETAIL: {
        "Staples": 1,
        "Groceries": 1,
        "Beverages": 1,
        "Household": 1,
        "Farm Inputs": 0.03,
    },
    CustomerType.WHOLESALE: {
        "Staples": 1,
        "Groceries": 1,
        "Beverages": 0.8,
        "Household": 1,
        "Farm Inputs": 0.15,
    },
    CustomerType.INSTITUTIONAL: {
        "Staples": 1.5,
        "Groceries": 1.2,
        "Beverages": 0.4,
        "Household": 0.7,
        "Farm Inputs": 0,
    },
    CustomerType.HOSPITALITY: {
        "Staples": 0.6,
        "Groceries": 1.2,
        "Beverages": 2.2,
        "Household": 0.8,
        "Farm Inputs": 0,
    },
    CustomerType.AGRI_DEALER: {
        "Staples": 0.35,
        "Groceries": 0.2,
        "Beverages": 0.1,
        "Household": 0.2,
        "Farm Inputs": 6.0,
    },
}

EMA_ALPHA = 2 / 31  # ~30-day exponential moving average of daily demand
SAFETY_DAYS = 4
REORDER_COVER_DAYS = 21
DISRUPTED_SUPPLIER = "SUP-005"  # farm-input supplier failing to deliver in the final weeks
DISRUPTION_WINDOW_DAYS = 20


def money(value: Decimal | float | int) -> Decimal:
    return Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)


@dataclass
class SimulationResult:
    business: Row
    users: list[Row] = field(default_factory=list)
    suppliers: list[Row] = field(default_factory=list)
    products: list[Row] = field(default_factory=list)
    inventory_items: list[Row] = field(default_factory=list)
    customers: list[Row] = field(default_factory=list)
    sales: list[Row] = field(default_factory=list)
    sale_items: list[Row] = field(default_factory=list)
    invoices: list[Row] = field(default_factory=list)
    payments: list[Row] = field(default_factory=list)
    deliveries: list[Row] = field(default_factory=list)
    purchase_orders: list[Row] = field(default_factory=list)
    purchase_order_items: list[Row] = field(default_factory=list)
    expenses: list[Row] = field(default_factory=list)


@dataclass
class _OpenPurchaseOrder:
    row: Row
    supplier: ref.SupplierSpec
    lines: list[tuple[ref.ProductSpec, int]]
    receipt_date: date  # when it will actually arrive (may be after the anchor)


class DemoSimulation:
    def __init__(self, anchor: date, seed: int = 42, history_days: int = 730) -> None:
        self.anchor = anchor
        self.start = anchor - timedelta(days=history_days - 1)
        self.rng = random.Random(seed)
        # Separate stream for supplier payments, so adding them did not change any other data.
        self.payment_rng = random.Random(seed + 1)
        self._counters: dict[str, int] = defaultdict(int)

        self.business_id = self._uuid()
        self.result = SimulationResult(business={"id": self.business_id, **ref.BUSINESS})

        self.supplier_ids: dict[str, uuid.UUID] = {}
        self.suppliers_by_code = {s.code: s for s in ref.SUPPLIERS}
        self.product_ids: dict[str, uuid.UUID] = {}
        self.customer_ids: dict[str, uuid.UUID] = {}
        self.customer_since: dict[str, date] = {}

        # Inventory state
        self.on_hand: dict[str, int] = {}
        self.on_order: dict[str, int] = defaultdict(int)
        self.demand_ema: dict[str, float] = defaultdict(float)
        self.reorder_level: dict[str, int] = {}
        self.reorder_qty: dict[str, int] = {}
        self.open_pos: list[_OpenPurchaseOrder] = []
        self.deliveries_by_day: dict[date, list[int]] = defaultdict(list)  # transit days

    # ------------------------------------------------------------------ helpers
    def _uuid(self) -> uuid.UUID:
        return uuid.UUID(int=self.rng.getrandbits(128), version=4)

    def _next_number(self, prefix: str, width: int = 6) -> str:
        self._counters[prefix] += 1
        return f"{prefix}-{self._counters[prefix]:0{width}d}"

    def _poisson(self, lam: float) -> int:
        threshold, k, p = math.exp(-lam), 0, 1.0
        while True:
            p *= self.rng.random()
            if p <= threshold:
                return k
            k += 1

    def _price_factor(self, day: date) -> Decimal:
        """Prices are revised quarterly; deflate today's prices for earlier quarters."""
        quarters_before = (self.anchor - day).days // 91
        return Decimal(1) / (ANNUAL_PRICE_INFLATION**quarters_before) ** Decimal("0.25")

    def _annual_factor(self, day: date, rate: str) -> Decimal:
        """Deflator for costs revised every January (rent, salaries)."""
        return Decimal(1) / Decimal(rate) ** (self.anchor.year - day.year)

    @staticmethod
    def _season(product: ref.ProductSpec, day: date) -> float:
        return ref.SEASON_PROFILES[product.season][day.month - 1]

    # ------------------------------------------------------------------ setup
    def _build_reference_rows(self) -> None:
        r = self.result
        for email, name, title, role in ref.USERS:
            r.users.append(
                {
                    "id": self._uuid(),
                    "business_id": self.business_id,
                    "email": email,
                    "full_name": name,
                    "job_title": title,
                    "role": role,
                    "is_active": True,
                    "password_hash": None,  # set by the loader (hashing is not simulation)
                }
            )
        for s in ref.SUPPLIERS:
            self.supplier_ids[s.code] = self._uuid()
            r.suppliers.append(
                {
                    "id": self.supplier_ids[s.code],
                    "business_id": self.business_id,
                    "code": s.code,
                    "name": s.name,
                    "city": s.city,
                    "country_code": "ZM",
                    "phone": f"+260 97{self.rng.randint(1000000, 9999999)}",
                    "email": None,
                    "payment_terms_days": s.payment_terms_days,
                    "lead_time_days": s.lead_time_days,
                    "is_active": True,
                }
            )
        for p in ref.PRODUCTS:
            self.product_ids[p.sku] = self._uuid()
            r.products.append(
                {
                    "id": self.product_ids[p.sku],
                    "business_id": self.business_id,
                    "preferred_supplier_id": self.supplier_ids[p.supplier_code],
                    "sku": p.sku,
                    "name": p.name,
                    "category": p.category,
                    "unit_of_measure": p.unit,
                    "unit_cost": p.unit_cost,
                    "unit_price": p.unit_price,
                    "is_active": True,
                }
            )
        for c in ref.CUSTOMERS:
            self.customer_ids[c.code] = self._uuid()
            if c.onboarded_days_ago is not None:
                since = self.anchor - timedelta(days=c.onboarded_days_ago)
            else:
                since = self.start - timedelta(days=self.rng.randint(120, 1500))
            self.customer_since[c.code] = since
            slug = "".join(ch for ch in c.name.lower() if ch.isalnum())[:18]
            r.customers.append(
                {
                    "id": self.customer_ids[c.code],
                    "business_id": self.business_id,
                    "code": c.code,
                    "name": c.name,
                    "customer_type": c.customer_type,
                    "city": c.city,
                    "province": c.province,
                    "phone": f"+260 96{self.rng.randint(1000000, 9999999)}",
                    "email": f"accounts@{slug}.example"
                    if c.customer_type != CustomerType.RETAIL
                    else None,
                    "credit_limit": ref.CREDIT_LIMITS[c.customer_type],
                    "payment_terms_days": c.payment_terms_days,
                    "customer_since": since,
                    "is_active": True,
                }
            )

    # ------------------------------------------------------------------ demand
    def _customer_weight(self, customer: ref.CustomerSpec, day: date) -> float:
        if day < self.customer_since[customer.code]:
            return 0.0
        weight = customer.order_weight
        if customer.customer_type is CustomerType.AGRI_DEALER:
            # Agro-dealers order far more often in the planting season.
            weight *= 0.35 + 0.65 * ref.SEASON_PROFILES["agri"][day.month - 1]
        return weight

    def _generate_orders(
        self, day: date
    ) -> list[tuple[ref.CustomerSpec, list[tuple[ref.ProductSpec, int]]]]:
        weights = [self._customer_weight(c, day) for c in ref.CUSTOMERS]
        total_weight = sum(weights)
        years_elapsed = (day - self.start).days / 365
        organic_growth = 1 + 0.05 * years_elapsed
        lam = total_weight * ORDERS_PER_WEIGHT_UNIT * WEEKDAY_FACTOR[day.weekday()] * organic_growth
        orders = []
        for _ in range(self._poisson(lam)):
            customer = self.rng.choices(ref.CUSTOMERS, weights=weights)[0]
            orders.append((customer, self._order_lines(customer, day)))
        return orders

    def _order_lines(
        self, customer: ref.CustomerSpec, day: date
    ) -> list[tuple[ref.ProductSpec, int]]:
        ctype = customer.customer_type
        affinity = CATEGORY_AFFINITY[ctype]
        candidates = list(ref.PRODUCTS)
        weights = [p.popularity * self._season(p, day) * affinity[p.category] for p in candidates]
        low, high = LINES_PER_ORDER[ctype]
        lines: list[tuple[ref.ProductSpec, int]] = []
        for _ in range(self.rng.randint(low, high)):
            if sum(weights) <= 0:
                break
            idx = self.rng.choices(range(len(candidates)), weights=weights)[0]
            product = candidates.pop(idx)
            weights.pop(idx)
            qty = (
                product.typical_qty * QUANTITY_MULTIPLIER[ctype] * self.rng.lognormvariate(0, 0.35)
            )
            lines.append((product, max(1, round(qty))))
        return lines

    def _record_demand(self, requested: dict[str, int]) -> None:
        for p in ref.PRODUCTS:
            units = requested.get(p.sku, 0)
            self.demand_ema[p.sku] += EMA_ALPHA * (units - self.demand_ema[p.sku])

    # ------------------------------------------------------------------ inventory
    def _recompute_reorder_points(self, day: date) -> None:
        for p in ref.PRODUCTS:
            supplier = self.suppliers_by_code[p.supplier_code]
            next_month = (day.month % 12) + 1
            this_season = ref.SEASON_PROFILES[p.season][day.month - 1]
            outlook = ref.SEASON_PROFILES[p.season][next_month - 1] / this_season
            forecast = self.demand_ema[p.sku] * min(max(outlook, 0.5), 2.5)
            level = math.ceil(forecast * (supplier.lead_time_days + SAFETY_DAYS))
            qty = max(math.ceil(forecast * REORDER_COVER_DAYS), int(p.typical_qty * 2))
            self.reorder_level[p.sku] = int(math.ceil(level / 10) * 10)
            self.reorder_qty[p.sku] = int(math.ceil(qty / 10) * 10)

    def _receive_purchase_orders(self, day: date) -> None:
        still_open = []
        for po in self.open_pos:
            if po.receipt_date != day:
                still_open.append(po)
                continue
            po.row["status"] = PurchaseOrderStatus.RECEIVED
            po.row["received_date"] = day
            # Suppliers are paid on their terms, give or take; later than the anchor = unpaid.
            delay = self.payment_rng.choices([-3, 0, 4, 12], weights=[20, 55, 17, 8])[0]
            pay_day = day + timedelta(days=po.supplier.payment_terms_days + delay)
            po.row["paid_date"] = pay_day if pay_day <= self.anchor else None
            for product, qty in po.lines:
                self.on_hand[product.sku] += qty
                self.on_order[product.sku] -= qty
            if po.supplier.city != "Lusaka":
                self._add_expense(
                    day,
                    ExpenseCategory.PROCUREMENT,
                    f"Inbound freight & handling — {po.row['po_number']} ({po.supplier.name})",
                    po.row["total_amount"] * Decimal("0.025"),
                    PaymentMethod.BANK_TRANSFER,
                    "SUP-011",
                )
        self.open_pos = still_open

    def _place_purchase_orders(self, day: date) -> None:
        needs: dict[str, list[tuple[ref.ProductSpec, int]]] = defaultdict(list)
        for p in ref.PRODUCTS:
            if self.on_hand[p.sku] + self.on_order[p.sku] <= self.reorder_level[p.sku]:
                needs[p.supplier_code].append((p, self.reorder_qty[p.sku]))
        for supplier_code, lines in needs.items():
            supplier = self.suppliers_by_code[supplier_code]
            expected = day + timedelta(days=supplier.lead_time_days)
            delay = self.rng.choices([0, 1, 2, 4], weights=[75, 12, 8, 5])[0]
            if (
                supplier_code == DISRUPTED_SUPPLIER
                and (self.anchor - day).days <= DISRUPTION_WINDOW_DAYS
            ):
                delay += 30  # supplier stock-out: these orders have not arrived by the anchor date
            po_id = self._uuid()
            factor = self._price_factor(day)
            total = Decimal("0")
            for product, qty in lines:
                unit_cost = money(product.unit_cost * factor)
                line_total = money(unit_cost * qty)
                total += line_total
                self.on_order[product.sku] += qty
                self.result.purchase_order_items.append(
                    {
                        "id": self._uuid(),
                        "purchase_order_id": po_id,
                        "product_id": self.product_ids[product.sku],
                        "quantity": qty,
                        "unit_cost": unit_cost,
                        "line_total": line_total,
                    }
                )
            row = {
                "id": po_id,
                "business_id": self.business_id,
                "supplier_id": self.supplier_ids[supplier_code],
                "po_number": self._next_number("PO", 5),
                "order_date": day,
                "expected_date": expected,
                "received_date": None,
                "paid_date": None,
                "status": PurchaseOrderStatus.ORDERED,
                "total_amount": money(total),
            }
            self.result.purchase_orders.append(row)
            self.open_pos.append(
                _OpenPurchaseOrder(row, supplier, lines, expected + timedelta(days=delay))
            )

    # ------------------------------------------------------------------ order-to-cash
    def _book_sale(
        self, day: date, customer: ref.CustomerSpec, lines: list[tuple[ref.ProductSpec, int]]
    ) -> None:
        cancelled = self.rng.random() < CANCELLATION_RATE
        sale_id = self._uuid()
        factor = self._price_factor(day)
        discount = DISCOUNT[customer.customer_type]
        items: list[Row] = []
        total = Decimal("0")
        for product, requested in lines:
            quantity = requested if cancelled else min(requested, self.on_hand[product.sku])
            if quantity <= 0:
                continue  # out of stock: lost sale
            if not cancelled:
                self.on_hand[product.sku] -= quantity
            unit_price = money(product.unit_price * factor * (1 - discount))
            line_total = money(unit_price * quantity)
            total += line_total
            items.append(
                {
                    "id": self._uuid(),
                    "sale_id": sale_id,
                    "product_id": self.product_ids[product.sku],
                    "quantity": quantity,
                    "unit_price": unit_price,
                    "unit_cost": money(product.unit_cost * factor),
                    "line_total": line_total,
                }
            )
        if not items:
            return
        self.result.sale_items.extend(items)
        self.result.sales.append(
            {
                "id": sale_id,
                "business_id": self.business_id,
                "customer_id": self.customer_ids[customer.code],
                "sale_number": self._next_number("SO"),
                "sale_date": day,
                "status": SaleStatus.CANCELLED if cancelled else SaleStatus.COMPLETED,
                "total_amount": money(total),
            }
        )
        if cancelled:
            return
        self._invoice_and_collect(day, customer, sale_id, money(total))
        self._schedule_delivery(day, customer, sale_id)

    def _invoice_and_collect(
        self, day: date, customer: ref.CustomerSpec, sale_id: uuid.UUID, total: Decimal
    ) -> None:
        invoice_id = self._uuid()
        due = day + timedelta(days=customer.payment_terms_days)
        self.result.invoices.append(
            {
                "id": invoice_id,
                "business_id": self.business_id,
                "sale_id": sale_id,
                "customer_id": self.customer_ids[customer.code],
                "invoice_number": self._next_number("INV"),
                "issue_date": day,
                "due_date": due,
                "total_amount": total,
                "status": InvoiceStatus.ISSUED,
            }
        )
        rng = self.rng
        plan: list[tuple[date, Decimal]] = []
        match customer.payment_behaviour:
            case "cash":
                plan.append((day, total))
            case "prompt":
                plan.append((max(day, due + timedelta(days=rng.randint(-5, 3))), total))
            case "slow":
                plan.append((due + timedelta(days=rng.randint(5, 35)), total))
            case "chronic":
                roll = rng.random()
                if roll < 0.55:
                    plan.append((due + timedelta(days=rng.randint(25, 110)), total))
                else:
                    first = money(total * Decimal("0.5"))
                    plan.append((due + timedelta(days=rng.randint(15, 60)), first))
                    if roll < 0.92:  # the rest of the time the balance is never settled
                        plan.append((due + timedelta(days=rng.randint(90, 200)), total - first))
        cash_like = customer.payment_behaviour == "cash"
        for pay_date, amount in plan:
            if pay_date > self.anchor or amount <= 0:
                continue
            if cash_like:
                method = rng.choices([PaymentMethod.CASH, PaymentMethod.MOBILE_MONEY], [60, 40])[0]
            else:
                method = rng.choices(
                    [PaymentMethod.BANK_TRANSFER, PaymentMethod.MOBILE_MONEY, PaymentMethod.CHEQUE],
                    [70, 20, 10],
                )[0]
            self.result.payments.append(
                {
                    "id": self._uuid(),
                    "business_id": self.business_id,
                    "invoice_id": invoice_id,
                    "payment_date": pay_date,
                    "amount": amount,
                    "method": method,
                    "reference": self._next_number("PMT"),
                }
            )

    def _schedule_delivery(self, day: date, customer: ref.CustomerSpec, sale_id: uuid.UUID) -> None:
        in_lusaka = customer.city == "Lusaka"
        if in_lusaka and customer.customer_type is CustomerType.RETAIL and self.rng.random() > 0.3:
            return  # customer collected from the warehouse
        transit = ref.TRANSIT_DAYS[customer.city]
        scheduled = day + timedelta(days=transit)
        if scheduled.weekday() == 6:
            scheduled += timedelta(days=1)
        self.deliveries_by_day[day].append(transit)

        rainy = scheduled.month in (11, 12, 1, 2, 3)
        late_probability = 0.07 + (
            0.25 if rainy and customer.city in ref.RAIN_AFFECTED_CITIES else 0
        )
        status, delivered, reason = DeliveryStatus.DELIVERED, scheduled, None
        if scheduled > self.anchor:
            status = DeliveryStatus.IN_TRANSIT if day < self.anchor else DeliveryStatus.SCHEDULED
            delivered = None
        else:
            roll = self.rng.random()
            if roll < 0.01:
                status, delivered = DeliveryStatus.FAILED, None
                reason = "Customer premises closed on arrival"
            elif roll < 0.01 + late_probability:
                reason = (
                    ref.DELAY_REASONS[0]
                    if rainy and customer.city in ref.RAIN_AFFECTED_CITIES
                    else self.rng.choice(ref.DELAY_REASONS[1:])
                )
                actual = scheduled + timedelta(days=self.rng.randint(1, 5))
                if actual > self.anchor:
                    status, delivered = DeliveryStatus.DELAYED, None
                else:
                    delivered = actual
        self.result.deliveries.append(
            {
                "id": self._uuid(),
                "business_id": self.business_id,
                "sale_id": sale_id,
                "delivery_number": self._next_number("DEL"),
                "destination_city": customer.city,
                "scheduled_date": scheduled,
                "delivered_date": delivered,
                "status": status,
                "vehicle_registration": self.rng.choice(ref.VEHICLES),
                "delay_reason": reason,
            }
        )

    # ------------------------------------------------------------------ expenses
    def _add_expense(
        self,
        day: date,
        category: ExpenseCategory,
        description: str,
        amount: Decimal,
        method: PaymentMethod,
        supplier_code: str | None = None,
    ) -> None:
        self.result.expenses.append(
            {
                "id": self._uuid(),
                "business_id": self.business_id,
                "supplier_id": self.supplier_ids[supplier_code] if supplier_code else None,
                "data_import_id": None,
                "category": category,
                "description": description,
                "amount": money(amount),
                "expense_date": day,
                "payment_method": method,
                "reference": self._next_number("EXP"),
            }
        )

    def _fuel_price_index(self, day: date) -> Decimal:
        days_before = (self.anchor - day).days
        if days_before <= 32:
            return Decimal("1.38")  # sharp pump-price increase in the most recent review
        if days_before <= 400:
            return Decimal("1.12")
        return Decimal("1.0")

    def _daily_expenses(self, day: date) -> None:
        rng = self.rng
        E, M = ExpenseCategory, PaymentMethod
        month_label = day.strftime("%B %Y")
        noise = lambda spread: Decimal(str(round(rng.uniform(1 - spread, 1 + spread), 4)))  # noqa: E731

        # Rent (reviewed every January, +10%)
        if day.day == 1:
            rent = self._annual_factor(day, "1.10")
            self._add_expense(
                day,
                E.RENT,
                f"Warehouse rent — {month_label}",
                Decimal(36000) * rent,
                M.BANK_TRANSFER,
                "SUP-010",
            )
            self._add_expense(
                day,
                E.RENT,
                f"Office rent — {month_label}",
                Decimal(9500) * rent,
                M.BANK_TRANSFER,
                "SUP-010",
            )
            self._add_expense(
                day, E.OTHER, f"Security services — {month_label}", Decimal(4800), M.BANK_TRANSFER
            )

        # Payroll on the 25th (or the Friday before if it falls on a weekend)
        payday = day.replace(day=25)
        while payday.weekday() >= 5:
            payday -= timedelta(days=1)
        if day == payday:
            payroll = Decimal(152000) * self._annual_factor(day, "1.08")
            if (self.anchor - day).days <= 130:
                payroll += Decimal(11500)  # two drivers hired to serve new accounts
            self._add_expense(
                day, E.SALARIES, f"Staff salaries — {month_label}", payroll, M.BANK_TRANSFER
            )
            self._add_expense(
                day,
                E.SALARIES,
                f"Statutory contributions (NAPSA, NHIMA) — {month_label}",
                payroll * Decimal("0.06"),
                M.BANK_TRANSFER,
            )

        # Utilities
        if day.day == 5:
            self._add_expense(
                day,
                E.UTILITIES,
                f"Internet & telephone — {month_label}",
                Decimal(2400),
                M.BANK_TRANSFER,
            )
        if day.day == 10:
            winter = Decimal("1.15") if day.month in (6, 7, 8) else Decimal(1)
            self._add_expense(
                day,
                E.UTILITIES,
                f"Electricity — {month_label}",
                Decimal(5800) * winter * noise(0.12),
                M.BANK_TRANSFER,
            )
        if day.day == 12:
            self._add_expense(
                day,
                E.UTILITIES,
                f"Water & sewerage — {month_label}",
                Decimal(1150) * noise(0.1),
                M.BANK_TRANSFER,
            )

        # Transport: weekly fuel tied to last week's delivery distances and the fuel price.
        if day.weekday() == 0:
            transit_days = sum(
                sum(self.deliveries_by_day.get(day - timedelta(days=i), [])) for i in range(1, 8)
            )
            if transit_days:
                fuel = Decimal(95) * transit_days * self._fuel_price_index(day) * noise(0.06)
                self._add_expense(
                    day, E.TRANSPORT, "Diesel for delivery fleet", fuel, M.CASH, "SUP-009"
                )
        if day.day == 15:
            self._add_expense(
                day,
                E.TRANSPORT,
                "Routine fleet servicing",
                Decimal(rng.randint(3000, 6500)),
                M.BANK_TRANSFER,
                "SUP-013",
            )
        if day.month == 1 and day.day == 8:
            self._add_expense(
                day,
                E.TRANSPORT,
                f"Vehicle insurance & road tax {day.year}",
                Decimal(26000),
                M.BANK_TRANSFER,
            )
        if day.day == 20 and rng.random() < 0.15:
            self._add_expense(
                day,
                E.TRANSPORT,
                "Unscheduled vehicle repairs",
                Decimal(rng.randint(4000, 11000)),
                M.BANK_TRANSFER,
                "SUP-013",
            )
        recent_repairs = {
            26: ("Gearbox overhaul — BAH 4821", 18400),
            19: ("Replacement tyres (6) — ALB 2290", 12600),
            9: ("Clutch replacement — BCD 7714", 7900),
        }
        days_before = (self.anchor - day).days
        if days_before in recent_repairs:
            description, amount = recent_repairs[days_before]
            self._add_expense(
                day, E.TRANSPORT, description, Decimal(amount), M.BANK_TRANSFER, "SUP-013"
            )

        # Marketing
        if day.day == 20:
            self._add_expense(
                day,
                E.MARKETING,
                "Community radio advertising",
                Decimal(rng.randint(1800, 3200)),
                M.MOBILE_MONEY,
                "SUP-012",
            )
        if day.month == 9 and day.day == 5:
            self._add_expense(
                day,
                E.MARKETING,
                "Planting-season campaign (radio & posters)",
                Decimal(14000),
                M.BANK_TRANSFER,
                "SUP-012",
            )

        # Other
        if day.day == 28:
            self._add_expense(
                day, E.OTHER, "Bank charges", Decimal(rng.randint(900, 1500)), M.BANK_TRANSFER
            )
        if day.weekday() == 2 and rng.random() < 0.25:
            self._add_expense(
                day,
                E.OTHER,
                "Stationery & office supplies",
                Decimal(rng.randint(250, 1200)),
                M.CASH,
            )

    # ------------------------------------------------------------------ main loop
    def run(self) -> SimulationResult:
        self._build_reference_rows()

        # Burn-in: estimate typical demand before the recorded history starts.
        for offset in range(60, 0, -1):
            day = self.start - timedelta(days=offset)
            requested: dict[str, int] = defaultdict(int)
            for _, lines in self._generate_orders(day):
                for product, qty in lines:
                    requested[product.sku] += qty
            self._record_demand(requested)
        self._recompute_reorder_points(self.start)
        for p in ref.PRODUCTS:
            self.on_hand[p.sku] = self.reorder_qty[p.sku] + self.reorder_level[p.sku]

        day = self.start
        while day <= self.anchor:
            self._receive_purchase_orders(day)
            requested = defaultdict(int)
            for customer, lines in self._generate_orders(day):
                for product, qty in lines:
                    requested[product.sku] += qty
                self._book_sale(day, customer, lines)
            self._record_demand(requested)
            if day.weekday() == 0:
                self._recompute_reorder_points(day)
            self._place_purchase_orders(day)
            self._daily_expenses(day)
            day += timedelta(days=1)

        self._recompute_reorder_points(self.anchor)
        for p in ref.PRODUCTS:
            self.result.inventory_items.append(
                {
                    "id": self._uuid(),
                    "business_id": self.business_id,
                    "product_id": self.product_ids[p.sku],
                    "location": ref.WAREHOUSE,
                    "quantity_on_hand": self.on_hand[p.sku],
                    "reorder_level": self.reorder_level[p.sku],
                    "reorder_quantity": self.reorder_qty[p.sku],
                }
            )
        return self.result
