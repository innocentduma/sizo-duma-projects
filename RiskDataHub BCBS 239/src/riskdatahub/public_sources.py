"""Optional, no-credential public context-data fetchers."""

from __future__ import annotations

import json
import csv
import hashlib
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

USER_AGENT = "RiskDataHub-Portfolio-Demo/0.1 (public data; no personal data)"


def _get_json(url: str) -> object:
    request = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    try:
        with urlopen(request, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Public data request failed for {url}: {exc}") from exc


def fetch_world_bank_indicator(
    output_dir: Path,
    country: str = "IRL",
    indicator: str = "NY.GDP.MKTP.CD",
) -> Path:
    """Fetch a public country-level World Bank time series and write provenance."""
    query = urlencode({"format": "json", "per_page": 100})
    url = f"https://api.worldbank.org/v2/country/{quote(country)}/indicator/{quote(indicator)}?{query}"
    payload = _get_json(url)
    if not isinstance(payload, list) or len(payload) < 2 or not isinstance(payload[1], list):
        raise RuntimeError("World Bank API response did not contain the expected observations")
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / f"worldbank_{country}_{indicator.replace('.', '_')}.json"
    result = {
        "source_name": "World Bank API",
        "source_url": url,
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "country": country,
        "indicator": indicator,
        "grain": "country-year",
        "classification": "PUBLIC AGGREGATE",
        "observations": payload[1],
    }
    path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    return path


def fetch_gleif_search(output_dir: Path, legal_name: str) -> Path:
    """Fetch public GLEIF LEI search metadata; results are not customer data."""
    if not legal_name.strip():
        raise ValueError("legal_name must not be empty")
    params = urlencode({"filter[entity.legalName]": legal_name})
    url = f"https://api.gleif.org/api/v1/lei-records?{params}"
    payload = _get_json(url)
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / "gleif_search.json"
    path.write_text(
        json.dumps(
            {
                "source_name": "GLEIF API",
                "source_url": url,
                "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
                "search_term": legal_name,
                "classification": "PUBLIC ENTITY REFERENCE",
                "response": payload,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    return path


def ingest_public_csv(
    source_file: Path,
    output_dir: Path,
    source_name: str,
    source_url: str,
    publication_date: str,
) -> Path:
    """Copy a user-downloaded public CSV with source provenance and schema profile."""
    if not source_file.is_file():
        raise FileNotFoundError(f"Public source file does not exist: {source_file}")
    if not source_name.strip() or not source_url.startswith(("https://", "http://")):
        raise ValueError("Provide a source name and absolute HTTP(S) source URL")
    slug = re.sub(r"[^a-z0-9]+", "_", source_name.lower()).strip("_")
    if not slug:
        raise ValueError("source_name must contain at least one alphanumeric character")
    with source_file.open("r", newline="", encoding="utf-8-sig") as handle:
        reader = csv.reader(handle)
        try:
            columns = next(reader)
        except StopIteration as exc:
            raise ValueError("Public CSV is empty") from exc
        if not columns or any(not column.strip() for column in columns):
            raise ValueError("Public CSV header contains an empty column name")
        row_count = sum(1 for _ in reader)
    digest = hashlib.sha256(source_file.read_bytes()).hexdigest()
    output_dir.mkdir(parents=True, exist_ok=True)
    destination = output_dir / f"{slug}_{source_file.name}"
    shutil.copyfile(source_file, destination)
    manifest_path = output_dir / f"{slug}_manifest.json"
    manifest_path.write_text(
        json.dumps(
            {
                "source_name": source_name,
                "source_url": source_url,
                "publication_date": publication_date,
                "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
                "classification": "PUBLIC AGGREGATE — REVIEW SOURCE TERMS",
                "file_name": destination.name,
                "sha256": digest,
                "row_count_excluding_header": row_count,
                "columns": columns,
                "grain_and_definition_review_required": True,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    return manifest_path
