"""EBA Transparency Exercise enrichment.

Locked definitions (change 2 specification):
- Reference period 202506, the latest period common to all three files.
- Own funds: tr_oth.csv Item 2520101, all dimension codes 0, one row per bank.
- Sovereign direct exposure: tr_sov.csv Item 2520810, Maturity 8 only
  (proven total bucket), summed across country codes per bank, then by NSA.
- Amounts are reported as published; the unit is not asserted.
- Numeric country codes are summed, never labelled.
- EBA-derived figures are never blended with synthetic exposures or ledger.
"""

from __future__ import annotations

import csv
import hashlib
import json
import urllib.request
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

EBA_FILES = ("tr_cre.csv", "tr_sov.csv", "tr_oth.csv")
OWN_FUNDS_ITEM = "2520101"
SOVEREIGN_ITEM = "2520810"
SOVEREIGN_TOTAL_MATURITY = "8"
SOURCE_NAME = "EBA EU-wide Transparency Exercise"
SOURCE_URL = "https://www.eba.europa.eu/risk-analysis-and-data/eu-wide-transparency-exercise"
DOWNLOAD_BASE_URL = "https://www.eba.europa.eu/assets/TE2025/Full_database/883401"
USER_AGENT = "RiskDataHub-BCBS239/0.1 (portfolio reproducibility fetch)"
TOLERANCE = 0.01

REQUIRED_COLUMNS = {
    "tr_oth.csv": {"LEI_Code", "NSA", "Period", "Item", "Label", "Amount"},
    "tr_sov.csv": {"LEI_Code", "NSA", "Period", "Item", "Label", "Country", "Maturity", "Amount"},
}

def _clean(row: dict) -> dict:
    return {
        (k or "").strip().strip('"'): (v.strip().strip('"') if isinstance(v, str) else "")
        for k, v in row.items()
    }

def _rows(path: Path):
    if not path.is_file():
        raise FileNotFoundError(f"EBA source file does not exist: {path}")
    with path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        columns = {(c or "").strip().strip('"') for c in (reader.fieldnames or [])}
        required = REQUIRED_COLUMNS.get(path.name, set())
        missing = required - columns
        if missing:
            raise ValueError(f"{path.name} is missing required columns: {sorted(missing)}")
        for row in reader:
            yield _clean(row)

def _amount(row: dict) -> float:
    value = row.get("Amount", "")
    return float(value) if value not in ("", None) else 0.0

def own_funds_by_nsa(public_dir: Path, period: str) -> tuple[list[dict], dict]:
    per_bank: dict[str, float] = {}
    bank_nsa: dict[str, str] = {}
    for row in _rows(public_dir / "tr_oth.csv"):
        if row["Period"] != period or row["Item"] != OWN_FUNDS_ITEM:
            continue
        lei = row["LEI_Code"]
        if lei in per_bank:
            raise ValueError(f"Duplicate own-funds row for bank {lei} in period {period}")
        per_bank[lei] = _amount(row)
        bank_nsa[lei] = row["NSA"]
    if not per_bank:
        raise ValueError(f"No own-funds rows (Item {OWN_FUNDS_ITEM}) for period {period}")
    totals: dict[str, float] = defaultdict(float)
    counts: dict[str, int] = defaultdict(int)
    for lei, amount in per_bank.items():
        totals[bank_nsa[lei]] += amount
        counts[bank_nsa[lei]] += 1
    table = [
        {"nsa": nsa, "bank_count": counts[nsa], "own_funds_amount_as_reported": round(totals[nsa], 4)}
        for nsa in sorted(totals)
    ]
    bank_total = round(sum(per_bank.values()), 4)
    report_total = round(sum(totals.values()), 4)
    control = {
        "control_id": "REC-EBA-OWN-001",
        "source_file": "tr_oth.csv",
        "item": OWN_FUNDS_ITEM,
        "period": period,
        "bank_count": len(per_bank),
        "nsa_count": len(table),
        "source_total_amount_as_reported": bank_total,
        "report_total_amount_as_reported": report_total,
        "variance_amount_as_reported": round(report_total - bank_total, 4),
    }
    control["status"] = "PASS" if abs(control["variance_amount_as_reported"]) <= TOLERANCE else "FAIL"
    return table, control

