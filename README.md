# Weather, Traffic and Delay Dynamics at European Airports

An end-to-end, reproducible data analytics pipeline over European airport traffic, delay and weather data — built as an MSc Data Analytics project (H9APDV, National College of Ireland).

Two heterogeneous open sources are landed in databases chosen to match their shape, integrated with pandas, and served from a single PostgreSQL table to eight visualisations, an interpretable regression baseline and an interactive Streamlit dashboard. Every result in the report re-derives from code that runs top to bottom from a clean state.

---

## Why this project exists

European flight delay is almost always reported as a single network-level figure. But airlines don't schedule into "the European network" — they schedule into specific airports, and the spread between them is large. In this dataset the worst-performing airports generate close to **39 minutes** of pre-departure delay per departing flight against a network median of **12.4**. A network average conceals that entirely, and so gives no guidance on the decisions that actually depend on it.

The published statistics also arrive as static PDF reports rather than as re-runnable pipelines, and the data preparation behind them is rarely documented. This project inverts that emphasis: the extraction, storage design, cleaning and integration **are** the reported work.

### Research questions

| | Question |
|---|---|
| **RQ1** | What seasonal and weekly structures characterise European airport traffic? |
| **RQ2** | Which airports generate the most pre-departure delay per departing flight, and how is that delay distributed across airport-days? |
| **RQ3** | Is higher daily traffic associated with more delay — and does the answer change when delay is measured as a total rather than as a rate per departure? |
| **RQ4** | Can nested JSON and large flat CSV be integrated cleanly through a dual-database pipeline, and can a simple model built on the result predict daily delay? |

---

## Key findings

| Finding | Evidence |
|---|---|
| Traffic is strongly seasonal | **+46.7%** from the January 2025 trough (1.147M flights) to the July peak (1.683M) |
| Stable weekly rhythm | Friday busiest at **151.9** mean movements/airport-day; Tuesday quietest at **138.5** |
| Delay is a local, structural property | Worst airports **19–39 min** per departure vs a **12.41** network median |
| Delay is heavy-tailed | The busiest **10%** of airport-days carry **38.3%** of all recorded delay minutes (top 20% → 57.6%) |
| **Volume drives total delay, not the delay rate** | departures ↔ total delay **r = 0.78**; departures ↔ delay *per departure* **r = 0.06** |
| Weekend delay isn't a volume effect | Saturday has below-average traffic (140.5 movements) yet the week's highest delay rate (**16.31 min**) |
| Interpretable baseline | Linear regression, held-out test set: **R² = 0.542**, MAE 1,795.7 min |

The r = 0.78 / r = 0.06 contrast is the headline result. The first is substantially mechanical — more departures means more flights that *can* accumulate delay — while the second says a busier day at a given airport is not systematically a worse day per flight. A single network-level congestion coefficient reports only the first and hides the second.

---

## Architecture

```
aviationweather.gov METAR API ──requests──► metar_raw.jsonl ──pymongo──► MongoDB
                                                                        apdv_project.raw_metar
                                                                        (2,260 docs, unique index
                                                                         on icaoId + obsTime)
EUROCONTROL CSV × 4 ──────────pandas──────────────────────────psycopg2──► PostgreSQL
                                                                        raw_airport_traffic
                                                                        raw_pre_departure_delays
                                     │
                                     │  analysis reads back OUT of both databases
                                     ▼
              pandas: profile → clean → integrate → engineer features
                                     │
                                     ▼
                        PostgreSQL (aviation_dw)
                        daily_airport_performance   164,311 rows × 18 cols
                        airport_weather_summary          42 rows
                                     │
         ┌───────────────────────────┼───────────────────────────┐
         ▼                           ▼                           ▼
  8 static figures        linear-regression baseline      Streamlit dashboard
  matplotlib/seaborn            scikit-learn            reads the same SQL table
```

**Polyglot persistence** is the central design decision, and the data forced it rather than taste dictating it. The METAR payload carries a variable-length nested `clouds` array (0–4 layer objects per observation) that would require lossy flattening or an outrigger table in a relational schema; the EUROCONTROL CSVs need SQL joins and explicit NULL semantics that a document store doesn't enforce.

