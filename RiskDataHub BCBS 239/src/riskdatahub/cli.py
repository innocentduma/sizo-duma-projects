"""Command-line entry point."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from riskdatahub.eba import fetch_eba_files, run_eba_enrichment
from riskdatahub.pipeline import run_pipeline
from riskdatahub.public_sources import (
    fetch_gleif_search,
    fetch_world_bank_indicator,
    ingest_public_csv,
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the RiskDataHub portfolio demonstration")
    subparsers = parser.add_subparsers(dest="command", required=True)
    run = subparsers.add_parser("run", help="generate data and run quality/reporting pipeline")
    run.add_argument("--exposures", type=int, default=100_000)
    run.add_argument("--counterparties", type=int, default=20_000)
    run.add_argument("--seed", type=int, default=int(os.getenv("RISKDATAHUB_SEED", "239")))
    run.add_argument("--output-dir", type=Path, default=Path(os.getenv("RISKDATAHUB_OUTPUT_DIR", "outputs")))
    run.add_argument("--no-defects", action="store_true", help="generate clean synthetic records")
    run.add_argument("--ledger-break", action="store_true",
                     help="add EUR 100,000 to the FINANCE_GL control total to prove the gate")
    public = subparsers.add_parser("fetch-public", help="fetch optional public context data")
    public.add_argument("--output-dir", type=Path, default=Path("data/public"))
    public.add_argument("--world-bank-country", default="IRL")
    public.add_argument("--world-bank-indicator", default="NY.GDP.MKTP.CD")
    public.add_argument("--gleif-search")
    public_csv = subparsers.add_parser(
        "ingest-public-csv", help="register a user-downloaded public supervisory CSV"
    )
    public_csv.add_argument("--file", type=Path, required=True)
    public_csv.add_argument("--source-name", required=True)
    public_csv.add_argument("--source-url", required=True)
    public_csv.add_argument("--publication-date", required=True)
    public_csv.add_argument("--output-dir", type=Path, default=Path("data/public"))
    eba = subparsers.add_parser(
        "eba", help="build derived EBA Transparency Exercise tables by NSA"
    )
    eba.add_argument("--period", default="202506")
    eba.add_argument("--public-dir", type=Path, default=Path("data/public"))
    eba.add_argument("--output-dir", type=Path, default=Path("data/derived"))
    eba.add_argument("--manifest", type=Path, default=Path("data/public_manifest.json"))
    eba.add_argument("--metadata", type=Path)
    fetch_eba = subparsers.add_parser(
        "fetch-eba",
        help="download EBA Transparency Exercise CSVs into data/public with SHA-256 verification",
    )
    fetch_eba.add_argument("--public-dir", type=Path, default=Path("data/public"))
    fetch_eba.add_argument("--manifest", type=Path, default=Path("data/public_manifest.json"))
    args = parser.parse_args()
    if args.command == "run":
        print(json.dumps(run_pipeline(args.output_dir, args.exposures, args.counterparties, args.seed, not args.no_defects, ledger_break=args.ledger_break), indent=2))
    elif args.command == "fetch-public":
        paths = [
            fetch_world_bank_indicator(args.output_dir, args.world_bank_country, args.world_bank_indicator)
        ]
        if args.gleif_search:
            paths.append(fetch_gleif_search(args.output_dir, args.gleif_search))
        print("\n".join(str(path) for path in paths))
    elif args.command == "ingest-public-csv":
        print(
            ingest_public_csv(
                args.file,
                args.output_dir,
                args.source_name,
                args.source_url,
                args.publication_date,
            )
        )
    elif args.command == "fetch-eba":
        print(json.dumps(fetch_eba_files(args.public_dir, args.manifest), indent=2))
    elif args.command == "eba":
        try:
            summary = run_eba_enrichment(
                args.public_dir, args.output_dir, args.manifest, args.period, args.metadata
            )
        except FileNotFoundError as error:
            raise SystemExit(str(error)) from error
        print(json.dumps(summary, indent=2))
        if summary["publication_status"] != "READY":
            raise SystemExit(1)


if __name__ == "__main__":
    main()