def sovereign_by_nsa(public_dir: Path, period: str) -> tuple[list[dict], dict]:
    maturity_total: dict[tuple[str, str], float] = defaultdict(float)
    maturity_parts: dict[tuple[str, str], float] = defaultdict(float)
    bank_nsa: dict[str, str] = {}
    for row in _rows(public_dir / "tr_sov.csv"):
        if row["Period"] != period or row["Item"] != SOVEREIGN_ITEM:
            continue
        key = (row["LEI_Code"], row["Country"])
        bank_nsa[row["LEI_Code"]] = row["NSA"]
        if row["Maturity"] == SOVEREIGN_TOTAL_MATURITY:
            maturity_total[key] += _amount(row)
        else:
            maturity_parts[key] += _amount(row)
    if not maturity_total:
        raise ValueError(f"No sovereign rows (Item {SOVEREIGN_ITEM}) for period {period}")
    breaks = [
        {"lei_code": lei, "country_code": country,
         "maturity_total": round(total, 4),
         "sum_of_maturity_buckets": round(maturity_parts.get((lei, country), 0.0), 4)}
        for (lei, country), total in sorted(maturity_total.items())
        if abs(total - maturity_parts.get((lei, country), 0.0)) > TOLERANCE
    ]
    per_bank: dict[str, float] = defaultdict(float)
    for (lei, _country), total in maturity_total.items():
        per_bank[lei] += total
    totals: dict[str, float] = defaultdict(float)
    counts: dict[str, int] = defaultdict(int)
    for lei, amount in per_bank.items():
        totals[bank_nsa[lei]] += amount
        counts[bank_nsa[lei]] += 1
    table = [
        {"nsa": nsa, "bank_count": counts[nsa],
         "sovereign_direct_exposure_amount_as_reported": round(totals[nsa], 4)}
        for nsa in sorted(totals)
    ]
    bank_total = round(sum(per_bank.values()), 4)
    report_total = round(sum(totals.values()), 4)
    control = {
        "control_id": "REC-EBA-SOV-001",
        "source_file": "tr_sov.csv",
        "item": SOVEREIGN_ITEM,
        "period": period,
        "maturity_total_code": SOVEREIGN_TOTAL_MATURITY,
        "bank_count": len(per_bank),
        "nsa_count": len(table),
        "bank_country_cells_checked": len(maturity_total),
        "maturity_reconciliation_breaks": breaks,
        "source_total_amount_as_reported": bank_total,
        "report_total_amount_as_reported": report_total,
        "variance_amount_as_reported": round(report_total - bank_total, 4),
    }
    control["status"] = (
        "PASS"
        if not breaks and abs(control["variance_amount_as_reported"]) <= TOLERANCE
        else "FAIL"
    )
    return table, control

def build_manifest(public_dir: Path) -> dict:
    files = []
    for name in EBA_FILES:
        path = public_dir / name
        if not path.is_file():
            raise FileNotFoundError(f"EBA source file does not exist: {path}")
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        rows = 0
        periods: set[str] = set()
        banks: set[str] = set()
        columns: list[str] = []
        with path.open(newline="", encoding="utf-8-sig") as handle:
            reader = csv.DictReader(handle)
            columns = [(c or "").strip().strip('"') for c in (reader.fieldnames or [])]
            for row in reader:
                cleaned = _clean(row)
                rows += 1
                if cleaned.get("Period"):
                    periods.add(cleaned["Period"])
                if cleaned.get("LEI_Code"):
                    banks.add(cleaned["LEI_Code"])
        files.append({
            "file_name": name,
            "byte_size": path.stat().st_size,
            "sha256": digest.hexdigest(),
            "row_count_excluding_header": rows,
            "columns": columns,
            "periods": sorted(periods),
            "bank_count": len(banks),
            "file_modified_at_utc": datetime.fromtimestamp(
                path.stat().st_mtime, tz=timezone.utc
            ).isoformat(),
            "stored_in_git": False,
        })
    return {
        "source_name": SOURCE_NAME,
        "source_url": SOURCE_URL,
        "classification": "PUBLIC SUPERVISORY DISCLOSURE - RAW FILES NOT STORED IN GIT",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "amount_unit": "As reported by EBA; unit not asserted",
        "files": files,
    }

def _write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