From the moment the raw load finishes, **the source files are never read again** — the transformation layer reads out of MongoDB and PostgreSQL.

---

## Datasets

| Dataset | Format | Records | Grain | Source |
|---|---|---|---|---|
| METAR observations, 42 airports | Semi-structured JSON (JSONL) | 2,260 | one per airport per observation | [aviationweather.gov data API](https://aviationweather.gov/data/api/) |
| Daily airport traffic 2025–26 | Structured CSV (×2) | 164,311 | one per airport per day | [EUROCONTROL Aviation Intelligence Portal](https://ansperformance.eu/data/) |
| All-causes pre-departure delay 2025–26 | Structured CSV (×2) | 163,759 | one per airport per day | EUROCONTROL Aviation Intelligence Portal |

Coverage: **333 airports across 516 consecutive days**, 1 Jan 2025 – 31 May 2026. METAR collection window: **6–9 July 2026 (~73 hours)**.

### Why METAR is genuinely semi-structured

Not merely "it's JSON" — the payload varies in shape between records:

```json
{
  "icaoId": "EIDW",
  "obsTime": 1783510200,
  "temp": 24, "dewp": 15,
  "wdir": 140, "wspd": 6,
  "visib": "6+",
  "clouds": [ { "cover": "FEW", "base": 1000 } ],
  "fltCat": "VFR"
}
```

- `clouds` is a **variable-length nested array of objects** — zero to four layers depending on conditions
- `visib` carries the **string sentinel** `"6+"` (at or above the 6-statute-mile reporting ceiling) in an otherwise numeric field; `wdir` carries `"VRB"` when the wind is variable
- Optional fields: the present-weather field appears in only **3.9%** of documents, wind gust in **1.5%**

---

## Quickstart

### Prerequisites

- Python 3.10+
- Docker and Docker Compose (for MongoDB and PostgreSQL)
- ~2 GB free disk space for the raw data

### 1 — Clone and configure

```bash
git clone <your-repo-url>
cd apdv-airport-delay
cp .env.example .env      # then edit if you want non-default credentials
```

### 2 — Start the databases

```bash
docker compose up -d
docker compose ps          # both containers should report healthy
```

This brings up MongoDB on `27017` and PostgreSQL on `5432`. Credentials are read from `.env` and are never hard-coded in the notebook.

### 3 — Install dependencies

```bash
python -m venv .venv
source .venv/bin/activate         # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 4 — Run the pipeline

```bash
jupyter lab notebooks/APDV_EndToEnd_Project.ipynb
```

Run all cells top to bottom. The notebook is **idempotent** — collections and tables are dropped and rebuilt on each run, so it can be re-executed from a clean state without accumulating duplicates.

By default the notebook loads the archived METAR snapshot from `data/raw/metar_raw.jsonl`, so it runs reproducibly offline and returns identical numbers. To collect live observations instead, set:

```python
COLLECT_LIVE = True
```

Note that live collection returns a different 48-hour window, so figures will differ from those in the report.

### 5 — Launch the dashboard

```bash
streamlit run simple_dashboard.py
```

Opens on `http://localhost:8501`. The app reads `daily_airport_performance` directly from PostgreSQL — it does not touch the notebook or any file — and caches the query so the database is hit once per session.

---

## Repository structure

```
.
├── notebooks/
│   └── APDV_EndToEnd_Project.ipynb   # full pipeline: extract → store → clean → integrate → analyse
├── data/
│   └── raw/
│       ├── airport_traffic_2025.csv
│       ├── airport_traffic_2026.csv
│       ├── all_pre_departure_delays_2025.csv
│       ├── all_pre_departure_delays_2026.csv
│       └── metar_raw.jsonl           # archived API snapshot for offline reproducibility
├── figures/                          # exported PNGs used in the report
├── simple_dashboard.py               # Streamlit dashboard over the processed table
├── docker-compose.yml                # MongoDB + PostgreSQL
├── requirements.txt
├── .env.example
└── README.md
```

---

## Pipeline stages

### 1 · Extraction

METAR observations are retrieved with `requests` against the aviationweather.gov endpoint, batched by ICAO station list, with the response status checked so an HTTP failure raises a clear error rather than silently returning malformed content. EUROCONTROL files are bulk CSV downloads read and concatenated with pandas. File loading is wrapped in exception handling for missing files and malformed JSON.

### 2 · Raw storage

**MongoDB** (`apdv_project.raw_metar`) — a **unique compound index on `(icaoId, obsTime)`**, the natural key of an observation, so a duplicate insert fails at the database layer rather than being caught later in pandas. Bulk `insert_many`, verified by `count_documents`.

**PostgreSQL** (`raw_airport_traffic`, `raw_pre_departure_delays`) — explicit DDL, loaded with `psycopg2.extras.execute_values` at a page size of 10,000. Numeric columns are declared **`DOUBLE PRECISION`, not `INTEGER`**, because the CSVs contain blank cells that must arrive as `NULL` rather than as zero.

Database interactions demonstrated: MongoDB bulk insert, document count, projected `find_one`, a `$gte` range query, and `sort().limit()`; PostgreSQL `CREATE TABLE`, bulk insert, `COUNT(*)`, full retrieval into pandas, and an analytical `GROUP BY state_name`.

### 3 · Profiling

Raw data is reloaded **from the databases** and profiled for shape, dtypes, summary statistics, missing values and duplicates. Three findings drive the cleaning design:

- `wdir` and `visib` load as `object` dtype because of the string sentinels
- Missingness is concentrated: the airport-reported IFR columns are **71.3%** blank, the delay field **72.1%** blank
- **Zero duplicates** on all three natural keys — evidence the unique index did its work

### 4 · Cleaning

| Rule | Reason |
|---|---|
| `wdir == "VRB"` → null, **speed retained** | A variable wind has no single direction, but the measured speed remains valid |
| `visib == "6+"` → `6.0` | Documented sentinel for the reporting ceiling — a stated cap, not a blind coercion |
| `clouds` array → `n_cloud_layers`, `lowest_cloud_base_ft` | Extracts the meaningful content of the nested structure without a lossy flatten |
| Epoch timestamp → datetime | Enables time-based grouping and joining |
| Drop `*_IFR_2` traffic columns | 71.3% missing; the network-manager series is complete and measures the same quantity |
| **Delay blanks kept as NULL, never zero** | See below |
| Per-airport z-score of temperature | Makes "unusual" relative to an airport's own climate, not the European average |

METAR cleans from 2,260 rows to 2,260 rows — no observation is lost.

### 5 · Integration

Three operations with different logic:

1. **Composite-key LEFT join** — traffic ⟕ delay on `(apt_icao, flt_date)`. Left rather than inner: a traffic day without a delay report is still a real day, and an inner join would have silently discarded ~72% of the traffic history and biased every seasonal statistic. Result: 164,311 rows, **45,694 carrying a delay value**.
2. **Derived metric** — `delay_per_departure`, guarded against division by zero. This normalisation is what makes a 661-departure hub comparable with a 56-departure regional airport.
3. **Grain reconciliation** — METAR is per-observation, EUROCONTROL is per-airport-day. Weather is aggregated to an airport-level profile (mean temperature, mean wind, minimum visibility, poor-conditions share) and attached by lookup join. **42 of 333 airports** match, by design.

### 6 · Processed storage

`daily_airport_performance` (164,311 rows × 18 columns) and `airport_weather_summary` (42 rows), created with explicit DDL and verified by a row-and-distinct-airport count query. This is a **denormalised analysis-ready table**, not a dimensional model — the workload is a small number of full-table aggregations rather than many selective dimension-filtered queries.

Every downstream consumer reads from this table, which makes it a genuine serving layer rather than a persisted DataFrame.

---

## Design decisions worth reading

### Blank ≠ zero

The delay column is blank in **118,065 rows** — 72.1% of it. Those blanks are kept as `NULL`.

`fillna(0)` is one line, runs clean, and makes every chart look tidy. It is also silently wrong: a blank means *"this airport did not report a figure that day"*, not *"there was no delay"*. Zeroing them would assert 118,065 delay-free days that never occurred, drag every mean downward, and materially reshuffle the airport ranking — with nothing in the code to flag it.

The cost is honesty about scope: the delay analysis covers the **reporting subset** of 45,694 airport-days across **97 of 333 airports**, which are the larger and busier ones. That is stated rather than glossed.

### Why not Spark

At roughly 330,000 CSV rows plus 2,260 documents the data fits comfortably in memory, so single-node pandas is the correct engineering choice — a cluster would add coordination overhead with no offsetting benefit. The design is nevertheless scale-aware: extraction is idempotent and incremental, writes are chunked bulk operations behind indexed natural keys, transformation functions are stateless and could be re-pointed at Dask or PySpark without redesign, the streaming source accumulates append-only, and the processed table partitions naturally by date.

### Visualisation choices

Encodings follow Cleveland & McGill — position and length on a common scale wherever magnitudes are compared, which is why the airport ranking is a sorted horizontal bar chart and not a pie chart. Colour is reserved for categorical distinction from a colour-blind-safe palette, except in the month × weekday heatmap where the task is *pattern detection* rather than precise reading. Legibility compromises (clipped histogram axis, suppressed box-plot outliers) are disclosed in captions rather than left implicit.

---

## Limitations

Stated plainly, because they bound what the results can claim:

1. **The METAR window is ~73 hours.** Weather can only enter as a static per-airport profile, never day-matched. The near-zero weather correlations (wind −0.07, poor-conditions share −0.02) reflect this design limit — **the pipeline cannot detect a weather effect, which is not evidence that none exists.**
2. **The delay field is all-causes.** Weather, staffing and ATC restrictions cannot be separated within it.
3. **72.1% of delay values are missing** and only 97 of 333 airports report, so the delay analysis describes the reporting subset.
4. **The rate normalisation amplifies small denominators**, which shapes the top of the airport ranking — read it alongside the absolute departure counts.
5. **The 2026 series ends in May**, so year-on-year comparison is partial.
6. **All associations are correlational.** No causal identification is attempted or claimed.

---

## Future work

In descending order of value:

1. **Run the METAR collector on a schedule for a full season**, so weather joins *by day* rather than by airport. This is the single change that would let the weather–delay relationship be tested rather than merely acknowledged.
2. **Add the EUROCONTROL arrival ATFM delay-by-cause dataset**, permitting delay to be attributed to weather, capacity and staffing directly.
3. **Compute the traffic–delay relationship per airport rather than pooled** — preliminary inspection suggests it is airport-specific and may be opposite-signed at different airports.
4. **Replace the linear baseline with a tree-based model using lagged features** (yesterday's delay as a predictor of today's).
5. **Orchestrate with Airflow or Prefect** once the pipeline must run on a schedule, with automated data-quality assertions so upstream schema changes fail loudly.

---

## Tech stack

| Layer | Tool | Why |
|---|---|---|
| Language | Python 3 | End-to-end coverage in one PEP8-compliant codebase |
| Document store | MongoDB · `pymongo` | Schema-variable nested JSON stored as received; unique indexes give integrity at the database layer |
| Relational store | PostgreSQL · `psycopg2` + SQLAlchemy | Fixed-schema tabular data; explicit NULL semantics; batched bulk loads |
| Wrangling | pandas · NumPy | Vectorised joins, grouped aggregation, grain reconciliation |
| Visualisation | matplotlib · seaborn | Publication-quality static figures with full control over encoding and palette |
| Modelling | scikit-learn | Standard train/test protocol and metrics for an interpretable baseline |
| Dashboard | Streamlit | Minimal-overhead interactive layer over the PostgreSQL serving table |
| Config | python-dotenv | Credentials in `.env`, never hard-coded |
| Infrastructure | Docker Compose | Both databases reproducible with one command |

---

## Data licensing and attribution

EUROCONTROL data is published as open data via the [Aviation Intelligence Portal](https://ansperformance.eu/data/); check the portal's current terms before redistribution. METAR observations are retrieved from the [NOAA Aviation Weather Center](https://aviationweather.gov/data/api/) public data API. Both are used here for non-commercial academic research.
