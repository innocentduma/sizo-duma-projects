"""Deterministic, explicitly synthetic banking data generation."""

from __future__ import annotations

import csv
import random
from datetime import date, timedelta
from pathlib import Path
from typing import Iterator

COUNTRIES = ("IE", "DE", "FR", "NL", "ES", "IT", "GB", "US", "BE", "LU")
SECTORS = (
    "Financials",
    "Real Estate",
    "Manufacturing",
    "Technology",
    "Energy",
    "Healthcare",
    "Retail",
    "Public Sector",
    "Transport",
    "Telecommunications",
)
CURRENCIES = ("EUR", "GBP", "USD")
RATINGS = ("AAA", "AA", "A", "BBB", "BB", "B", "CCC")
FIELDS = (
    "exposure_id",
    "counterparty_id",
    "lei",
    "country",
    "sector",
    "currency",
    "exposure_eur",
    "limit_eur",
    "pd",
    "lgd",
    "collateral_eur",
    "collateral_valuation_date",
    "rating",
    "is_npl",
    "source_system",
    "as_of_date",
)


def _write_rows(path: Path, fields: tuple[str, ...], rows: Iterator[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def generate_portfolio(
    output_dir: Path,
    exposure_count: int = 100_000,
    counterparty_count: int = 20_000,
    seed: int = 239,
    inject_defects: bool = True,
) -> tuple[Path, Path]:
    """Write deterministic counterparties and exposures; all IDs are fictional."""
    if exposure_count < 1:
        raise ValueError("exposure_count must be positive")
    if counterparty_count < 1 or counterparty_count > exposure_count:
        raise ValueError("counterparty_count must be in [1, exposure_count]")

    rng = random.Random(seed)
    as_of = date(2026, 9, 30)
    counterparties_path = output_dir / "counterparties.csv"
    exposures_path = output_dir / "exposures.csv"
    counterparties = [
        {
            "counterparty_id": f"SYN-CP-{index:06d}",
            "lei": f"SYNTHETIC-LEI-{index:06d}",
            "country": rng.choice(COUNTRIES),
            "sector": rng.choice(SECTORS),
            "risk_rating": rng.choice(RATINGS),
        }
        for index in range(1, counterparty_count + 1)
    ]
    _write_rows(
        counterparties_path,
        ("counterparty_id", "lei", "country", "sector", "risk_rating"),
        iter(counterparties),
    )

    def selected(count: int) -> set[int]:
        if not inject_defects:
            return set()
        return set(rng.sample(range(exposure_count), max(1, min(exposure_count, count))))

    bad_lei = selected(exposure_count // 200)
    duplicate_id = selected(exposure_count // 1000)
    negative_exposure = selected(exposure_count // 2000)
    stale_collateral = selected(exposure_count // 100)
    bad_currency = selected(exposure_count // 2000)

    def exposure_rows() -> Iterator[dict]:
        for index in range(exposure_count):
            cp = counterparties[rng.randrange(counterparty_count)]
            exposure = rng.randint(10_000, 5_000_000)
            collateral = rng.randint(0, exposure)
            valuation_date = as_of - timedelta(days=rng.randint(0, 180))
            if index in bad_lei:
                lei = ""
            else:
                lei = cp["lei"]
            if index in negative_exposure:
                exposure = -exposure
            if index in stale_collateral:
                valuation_date = as_of - timedelta(days=500)
            yield {
                "exposure_id": f"SYN-EXP-{index:08d}" if index not in duplicate_id else f"SYN-EXP-{max(0, index - 1):08d}",
                "counterparty_id": cp["counterparty_id"],
                "lei": lei,
                "country": cp["country"],
                "sector": cp["sector"],
                "currency": "XXX" if index in bad_currency else rng.choice(CURRENCIES),
                "exposure_eur": exposure,
                "limit_eur": rng.randint(100_000, 6_000_000),
                "pd": round(rng.uniform(0.0001, 0.20), 6),
                "lgd": round(rng.uniform(0.05, 0.85), 6),
                "collateral_eur": collateral,
                "collateral_valuation_date": valuation_date.isoformat(),
                "rating": cp["risk_rating"],
                "is_npl": str(rng.random() < 0.035).lower(),
                "source_system": rng.choice(("CREDIT_CORE", "TREASURY", "FINANCE_GL")),
                "as_of_date": as_of.isoformat(),
            }

    _write_rows(exposures_path, FIELDS, exposure_rows())
    return counterparties_path, exposures_path