def _write_manifest(manifest_path: Path, manifest: dict) -> bool:
    """Write the manifest only when its content, excluding the generation
    timestamp, has changed. Returns True when the file was written.

    This keeps re-runs with unchanged source files idempotent: the manifest
    stays byte-identical and the working tree stays clean, so a modified
    manifest in Git always means a source file really changed.
    """
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    if manifest_path.is_file():
        try:
            existing = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            existing = None
        if isinstance(existing, dict):
            comparable_existing = {
                k: v for k, v in existing.items() if k != "generated_at_utc"
            }
            comparable_new = {
                k: v for k, v in manifest.items() if k != "generated_at_utc"
            }
            if comparable_existing == comparable_new:
                return False
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return True

def run_eba_enrichment(
    public_dir: Path = Path("data/public"),
    output_dir: Path = Path("data/derived"),
    manifest_path: Path = Path("data/public_manifest.json"),
    period: str = "202506",
) -> dict:
    manifest = build_manifest(public_dir)
    _write_manifest(manifest_path, manifest)

    own_table, own_control = own_funds_by_nsa(public_dir, period)
    sov_table, sov_control = sovereign_by_nsa(public_dir, period)
    _write_csv(output_dir / f"own_funds_by_nsa_{period}.csv", own_table)
    _write_csv(output_dir / f"sovereign_by_nsa_{period}.csv", sov_table)

    publication_status = (
        "READY"
        if own_control["status"] == "PASS" and sov_control["status"] == "PASS"
        else "BLOCKED"
    )
    summary = {
        "project": "RiskDataHub",
        "dataset": "EBA EU-wide Transparency Exercise",
        "data_classification": "PUBLIC SUPERVISORY DISCLOSURE - REPORTED SEPARATELY FROM SYNTHETIC DATA",
        "period": period,
        "amount_unit": "As reported by EBA; unit not asserted",
        "manifest": str(manifest_path),
        "derived_tables": [
            str(output_dir / f"own_funds_by_nsa_{period}.csv"),
            str(output_dir / f"sovereign_by_nsa_{period}.csv"),
        ],
        "reconciliation": [own_control, sov_control],
        "publication_status": publication_status,
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / f"eba_{period}_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    return summary


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

def _expected_hashes(manifest_path: Path) -> dict:
    if not manifest_path.is_file():
        return {}
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return {
        entry["file_name"]: entry["sha256"]
        for entry in manifest.get("files", [])
        if entry.get("file_name") and entry.get("sha256")
    }

def fetch_eba_files(
    public_dir: Path = Path("data/public"),
    manifest_path: Path = Path("data/public_manifest.json"),
    opener=None,
) -> list[dict]:
    """Download the three EBA Transparency Exercise CSVs into public_dir.

    Each file is downloaded to a temporary .part file and verified against
    the SHA-256 recorded in the manifest before it replaces anything.
    A hash mismatch deletes the partial download and raises, so a changed
    or corrupted source can never silently enter the pipeline. Files
    already present with a matching hash are skipped.
    """
    if opener is None:
        opener = urllib.request.urlopen
    public_dir.mkdir(parents=True, exist_ok=True)
    expected = _expected_hashes(manifest_path)
    results = []
    for name in EBA_FILES:
        destination = public_dir / name
        want = expected.get(name)
        if destination.is_file() and want and _sha256_file(destination) == want:
            results.append({"file": name, "status": "skipped_verified",
                            "sha256": want, "byte_size": destination.stat().st_size})
            continue
        url = f"{DOWNLOAD_BASE_URL}/{name}"
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        partial = public_dir / (name + ".part")
        digest = hashlib.sha256()
        size = 0
        try:
            with opener(request) as response, partial.open("wb") as handle:
                for chunk in iter(lambda: response.read(1024 * 1024), b""):
                    digest.update(chunk)
                    size += len(chunk)
                    handle.write(chunk)
        except BaseException:
            partial.unlink(missing_ok=True)
            raise
        got = digest.hexdigest()
        if want and got != want:
            partial.unlink(missing_ok=True)
            raise ValueError(
                f"SHA-256 mismatch for {name}: manifest expects {want}, "
                f"downloaded {got}. Partial file deleted; nothing overwritten."
            )
        partial.replace(destination)
        results.append({"file": name,
                        "status": "downloaded_verified" if want else "downloaded_unverified",
                        "sha256": got, "byte_size": size, "url": url})
    return results
