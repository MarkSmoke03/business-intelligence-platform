"""Static reference data for the fictional demo business, Kafue Valley Distributors Ltd.

All names are fictional. Prices are current (as of the seed anchor date) in ZMW; the
simulation deflates them for earlier quarters to model inflation.
"""

from dataclasses import dataclass
from decimal import Decimal

from app.models.enums import CustomerType, UserRole

BUSINESS = {
    "name": "Kafue Valley Distributors Ltd",
    "slug": "kafue-valley-distributors",
    "industry": "Wholesale distribution — groceries, household goods and farm inputs",
    "city": "Lusaka",
    "country_code": "ZM",
    "currency_code": "ZMW",
    "timezone": "Africa/Lusaka",
    "date_format": "DD/MM/YYYY",
    "fiscal_year_start_month": 1,
}

WAREHOUSE = "Lusaka Main Warehouse"

USERS = [
    ("natasha.banda@kafuevalley.example", "Natasha Banda", "Managing Director", UserRole.OWNER),
    ("joseph.mwale@kafuevalley.example", "Joseph Mwale", "Finance Manager", UserRole.MANAGER),
    ("chipo.phiri@kafuevalley.example", "Chipo Phiri", "Operations Manager", UserRole.MANAGER),
    ("daniel.zulu@kafuevalley.example", "Daniel Zulu", "Business Analyst", UserRole.ANALYST),
    ("mwila.tembo@kafuevalley.example", "Mwila Tembo", "Board Member", UserRole.VIEWER),
]

# Every demo user signs in with this password (documented in START_HERE.txt). Demo only.
DEMO_PASSWORD = "ledgerlens-demo"


@dataclass(frozen=True)
class SupplierSpec:
    code: str
    name: str
    city: str
    lead_time_days: int
    payment_terms_days: int = 30
    supplies_stock: bool = True


SUPPLIERS = [
    SupplierSpec("SUP-001", "Mkushi Milling Company", "Mkushi", 4),
    SupplierSpec("SUP-002", "Copperbelt Edible Oils", "Ndola", 6),
    SupplierSpec("SUP-003", "Mazabuka Sugar Traders", "Mazabuka", 5),
    SupplierSpec("SUP-004", "Lusaka Household Products", "Lusaka", 3),
    SupplierSpec("SUP-005", "Chongwe Agro Inputs", "Chongwe", 7),
    SupplierSpec("SUP-006", "Kafue Foods & Beverages", "Kafue", 4),
    SupplierSpec("SUP-007", "Siavonga Kapenta Suppliers", "Siavonga", 5),
    SupplierSpec("SUP-008", "Northern Rice Growers Co-operative", "Kasama", 10),
    # Service suppliers (expenses only)
    SupplierSpec("SUP-009", "Great North Road Fuel Services", "Lusaka", 0, 0, False),
    SupplierSpec("SUP-010", "Longacres Property Holdings", "Lusaka", 0, 0, False),
    SupplierSpec("SUP-011", "Zed Clearing & Forwarding", "Lusaka", 0, 14, False),
    SupplierSpec("SUP-012", "Mulungushi Media Services", "Lusaka", 0, 14, False),
    SupplierSpec("SUP-013", "Kabulonga Motor Works", "Lusaka", 0, 7, False),
]

# Seasonal demand multipliers by month (Jan..Dec).
SEASON_PROFILES: dict[str, tuple[float, ...]] = {
    "staple": (1.0, 0.95, 1.0, 1.0, 1.0, 0.98, 1.0, 1.0, 1.02, 1.05, 1.08, 1.18),
    # Planting season: farm inputs peak October–December as the rains arrive.
    "agri": (0.55, 0.2, 0.1, 0.08, 0.08, 0.08, 0.12, 0.3, 0.8, 1.7, 2.6, 1.5),
    # Hot season (September–November) lifts beverage demand.
    "beverage": (1.0, 1.0, 0.95, 0.9, 0.8, 0.72, 0.72, 0.9, 1.2, 1.45, 1.4, 1.25),
    "flat": (1.0,) * 12,
}


@dataclass(frozen=True)
class ProductSpec:
    sku: str
    name: str
    category: str
    unit: str
    unit_cost: Decimal
    unit_price: Decimal
    supplier_code: str
    popularity: float  # relative likelihood of appearing on an order line
    typical_qty: float  # typical quantity on a wholesale order line
    season: str = "staple"


def _p(
    sku: str,
    name: str,
    category: str,
    unit: str,
    cost: str,
    price: str,
    supplier_code: str,
    popularity: float,
    typical_qty: float,
    season: str = "staple",
) -> ProductSpec:
    return ProductSpec(
        sku,
        name,
        category,
        unit,
        Decimal(cost),
        Decimal(price),
        supplier_code,
        popularity,
        typical_qty,
        season,
    )


