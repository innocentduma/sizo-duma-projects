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
three derived tables at reference period 202506, implemented by the eba CLI subcommand:

| Derived table | Source file | Item | Definition |
|---|---|---|---|
| data/derived/own_funds_by_nsa_202506.csv | tr_oth.csv | 2520101 OWN FUNDS | One row per bank, all dimension codes 0, summed by NSA |
| data/derived/sovereign_by_nsa_202506.csv | tr_sov.csv | 2520810 Direct exposures, gross carrying amount | Maturity=8 total bucket only, summed across country codes per bank, then by NSA |
| data/derived/credit_by_nsa_202506.csv | tr_cre.csv | 2520501 Original Exposure; 2520521 Exposure value; 2520531 Risk exposure amount | Portfolio=1 (STA) for 2520501/2520521; Portfolio=1 (STA) and 2 (IRB) for 2520531; all other dimension codes 0, one row per bank per item/portfolio, summed by NSA |

Controls: own funds reconciles bank-level to NSA-level totals (REC-EBA-OWN-001); sovereign
maturity totals reconcile to the sum of maturity buckets 1 to 7 for every bank-country cell
(REC-EBA-SOV-001); credit reconciles bank-level to NSA-level totals for each
measure, including the STA/IRB split (REC-EBA-CRE-001). A break sets
publication_status to BLOCKED and exits non-zero.
Credit totals at 202506 are original exposure 13231600.2369, exposure value
11567577.8529, and risk exposure amount 7875493.6455 EUR million
(STA 3891192.4462, IRB 3984301.1993); variance -0.0001 from NSA rounding,
within 0.01 tolerance.
data/public_manifest.json records byte size, SHA-256, row count, columns, periods and bank
counts for tr_cre.csv, tr_sov.csv and tr_oth.csv; documentation downloads are also recorded
with byte size and SHA-256. Raw files stay outside Git.

For TE2025 Full_database 883401, `TR_Metadata.xlsx` (2,782,361 bytes,
SHA-256 `8110aea2ed614bc86cb5e00058787e8fe2b5e1ce816a5ec1f9346647668eb5df`)
contains the 360-row Country sheet with Country, Label and ISO_code columns.
The runtime decodes numeric sovereign Country values from that sheet and blocks publication
when any code is undecoded. The published mappings include `0` → “Total / No breakdown” /
`00`, `1` → Austria / `AT`, `10` → Germany / `DE`, `43` → United States / `US`, and `903` →
“Other Countries x28”. NSA is already an ISO country code. `SDD.xlsx` is 58,751 bytes
(SHA-256 `8b7fdf40bacb79d0bd51564c4cc157f68261a2290a209db18df9fa8eb6ee66cb`).
`CSV_and_Tools_guide_Transparency_2025.pdf` is 1,110,181 bytes
(SHA-256 `bee4de9c8621b941d2ea48d921ae2f0c18c2e3806798cb26aa5218d8c498393d`).
The guide, page 1, states: “Detailed data for 119 banks from 25 countries.”
Its Amount definition describes only the value the variable assumes and gives no unit.

The EUR-million unit is supported by the EBA individual-results PDF for Eurobank
(LEI `JEUVK5RWVJEN8W0C9M24`):
[individual results PDF](https://eba.europa.eu/assets/TE2025/Banks_individuals_results/883401/GR_JEUVK5RWVJEN8W0C9M24_TR_2025.pdf).
The Capital template header reads “(mln EUR, %)” and OWN FUNDS for 202506 is displayed as
10,132. In `tr_oth.csv`, the same LEI, period and item 2520101 has Amount 10132.42478735.
This confirms CSV amounts are unrounded EUR millions. Sovereign and credit
template amounts are also in mln EUR.

The “Other banks” sheet in `TR_Metadata.xlsx`, titled “List of banks included in the aggregate
All Other banks”, defines the `XXXXXXXXXXXXXXXXXXXX` / `OT` row as banks not in the named 119;
it is included in the totals as a separate aggregate. Therefore results report 119 named banks
and one aggregate row, not 120 named banks. NSA is already an ISO country code. The 25 country
count excludes `OT`, which is labelled “OT (All Other banks)” in derived tables. Numeric
sovereign Country values are decoded through the metadata Country sheet, not inferred from
general knowledge. Credit totals above use only the all-dimension-0 rows;
credit exposure-class aggregates and NPE ratios remain out of scope until
their class hierarchy is documented. Public EBA aggregates are intentionally not blended with the fictional exposure rows.

## BCBS and regulatory references

- [BCBS 239, Principles for effective risk data aggregation and risk reporting](https://www.bis.org/publ/bcbs239.htm)
- [Basel III framework](https://www.bis.org/bcbs/basel3.htm)
- [ECB AnaCredit overview](https://www.ecb.europa.eu/stats/money_credit_loans/anacredit/html/index.en.html)
- [PRA regulatory reporting](https://www.bankofengland.co.uk/prudential-regulation/regulatory-reporting)

This project summarises requirements for learning purposes; it is not legal or regulatory advice.
