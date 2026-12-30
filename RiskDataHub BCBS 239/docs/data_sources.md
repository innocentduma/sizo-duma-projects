# Data-source register

## Executable demo input

| Source | Type | Used now? | Handling |
|---|---|---:|---|
| RiskDataHub deterministic generator | Synthetic | Yes | Locally generated, seeded, explicitly labelled; no PII |
| EBA Transparency Exercise CSV | Public supervisory disclosure | Optional manual ingest | `ingest-public-csv` records columns, row count, SHA-256 and provenance; not joined to synthetic account-level exposures |
| World Bank API | Public macro aggregate | Optional API fetch | `fetch-public` writes country-year metadata under ignored `data/public/` |
| GLEIF API | Public entity reference | Optional API fetch | `fetch-public --gleif-search` writes search results under ignored `data/public/` |

## Approved public sources for extensions

| Source | Intended use | Important caveat |
|---|---|---|
| [EBA EU-wide Transparency Exercise](https://www.eba.europa.eu/risk-analysis-and-data/eu-wide-transparency-exercise) | Bank-level capital, asset-quality and risk indicators | Public aggregate/disclosure records; capture exercise date and definitions |
| [EBA Risk Dashboard](https://www.eba.europa.eu/risk-analysis-and-data/risk-dashboard) | EU banking risk benchmarks | Aggregated statistics, not granular account data |
| [GLEIF API](https://www.gleif.org/en/lei-data/gleif-api) | Legal-entity identifiers and relationship context | Public entity data; preserve provider timestamps and relationship type |
| [ECB Data Portal](https://data.ecb.europa.eu/) | Monetary and banking indicators | Keep frequency, unit, geography and series metadata |
| [BIS Data Portal](https://data.bis.org/) | Cross-border credit and banking context | Aggregate series; not an institution's internal books |
| [Central Bank of Ireland statistics](https://www.centralbank.ie/statistics) | Irish banking and financial context | Public aggregates; check release notes |
| [World Bank indicators](https://data.worldbank.org/) | Macro/financial development context | Country-level context, not exposure-level risk data |
| [FRED](https://fred.stlouisfed.org/) | Banking and macroeconomic time series | Check source, unit, revision and API terms |
| [FFIEC CDR](https://cdr.ffiec.gov/public/) and [FDIC BankFind](https://banks.data.fdic.gov/bankfind-suite/) | US public institution/call-report examples | US-specific; avoid implying these describe an Irish bank |
| [UCI German Credit](https://archive.ics.uci.edu/dataset/144/statlog+german+credit+data) | Small educational credit-risk examples | Historical, small and not suitable as a regulatory portfolio |
| [Lending Club on Kaggle](https://www.kaggle.com/datasets/wordsforthewise/lending-club) | Loan-performance distributions and practice | Review dataset license and Kaggle terms before redistribution |
| [Kaggle credit-card fraud](https://www.kaggle.com/datasets/mlg-ulb/creditcardfraud) | Fraud/anomaly demonstration | Anonymised features; not a bank's complete transaction dataset |

## Data sourcing policy

1. Prefer official provider APIs or official downloadable files.
2. Record source URL, retrieval time, source publication date, licence/terms, schema/version,
   geography, unit, frequency and checksum.
3. Store downloaded public files outside Git unless their redistribution terms explicitly allow
   it. Commit the ingestion instructions and metadata instead.
4. Do not use AnaCredit microdata unless authorised. Public AnaCredit documentation describes
   the reporting framework; it is not permission to access confidential records.
5. Never include customer-level PII or client data.
6. Do not combine source data at incompatible grains without explicit modelling and caveats.
7. Treat published data revisions as new snapshots; do not overwrite source history silently.

The optional EBA import records a file and manifest only. A reviewed mapping now exists for
two items at reference period 202506, implemented by the eba CLI subcommand:

| Derived table | Source file | Item | Definition |
|---|---|---|---|
| data/derived/own_funds_by_nsa_202506.csv | tr_oth.csv | 2520101 OWN FUNDS | One row per bank, all dimension codes 0, summed by NSA |
| data/derived/sovereign_by_nsa_202506.csv | tr_sov.csv | 2520810 Direct exposures, gross carrying amount | Maturity=8 total bucket only, summed across country codes per bank, then by NSA |

Controls: own funds reconciles bank-level to NSA-level totals (REC-EBA-OWN-001); sovereign
maturity totals reconcile to the sum of maturity buckets 1 to 7 for every bank-country cell
(REC-EBA-SOV-001). A break sets publication_status to BLOCKED and exits non-zero.
data/public_manifest.json records byte size, SHA-256, row count, columns, periods and bank
count for tr_cre.csv, tr_sov.csv and tr_oth.csv; the raw files stay outside Git.
Amounts are reported as published by EBA and the unit is not asserted. Numeric country codes
are summed and never labelled, because no codebook mapping has been reviewed. Credit
exposure-class aggregates and NPE ratios are out of scope until their class hierarchy is
documented. Public EBA aggregates are intentionally not blended with the fictional exposure rows.

## BCBS and regulatory references

- [BCBS 239, Principles for effective risk data aggregation and risk reporting](https://www.bis.org/publ/bcbs239.htm)
- [Basel III framework](https://www.bis.org/bcbs/basel3.htm)
- [ECB AnaCredit overview](https://www.ecb.europa.eu/stats/money_credit_loans/anacredit/html/index.en.html)
- [PRA regulatory reporting](https://www.bankofengland.co.uk/prudential-regulation/regulatory-reporting)

This project summarises requirements for learning purposes; it is not legal or regulatory advice.