# fmt: off
PRODUCTS = [
    _p("KVD-MM-25B", "Breakfast Mealie Meal 25kg", "Staples", "bag", "232.00", "289.00", "SUP-001", 9, 20),
    _p("KVD-MM-25R", "Roller Meal 25kg", "Staples", "bag", "188.00", "235.00", "SUP-001", 7, 20),
    _p("KVD-OIL-5L", "Sunflower Cooking Oil 5L", "Staples", "bottle", "166.00", "205.00", "SUP-002", 7, 12),
    _p("KVD-OIL-2L", "Sunflower Cooking Oil 2L", "Staples", "bottle", "71.00", "89.00", "SUP-002", 5, 14),
    _p("KVD-SUG-2K", "White Sugar 2kg", "Staples", "pack", "45.50", "57.00", "SUP-003", 8, 30),
    _p("KVD-SUG-10K", "White Sugar 10kg", "Staples", "bag", "212.00", "262.00", "SUP-003", 3, 6),
    _p("KVD-RIC-10K", "Long Grain Rice 10kg", "Staples", "bag", "203.00", "255.00", "SUP-008", 3, 6),
    _p("KVD-SAL-1K", "Iodised Table Salt 1kg", "Groceries", "pack", "9.40", "12.50", "SUP-004", 5, 24),
    _p("KVD-KAP-1K", "Dried Kapenta 1kg", "Groceries", "pack", "116.00", "149.00", "SUP-007", 3, 6),
    _p("KVD-BEA-CT", "Baked Beans 410g (carton of 24)", "Groceries", "carton", "305.00", "379.00", "SUP-006", 2, 2),
    _p("KVD-SOY-1K", "Soya Chunks 1kg", "Groceries", "pack", "33.50", "43.00", "SUP-006", 3, 10),
    _p("KVD-TEA-250", "Black Tea Leaves 250g", "Groceries", "pack", "23.80", "31.00", "SUP-006", 3, 10),
    _p("KVD-WAT-24", "Bottled Water 500ml (pack of 24)", "Beverages", "pack", "61.00", "78.00", "SUP-006", 4, 10, "beverage"),
    _p("KVD-JUI-CT", "Mixed Fruit Juice 1L (carton of 12)", "Beverages", "carton", "212.00", "265.00", "SUP-006", 2, 3, "beverage"),
    _p("KVD-SOP-CT", "Laundry Bar Soap (carton of 24)", "Household", "carton", "226.00", "279.00", "SUP-004", 3, 3, "flat"),
    _p("KVD-DET-1K", "Washing Powder 1kg", "Household", "pack", "37.50", "47.00", "SUP-004", 4, 15, "flat"),
    _p("KVD-CND-BX", "Household Candles (box of 6)", "Household", "box", "20.50", "27.00", "SUP-004", 3, 10, "flat"),
    _p("KVD-FRT-DC", "D-Compound Fertiliser 50kg", "Farm Inputs", "bag", "815.00", "965.00", "SUP-005", 6, 14, "agri"),
    _p("KVD-FRT-UR", "Urea Fertiliser 50kg", "Farm Inputs", "bag", "785.00", "925.00", "SUP-005", 5, 12, "agri"),
    _p("KVD-SED-MZ", "Hybrid Maize Seed 10kg", "Farm Inputs", "bag", "555.00", "685.00", "SUP-005", 5, 8, "agri"),
]


@dataclass(frozen=True)
class CustomerSpec:
    code: str
    name: str
    customer_type: CustomerType
    city: str
    province: str
    payment_terms_days: int
    order_weight: float  # relative order frequency
    payment_behaviour: str  # cash | prompt | slow | chronic
    onboarded_days_ago: int | None = None  # None = customer for the whole history


