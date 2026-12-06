# Property Data Collector

Local Python utility for collecting authorized Indian residential listing
exports, normalizing property records, investigating data quality, and comparing
asking prices. Streamlit exposes collection, raw and standardized records,
integrity drill-downs, source comparisons, quality scores and a diagnostic map.

## Run locally

Requires Python 3.11 or 3.12. From this directory:

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q
python cli.py collect --city Delhi --locality "Sheikh Sarai" --limit 100
python cli.py evaluate --latest
python cli.py export --format excel
streamlit run app.py
```

SQLite defaults to `data/property.db`. Set `PROPERTY_DATABASE_URL` in a local
`.env` to change database. `config.yaml` holds default collection settings and
thresholds. Use `--config FILE` before a CLI subcommand to select another file.
Set `--phase`, `--source`, `--bhk` and `--property-type` repeatedly to select
multiple values. `--transaction rent` selects rentals. Configuration BHK lists
include 0 for studio or RK. Property type filters use standardized labels.
For another locality, use an empty `phases` list in your config unless you want
specific phases. No browser download is needed for imports or reports.
`playwright install chromium` is optional when developing an authorized renderer.

## Authorized inputs

The five site adapters accept local CSV and JSON. See the
[source access review](docs/source-access.md) for their current status. The
default command records access restrictions and produces a zero-record report
until you supply usable inputs.

```sh
python cli.py collect --import housing=/path/to/authorized.csv \
  --import squareyards=/path/to/authorized.json
python cli.py export --format json
python cli.py export --format csv
```

Input requires permission from the provider or rights holder. CSV uses column
headers. JSON accepts a top-level array or an object with a `records` or
`listings` array. Use one row per listing. Common columns include `listing_id`,
`url`, `title`, `city`, `locality`, `sub_locality`, `project`,
`property_type`, `transaction_type`, `bhk`, `bathrooms`, `price`, `area`,
`area_unit`, `area_definition`, `reported_ppsf`, and
`reported_area_definition`. Area definitions are carpet, built-up and
super built-up. Fields ending in `_sqft` require square feet. See the
[full import column list](collectors/base.py) and each source adapter for aliases.
Aliases are supported import conventions.
Provider export schemas may require a column mapping before import.

For a separately authorized machine-readable export endpoint, use
`--authorized-feed SOURCE=https://provider.example/export.json`. Confirm
permission for the specific endpoint and supply the published request limits.
Use `--rate-delay`, `--retries` and `--request-timeout` to configure requests.
A robots file and allowed feed path are required. HTTPS redirects, authentication
workarounds and HTML responses stop the attempt. Feed responses are not cached.

## Vasant Kunj public records

The Delhi Development Authority adapter accepts documented housing auction
schedules. This command imports the published 2026 Vasant Kunj row:

```sh
python cli.py --config config.vasant-kunj.yaml collect \
  --import dda=data/published/dda-vasant-kunj-2026-premium.csv
python cli.py export --format excel
```

The [Vasant Kunj source notes](docs/vasant-kunj.md) link the official schedules
and explain how to run the two historical batches separately.

## Interpreting reports

- A run records a shared import window. Synchronized source observations depend
  on acquiring the exports during the same window. Listing timestamps
  determine freshness independently of the import time. Naive timestamps use
  Asia/Kolkata. Missing timestamps are unknown.
- Primary comparison requires a matching city and locality, residential type,
  transaction and any selected BHK. Phase I and II values normalize to
  `phase 1` and `phase 2`. Bare Sheikh Sarai is retained in primary with
  unknown phase. Neighbouring localities and unknown geography remain visible
  in the raw and normalized tables and are excluded from primary comparisons.
  Geography uses source labels and coordinate checks. It has no polygon
  boundary dataset or independent geocoding dependency.
- Raw audit records preserve recognized source column names and values, subject
  to field allowlisting, contact redaction in free text, and removal of URL
  query strings and fragments. Do not supply exports containing sensitive data.
- Comparisons group by property type, transaction, BHK and area definition
  and show the priced and price-per-square-foot sample sizes. Reported
  and calculated rates are compared only if their area definitions agree.
  Asking prices are distinct from transaction prices. Rentals should use a
  consistent period within a run.
- Duplicate confidence uses comparable area and combinations of listing
  identity, location, project, configuration, floor, price, coordinate
  precision and description. Confirmed means repeated identity on one
  source. Other matching results are research candidates and remain separate
  rows. Cross-source percentages use the mean of the two prices as the
  denominator.
- IQR and MAD flag unusual prices within comparable primary groups without
  deleting observations. The quality leaderboard combines weighted observed
  indicators, omits unavailable measures from the weighted denominator,
  and requires the configured minimum primary sample. Scores quantify
  observable dataset quality. They do not establish market accuracy.
- The map renders point precision claims supplied by records. Repeated or
  approximate coordinates remain diagnostic. Base-map tiles require
  internet access. All evaluation and exports work locally.

Exports include an 11-sheet formatted Excel report, a ZIP of 11 CSV tables, and
one complete JSON report. Use `--run UUID` on evaluate/export to select a specific
run. Evaluation is computed on collection and `evaluate` retrieves the stored
result and settings. Source records, results, matches and historical observed
prices are stored append-only by run. SQLAlchemy isolates database access.
Production PostgreSQL/PostGIS migrations and spatial queries are future work.

## Validation

`python -m pytest -q` runs published-record integration, HTTP transport, SQLite, export and
Streamlit page tests. It does not contact the five listing websites. The initial
Sheikh Sarai access check recorded zero authorized listings from each website.
There is no empirical comparison or measured source ranking from that run.
