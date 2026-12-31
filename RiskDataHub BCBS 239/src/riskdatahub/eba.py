"""EBA Transparency Exercise enrichment.

Source-backed definitions for the EBA Transparency Exercise, period 202506:
- Reference period 202506, the latest period common to all three files.
- Own funds: tr_oth.csv Item 2520101, all dimension codes 0, one row per bank.
- Sovereign direct exposure: tr_sov.csv Item 2520810, Maturity 8 only
  (proven total bucket), summed across country codes per bank, then by NSA.
- Credit exposure: tr_cre.csv Items 2520501 (Original Exposure), 2520521
  (Exposure value), Portfolio 1 only, and 2520531 (Risk exposure amount),
  Portfolio 1 (STA) and 2 (IRB); all other dimension codes 0, one row
  per bank per item/portfolio, summed by NSA.
- Amounts are EUR million, supported by the TE2025 CSV and template documentation.
  The Eurobank individual-results capital PDF reports OWN FUNDS 202506 as
  10,132 mln EUR; the same bank, item and period in tr_oth.csv is
  10132.42478735 EUR million.
- `TR_Metadata.xlsx` provides sovereign Country labels and ISO codes. The Country
  sheet must be present and every included Country code must decode before READY.
- The `XXXXXXXXXXXXXXXXXXXX` / NSA `OT` row is EBA's "All Other banks"
  aggregate, in addition to the 119 named banks.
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
CREDIT_ITEMS = {
    "2520501": ("original_exposure_eur_million", {"1"}),
    "2520521": ("exposure_value_eur_million", {"1"}),
    "2520531": ("risk_exposure_amount_eur_million", {"1", "2"}),
}
CREDIT_PORTFOLIO_LABELS = {"1": "STA", "2": "IRB"}
SOURCE_NAME = "EBA EU-wide Transparency Exercise"
SOURCE_URL = "https://www.eba.europa.eu/risk-analysis-and-data/eu-wide-transparency-exercise"
DOWNLOAD_BASE_URL = "https://www.eba.europa.eu/assets/TE2025/Full_database/883401"
USER_AGENT = "RiskDataHub-BCBS239/0.1 (portfolio reproducibility fetch)"
TOLERANCE = 0.01
AGGREGATE_LEI = "XXXXXXXXXXXXXXXXXXXX"
AGGREGATE_NSA = "OT"
AGGREGATE_LABEL = "All Other banks"
AMOUNT_UNIT = "EUR million"
DOCUMENTATION_FILES = {
    "TR_Metadata.xlsx": {
        "byte_size": 2782361,
        "sha256": "8110aea2ed614bc86cb5e00058787e8fe2b5e1ce816a5ec1f9346647668eb5df",
    },
    "SDD.xlsx": {
        "byte_size": 58751,
        "sha256": "8b7fdf40bacb79d0bd51564c4cc157f68261a2290a209db18df9fa8eb6ee66cb",
    },
    "CSV_and_Tools_guide_Transparency_2025.pdf": {
        "byte_size": 1110181,
        "sha256": "bee4de9c8621b941d2ea48d921ae2f0c18c2e3806798cb26aa5218d8c498393d",
    },
}
EUROBANK_EVIDENCE_URL = (
    "https://eba.europa.eu/assets/TE2025/Banks_individuals_results/883401/"
    "GR_JEUVK5RWVJEN8W0C9M24_TR_2025.pdf"
)
EUROBANK_LEI = "JEUVK5RWVJEN8W0C9M24"
EUROBANK_CSV_AMOUNT_EUR_MILLION = 10132.42478735
EUROBANK_PDF_OWN_FUNDS_EUR_MILLION = 10132
COUNTRY_METADATA_SHEET = "Country"

REQUIRED_COLUMNS = {
    "tr_oth.csv": {"LEI_Code", "NSA", "Period", "Item", "Label", "Amount"},
    "tr_sov.csv": {"LEI_Code", "NSA", "Period", "Item", "Label", "Country", "Maturity", "Amount"},
    "tr_cre.csv": {"LEI_Code", "NSA", "Period", "Item", "Label", "Portfolio",
                   "Country", "Country_rank", "Exposure", "Status",
                   "Perf_Status", "NACE_codes", "Amount"},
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

def _nsa_label(nsa: str) -> str:
    return f"OT ({AGGREGATE_LABEL})" if nsa == AGGREGATE_NSA else nsa


def _counts_by_population(per_bank: dict[str, float], bank_nsa: dict[str, str]) -> dict:
    named_banks = {lei for lei in per_bank if lei != AGGREGATE_LEI}
    aggregate_rows = {lei for lei in per_bank if lei == AGGREGATE_LEI}
    if len(aggregate_rows) > 1:
        raise ValueError("More than one All Other banks aggregate row was found")
    countries = {
        bank_nsa[lei] for lei in named_banks if bank_nsa[lei] != AGGREGATE_NSA
    }
    return {
        "named_bank_count": len(named_banks),
        "aggregate_row_count": len(aggregate_rows),
        "aggregate_label": AGGREGATE_LABEL if aggregate_rows else None,
        "country_count": len(countries),
        "aggregate_nsa_count": int(
            any(bank_nsa[lei] == AGGREGATE_NSA for lei in aggregate_rows)
        ),
    }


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
        {
            "nsa": nsa,
            "nsa_label": _nsa_label(nsa),
            "named_bank_count": counts[nsa] if nsa != AGGREGATE_NSA else 0,
            "aggregate_row_count": counts[nsa] if nsa == AGGREGATE_NSA else 0,
            "own_funds_eur_million": round(totals[nsa], 4),
        }
        for nsa in sorted(totals)
    ]
    bank_total = round(sum(per_bank.values()), 4)
    report_total = round(sum(totals.values()), 4)
    control = {
        "control_id": "REC-EBA-OWN-001",
        "source_file": "tr_oth.csv",
        "item": OWN_FUNDS_ITEM,
        "period": period,
        **_counts_by_population(per_bank, bank_nsa),
        "source_total_eur_million": bank_total,
        "report_total_eur_million": report_total,
        "variance_eur_million": round(report_total - bank_total, 4),
    }
    control["status"] = "PASS" if abs(control["variance_eur_million"]) <= TOLERANCE else "FAIL"
    return table, control


def load_country_metadata(metadata_path: Path) -> dict[str, dict[str, str]]:
    if not metadata_path.is_file():
        raise FileNotFoundError(
            f"Required EBA metadata file is missing: {metadata_path}. "
            "Run `riskdatahub fetch-eba` first."
        )
    from openpyxl import load_workbook

    workbook = load_workbook(metadata_path, read_only=True, data_only=True)
    try:
        if COUNTRY_METADATA_SHEET not in workbook.sheetnames:
            raise ValueError(
                f"EBA metadata is missing sheet {COUNTRY_METADATA_SHEET!r}: {metadata_path}"
            )
        worksheet = workbook[COUNTRY_METADATA_SHEET]
        rows = worksheet.iter_rows(values_only=True)
        headers = next(rows, None)
        if headers is None:
            raise ValueError(f"EBA metadata sheet {COUNTRY_METADATA_SHEET!r} is empty")
        columns = {str(value).strip(): index for index, value in enumerate(headers) if value is not None}
        required = {"Country", "Label", "ISO_code"}
        missing = required - set(columns)
        if missing:
            raise ValueError(
                f"EBA metadata sheet {COUNTRY_METADATA_SHEET!r} is missing columns: "
                f"{', '.join(sorted(missing))}"
            )

        def normalized_code(value) -> str:
            if isinstance(value, float) and value.is_integer():
                return str(int(value))
            if isinstance(value, int):
                return str(value)
            return str(value).strip()

        mapping = {}
        for row in rows:
            raw_code = row[columns["Country"]] if columns["Country"] < len(row) else None
            raw_label = row[columns["Label"]] if columns["Label"] < len(row) else None
            raw_iso = row[columns["ISO_code"]] if columns["ISO_code"] < len(row) else None
            if raw_code is None or raw_label is None or raw_iso is None:
                continue
            code = normalized_code(raw_code)
            label = str(raw_label).strip()
            iso_code = str(raw_iso).strip()
            if not code or code in mapping:
                raise ValueError(f"Invalid or duplicate country code in EBA metadata: {code!r}")
            mapping[code] = {"label": label, "iso_code": iso_code}
        if not mapping:
            raise ValueError(f"No country mappings found in EBA metadata: {metadata_path}")
        return mapping
    finally:
        workbook.close()


def sovereign_by_nsa(
    public_dir: Path, period: str, country_metadata: dict[str, dict[str, str]]
) -> tuple[list[dict], dict]:
    maturity_total: dict[tuple[str, str], float] = defaultdict(float)
    maturity_parts: dict[tuple[str, str], float] = defaultdict(float)
    bank_nsa: dict[str, str] = {}
    used_country_codes: set[str] = set()
    for row in _rows(public_dir / "tr_sov.csv"):
        if row["Period"] != period or row["Item"] != SOVEREIGN_ITEM:
            continue
        key = (row["LEI_Code"], row["Country"])
        used_country_codes.add(row["Country"])
        bank_nsa[row["LEI_Code"]] = row["NSA"]
        if row["Maturity"] == SOVEREIGN_TOTAL_MATURITY:
            maturity_total[key] += _amount(row)
        else:
            maturity_parts[key] += _amount(row)
    if not maturity_total:
        raise ValueError(f"No sovereign rows (Item {SOVEREIGN_ITEM}) for period {period}")
    decoded_country_codes = sorted(used_country_codes & country_metadata.keys())
    undecoded_country_codes = sorted(used_country_codes - country_metadata.keys())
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
    nsa_country_codes: dict[str, set[str]] = defaultdict(set)
    for lei, amount in per_bank.items():
        nsa = bank_nsa[lei]
        totals[nsa] += amount
        counts[nsa] += 1
        nsa_country_codes[nsa].update(
            country for bank, country in maturity_total if bank == lei
        )
    table = [
        {
            "nsa": nsa,
            "nsa_label": _nsa_label(nsa),
            "named_bank_count": counts[nsa] if nsa != AGGREGATE_NSA else 0,
            "aggregate_row_count": counts[nsa] if nsa == AGGREGATE_NSA else 0,
            "sovereign_direct_exposure_eur_million": round(totals[nsa], 4),
            "country_codes_decoded": "; ".join(
                f"{code}={country_metadata[code]['label']} "
                f"({country_metadata[code]['iso_code']})"
                if code in country_metadata else f"{code}=UNDECODED"
                for code in sorted(nsa_country_codes[nsa])
            ),
        }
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
        **_counts_by_population(per_bank, bank_nsa),
        "bank_country_cells_checked": len(maturity_total),
        "maturity_reconciliation_breaks": breaks,
        "source_total_eur_million": bank_total,
        "report_total_eur_million": report_total,
        "variance_eur_million": round(report_total - bank_total, 4),
        "country_code_decoding": {
            "decoded_count": len(decoded_country_codes),
            "undecoded_count": len(undecoded_country_codes),
            "decoded": [
                {
                    "code": code,
                    "label": country_metadata[code]["label"],
                    "iso_code": country_metadata[code]["iso_code"],
                }
                for code in decoded_country_codes
            ],
            "undecoded": undecoded_country_codes,
        },
    }
    control["status"] = (
        "PASS"
        if not breaks
        and not undecoded_country_codes
        and abs(control["variance_eur_million"]) <= TOLERANCE
        else "FAIL"
    )
    return table, control


def credit_by_nsa(public_dir: Path, period: str) -> tuple[list[dict], dict]:
    per_bank: dict[tuple[str, str], float] = {}
    bank_nsa: dict[str, str] = {}
    seen: set[tuple[str, str, str]] = set()
    for row in _rows(public_dir / "tr_cre.csv"):
        if row["Period"] != period or row["Item"] not in CREDIT_ITEMS:
            continue
        field, portfolios = CREDIT_ITEMS[row["Item"]]
        if row["Portfolio"] not in portfolios:
            continue
        dims = [row[c] for c in ("Country", "Country_rank", "Exposure", "Status", "Perf_Status", "NACE_codes")]
        if any(d != "0" for d in dims):
            raise ValueError(f"Unexpected credit dimension codes for Item {row['Item']} bank {row['LEI_Code']}: {dims}")
        key = (row["LEI_Code"], row["Item"], row["Portfolio"])
        if key in seen:
            raise ValueError(f"Duplicate credit row {key} in period {period}")
        seen.add(key)
        lei = row["LEI_Code"]
        if lei in bank_nsa and bank_nsa[lei] != row["NSA"]:
            raise ValueError(f"Inconsistent NSA for bank {lei}")
        bank_nsa[lei] = row["NSA"]
        if row["Item"] == "2520531":
            measure = "risk_exposure_amount_" + CREDIT_PORTFOLIO_LABELS[row["Portfolio"]].lower() + "_eur_million"
        else:
            measure = field
        per_bank[(lei, measure)] = _amount(row)
    if not per_bank:
        raise ValueError(f"No credit rows (Items {sorted(CREDIT_ITEMS)}) for period {period}")
    measures = ["original_exposure_eur_million", "exposure_value_eur_million", "risk_exposure_amount_sta_eur_million", "risk_exposure_amount_irb_eur_million"]
    banks = set(bank_nsa)
    missing = [(lei, m) for lei in sorted(banks) for m in measures if (lei, m) not in per_bank]
    if missing:
        raise ValueError(f"Missing credit measures for banks: {missing[:10]}")
    totals: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    counts: dict[str, int] = defaultdict(int)
    for lei in banks:
        counts[bank_nsa[lei]] += 1
    for (lei, measure), amount in per_bank.items():
        totals[bank_nsa[lei]][measure] += amount
    table = []
    for nsa in sorted(totals):
        row_out = {"nsa": nsa, "nsa_label": _nsa_label(nsa), "named_bank_count": counts[nsa] if nsa != AGGREGATE_NSA else 0, "aggregate_row_count": counts[nsa] if nsa == AGGREGATE_NSA else 0}
        for m in measures:
            row_out[m] = round(totals[nsa][m], 4)
        row_out["risk_exposure_amount_eur_million"] = round(totals[nsa]["risk_exposure_amount_sta_eur_million"] + totals[nsa]["risk_exposure_amount_irb_eur_million"], 4)
        table.append(row_out)
    measure_controls = {}
    for m in measures + ["risk_exposure_amount_eur_million"]:
        if m == "risk_exposure_amount_eur_million":
            source = round(sum(v for (lei, mm), v in per_bank.items() if mm.startswith("risk_exposure_amount_")), 4)
        else:
            source = round(sum(v for (lei, mm), v in per_bank.items() if mm == m), 4)
        report = round(sum(r[m] for r in table), 4)
        measure_controls[m] = {"source_total_eur_million": source, "report_total_eur_million": report, "variance_eur_million": round(report - source, 4)}
    population = {lei: sum(v for (l, m), v in per_bank.items() if l == lei) for lei in banks}
    first = measure_controls["original_exposure_eur_million"]
    control = {"control_id": "REC-EBA-CRE-001", "source_file": "tr_cre.csv", "items": sorted(CREDIT_ITEMS), "period": period, "portfolio_labels": CREDIT_PORTFOLIO_LABELS, **_counts_by_population(population, bank_nsa), "measures": measure_controls, "source_total_eur_million": first["source_total_eur_million"], "report_total_eur_million": first["report_total_eur_million"], "variance_eur_million": first["variance_eur_million"]}
    control["status"] = "PASS" if all(abs(c["variance_eur_million"]) <= TOLERANCE for c in measure_controls.values()) else "FAIL"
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
        aggregate_present = False
        countries: set[str] = set()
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
                    if cleaned["LEI_Code"] == AGGREGATE_LEI:
                        aggregate_present = True
                    else:
                        banks.add(cleaned["LEI_Code"])
                if cleaned.get("NSA") and cleaned["NSA"] != AGGREGATE_NSA:
                    countries.add(cleaned["NSA"])
        files.append({
            "file_name": name,
            "byte_size": path.stat().st_size,
            "sha256": digest.hexdigest(),
            "row_count_excluding_header": rows,
            "columns": columns,
            "periods": sorted(periods),
            "named_bank_count": len(banks),
            "aggregate_row_count": int(aggregate_present),
            "country_count": len(countries),
            "file_modified_at_utc": datetime.fromtimestamp(
                path.stat().st_mtime, tz=timezone.utc
            ).isoformat(),
            "stored_in_git": False,
        })
    for name, metadata in DOCUMENTATION_FILES.items():
        path = public_dir / name
        if path.is_file():
            digest = _sha256_file(path)
            if digest != metadata["sha256"]:
                raise ValueError(
                    f"SHA-256 mismatch for EBA documentation {name}: "
                    f"expected {metadata['sha256']}, found {digest}"
                )
            files.append({
                "file_name": name,
                "byte_size": path.stat().st_size,
                "sha256": digest,
                "source_url": f"{DOWNLOAD_BASE_URL}/{name}",
                "documentation": True,
                "stored_in_git": False,
            })
    return {
        "source_name": SOURCE_NAME,
        "source_url": SOURCE_URL,
        "classification": "PUBLIC SUPERVISORY DISCLOSURE - RAW FILES NOT STORED IN GIT",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "amount_unit": AMOUNT_UNIT,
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
    metadata_path: Path | None = None,
) -> dict:
    metadata_path = metadata_path or public_dir / "TR_Metadata.xlsx"
    country_metadata = load_country_metadata(metadata_path)
    manifest = build_manifest(public_dir)
    _write_manifest(manifest_path, manifest)

    own_table, own_control = own_funds_by_nsa(public_dir, period)
    sov_table, sov_control = sovereign_by_nsa(public_dir, period, country_metadata)
    cre_table, cre_control = credit_by_nsa(public_dir, period)
    _write_csv(output_dir / f"own_funds_by_nsa_{period}.csv", own_table)
    _write_csv(output_dir / f"sovereign_by_nsa_{period}.csv", sov_table)
    _write_csv(output_dir / f"credit_by_nsa_{period}.csv", cre_table)

    publication_status = (
        "READY"
        if own_control["status"] == "PASS" and sov_control["status"] == "PASS"
        and cre_control["status"] == "PASS"
        else "BLOCKED"
    )
    summary = {
        "project": "RiskDataHub",
        "dataset": "EBA EU-wide Transparency Exercise",
        "data_classification": "PUBLIC SUPERVISORY DISCLOSURE - REPORTED SEPARATELY FROM SYNTHETIC DATA",
        "period": period,
        "amount_unit": AMOUNT_UNIT,
        "evidence": {
            "source": EUROBANK_EVIDENCE_URL,
            "lei": EUROBANK_LEI,
            "period": "202506",
            "item": OWN_FUNDS_ITEM,
            "individual_results_pdf_header": "(mln EUR, %)",
            "individual_results_pdf_own_funds_eur_million": EUROBANK_PDF_OWN_FUNDS_EUR_MILLION,
            "tr_oth_csv_amount_eur_million": EUROBANK_CSV_AMOUNT_EUR_MILLION,
            "interpretation": (
                "The rounded individual-results PDF and unrounded CSV value confirm "
                "that tr_oth Amount is in EUR million."
            ),
        },
        "manifest": str(manifest_path),
        "derived_tables": [
            str(output_dir / f"own_funds_by_nsa_{period}.csv"),
            str(output_dir / f"sovereign_by_nsa_{period}.csv"),
            str(output_dir / f"credit_by_nsa_{period}.csv"),
        ],
        "reconciliation": [own_control, sov_control, cre_control],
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
    """Download EBA source CSVs and documentation with SHA-256 verification.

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
    for name in (*EBA_FILES, *DOCUMENTATION_FILES):
        destination = public_dir / name
        want = (
            DOCUMENTATION_FILES[name]["sha256"]
            if name in DOCUMENTATION_FILES
            else expected.get(name)
        )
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
            source_label = (
                f"EBA documentation {name}" if name in DOCUMENTATION_FILES else name
            )
            raise ValueError(
                f"SHA-256 mismatch for {source_label}: manifest expects {want}, "
                f"downloaded {got}. Partial file deleted; nothing overwritten."
            )
        partial.replace(destination)
        results.append({"file": name,
                        "status": "downloaded_verified" if want else "downloaded_unverified",
                        "sha256": got, "byte_size": size, "url": url})
    if manifest_path.is_file():
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            manifest = {}
    else:
        manifest = {}
    if not isinstance(manifest, dict):
        manifest = {}
    manifest_files = {
        item.get("file_name"): item
        for item in manifest.get("files", [])
        if isinstance(item, dict) and item.get("file_name")
    }
    for result in results:
        name = result["file"]
        existing = manifest_files.get(name, {})
        manifest_files[name] = {
            **existing,
            "file_name": name,
            "byte_size": result["byte_size"],
            "sha256": result["sha256"],
            "source_url": result.get("url", f"{DOWNLOAD_BASE_URL}/{name}"),
            "stored_in_git": False,
        }
    for name, metadata in DOCUMENTATION_FILES.items():
        path = public_dir / name
        manifest_files[name] = {
            "file_name": name,
            "byte_size": path.stat().st_size,
            "sha256": _sha256_file(path),
            "source_url": f"{DOWNLOAD_BASE_URL}/{name}",
            "documentation": True,
            "stored_in_git": False,
        }
    manifest["source_name"] = SOURCE_NAME
    manifest["source_url"] = SOURCE_URL
    manifest["amount_unit"] = AMOUNT_UNIT
    manifest["files"] = [
        *[
            item
            for item in manifest_files.values()
            if item.get("file_name") in EBA_FILES
        ],
        *[
            manifest_files[name]
            for name in DOCUMENTATION_FILES
            if name in manifest_files
        ],
    ]
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return results