C = CustomerType
CUSTOMERS = [
    CustomerSpec("CUS-001", "Chilenje Corner Store", C.RETAIL, "Lusaka", "Lusaka", 0, 1.0, "cash"),
    CustomerSpec("CUS-002", "Kalingalinga Mini Mart", C.RETAIL, "Lusaka", "Lusaka", 0, 0.9, "cash"),
    CustomerSpec("CUS-003", "Matero Family Grocers", C.RETAIL, "Lusaka", "Lusaka", 7, 0.8, "prompt"),
    CustomerSpec("CUS-004", "Copperbelt Wholesalers Ltd", C.WHOLESALE, "Ndola", "Copperbelt", 30, 2.2, "prompt"),
    CustomerSpec("CUS-005", "Nkana East Supermarket", C.RETAIL, "Kitwe", "Copperbelt", 14, 1.2, "prompt"),
    CustomerSpec("CUS-006", "Mutende Supermarket", C.RETAIL, "Kabwe", "Central", 14, 1.0, "slow"),
    CustomerSpec("CUS-007", "Kabwe Boarding Schools Trust", C.INSTITUTIONAL, "Kabwe", "Central", 30, 0.9, "chronic"),
    CustomerSpec("CUS-008", "Chipata Agro Dealers", C.AGRI_DEALER, "Chipata", "Eastern", 30, 1.1, "slow"),
    CustomerSpec("CUS-009", "Katete Farmers Co-operative", C.AGRI_DEALER, "Katete", "Eastern", 30, 1.0, "chronic"),
    CustomerSpec("CUS-010", "Riverside Lodge Livingstone", C.HOSPITALITY, "Livingstone", "Southern", 30, 0.6, "prompt"),
    CustomerSpec("CUS-011", "Falls View Catering Services", C.HOSPITALITY, "Livingstone", "Southern", 30, 0.7, "slow"),
    CustomerSpec("CUS-012", "Solwezi Mine Catering Services", C.INSTITUTIONAL, "Solwezi", "North-Western", 45, 1.4, "slow"),
    CustomerSpec("CUS-013", "Kasama Trading Post", C.WHOLESALE, "Kasama", "Northern", 14, 1.0, "prompt"),
    CustomerSpec("CUS-014", "Mansa General Dealers", C.WHOLESALE, "Mansa", "Luapula", 14, 0.8, "slow"),
    CustomerSpec("CUS-015", "Kafue Road Wholesale", C.WHOLESALE, "Lusaka", "Lusaka", 30, 1.8, "prompt"),
    CustomerSpec("CUS-016", "Mumbwa Farm Supplies", C.AGRI_DEALER, "Mumbwa", "Central", 30, 0.9, "prompt"),
    CustomerSpec("CUS-017", "Chongwe Rural Stores", C.RETAIL, "Chongwe", "Lusaka", 7, 0.6, "prompt"),
    CustomerSpec("CUS-018", "Lusaka East Clinic Canteen", C.INSTITUTIONAL, "Lusaka", "Lusaka", 30, 0.6, "slow"),
    CustomerSpec("CUS-019", "Mongu Riverside Traders", C.WHOLESALE, "Mongu", "Western", 14, 0.7, "chronic"),
    CustomerSpec("CUS-020", "Choma Grain & Grocery", C.WHOLESALE, "Choma", "Southern", 14, 0.9, "prompt"),
    CustomerSpec("CUS-021", "Ndola Central Mini Market", C.RETAIL, "Ndola", "Copperbelt", 7, 0.7, "prompt"),
    CustomerSpec("CUS-022", "Mazabuka Agro Centre", C.AGRI_DEALER, "Mazabuka", "Southern", 30, 1.0, "prompt"),
    CustomerSpec("CUS-023", "Garden Compound Traders", C.RETAIL, "Lusaka", "Lusaka", 0, 0.7, "cash"),
    CustomerSpec("CUS-024", "Northmead Express Grocers", C.RETAIL, "Lusaka", "Lusaka", 7, 0.8, "prompt"),
    # Recently won accounts — the main driver of recent revenue growth.
    CustomerSpec("CUS-025", "Lumwana Camp Provisions", C.INSTITUTIONAL, "Solwezi", "North-Western", 30, 1.6, "slow", 110),
    CustomerSpec("CUS-026", "Kitwe Metro Wholesale", C.WHOLESALE, "Kitwe", "Copperbelt", 30, 1.7, "prompt", 85),
    CustomerSpec("CUS-027", "Petauke Farmers Hub", C.AGRI_DEALER, "Petauke", "Eastern", 30, 1.2, "prompt", 60),
    CustomerSpec("CUS-028", "Makeni Mall Superstore", C.RETAIL, "Lusaka", "Lusaka", 14, 1.1, "prompt", 50),
]

# fmt: on

CREDIT_LIMITS = {
    C.RETAIL: Decimal("25000"),
    C.WHOLESALE: Decimal("250000"),
    C.INSTITUTIONAL: Decimal("200000"),
    C.HOSPITALITY: Decimal("60000"),
    C.AGRI_DEALER: Decimal("300000"),
}

# Road distance from Lusaka in days of transit (used for delivery scheduling).
TRANSIT_DAYS = {
    "Lusaka": 1,
    "Chongwe": 1,
    "Kafue": 1,
    "Kabwe": 1,
    "Mumbwa": 1,
    "Mazabuka": 1,
    "Ndola": 2,
    "Kitwe": 2,
    "Choma": 2,
    "Livingstone": 2,
    "Katete": 2,
    "Petauke": 2,
    "Chipata": 3,
    "Solwezi": 3,
    "Mongu": 3,
    "Mansa": 3,
    "Kasama": 4,
}
# Routes most affected by rainy-season road conditions.
RAIN_AFFECTED_CITIES = {"Chipata", "Katete", "Petauke", "Mongu", "Mansa", "Kasama", "Solwezi"}

VEHICLES = ["BAH 4821", "ALB 2290", "BCD 7714", "BAK 1036", "BCF 5502"]

DELAY_REASONS = [
    "Road conditions after heavy rains",
    "Vehicle breakdown en route",
    "Fuel shortage at depot",
    "Weighbridge queue",
    "Customer requested a later delivery",
]
