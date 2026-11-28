"""Seed the database with the demo business.

Usage (from backend/):
    python -m app.seed                      # reset + seed, history ending today (Africa/Lusaka)
    python -m app.seed --anchor-date 2026-11-27 --random-seed 42
"""

import argparse
import logging
import time
from datetime import date, datetime
from zoneinfo import ZoneInfo

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.session import SessionLocal
from app.seed.loader import load_simulation, reset_database
from app.seed.reference_data import BUSINESS, DEMO_PASSWORD, USERS
from app.seed.simulation import DemoSimulation

logger = logging.getLogger("app.seed")


def main() -> None:
    parser = argparse.ArgumentParser(description="Reset the database and load demo data.")
    parser.add_argument(
        "--anchor-date",
        type=date.fromisoformat,
        default=None,
        help="Last day of simulated history (YYYY-MM-DD). Defaults to today in Africa/Lusaka.",
    )
    parser.add_argument("--random-seed", type=int, default=42)
    parser.add_argument("--history-days", type=int, default=730)
    args = parser.parse_args()

    configure_logging(get_settings().log_level)
    anchor = args.anchor_date or datetime.now(ZoneInfo(BUSINESS["timezone"])).date()

    started = time.perf_counter()
    logger.info(
        "Simulating %d days of operations ending %s (seed=%d)",
        args.history_days,
        anchor,
        args.random_seed,
    )
    result = DemoSimulation(anchor, seed=args.random_seed, history_days=args.history_days).run()

    with SessionLocal.begin() as session:  # one transaction: all or nothing
        reset_database(session)
        load_simulation(session, result)

    logger.info(
        "Seed complete in %.1fs — business: %s", time.perf_counter() - started, BUSINESS["name"]
    )
    logger.info(
        "Demo sign-in: %s / %s (all demo users share this password)", USERS[0][0], DEMO_PASSWORD
    )


if __name__ == "__main__":
    main()
