"""Data-quality controls and reportable issue generation."""

from __future__ import annotations

from datetime import date
from typing import Iterable

ALLOWED_CURRENCIES = {"EUR", "GBP", "USD"}
ALLOWED_RATINGS = {"AAA", "AA", "A", "BBB", "BB", "B", "CCC"}


def evaluate_rows(
    rows: Iterable[dict],
    as_of_date: date,
    max_collateral_age_days: int = 365,
    gate_threshold_pct: float = 99.0,
) -> tuple[list[dict], dict]:
    issues: list[dict] = []
    seen_exposure_ids: set[str] = set()
    counts = {
        "rows_checked": 0,
        "missing_lei": 0,
        "duplicate_exposure_id": 0,
        "invalid_currency": 0,
        "invalid_rating": 0,
        "negative_exposure": 0,
        "stale_collateral": 0,
        "invalid_pd_lgd": 0,
    }

    def flag(row: dict, rule_id: str, severity: str, field: str, detail: str) -> None:
        issues.append(
            {
                "issue_id": f"ISS-{len(issues) + 1:07d}",
                "record_id": row["exposure_id"],
                "rule_id": rule_id,
                "severity": severity,
                "field": field,
                "detail": detail,
                "status": "OPEN",
                "owner": "Risk Data Steward",
            }
        )

    for row in rows:
        counts["rows_checked"] += 1
        exposure_id = row["exposure_id"]
        if exposure_id in seen_exposure_ids:
            counts["duplicate_exposure_id"] += 1
            flag(row, "DQ-UNI-001", "HIGH", "exposure_id", "Exposure identifier is not unique")
        seen_exposure_ids.add(exposure_id)
        if not row["lei"]:
            counts["missing_lei"] += 1
            flag(row, "DQ-COM-001", "HIGH", "lei", "Counterparty LEI is missing")
        if row["currency"] not in ALLOWED_CURRENCIES:
            counts["invalid_currency"] += 1
            flag(row, "DQ-VAL-001", "HIGH", "currency", "Currency is not in the approved code set")
        if row["rating"] not in ALLOWED_RATINGS:
            counts["invalid_rating"] += 1
            flag(row, "DQ-VAL-002", "MEDIUM", "rating", "Risk rating is not in the approved scale")
        if float(row["exposure_eur"]) < 0:
            counts["negative_exposure"] += 1
            flag(row, "DQ-VAL-003", "HIGH", "exposure_eur", "Exposure is negative")
        valuation_date = date.fromisoformat(row["collateral_valuation_date"])
        if (as_of_date - valuation_date).days > max_collateral_age_days:
            counts["stale_collateral"] += 1
            flag(row, "DQ-TIM-001", "MEDIUM", "collateral_valuation_date", "Valuation is older than 365 days")
        if not 0 <= float(row["pd"]) <= 1 or not 0 <= float(row["lgd"]) <= 1:
            counts["invalid_pd_lgd"] += 1
            flag(row, "DQ-VAL-004", "HIGH", "pd/lgd", "PD or LGD is outside [0, 1]")

    denominator = counts["rows_checked"] or 1
    counts["issue_count"] = len(issues)
    counts["quality_score_pct"] = round(
        100 * (1 - sum(counts[key] for key in counts if key not in {"rows_checked", "issue_count", "quality_score_pct"}) / denominator),
        2,
    )
    counts["gate"] = "PASS" if counts["quality_score_pct"] >= gate_threshold_pct else "FAIL"
    return issues, counts
