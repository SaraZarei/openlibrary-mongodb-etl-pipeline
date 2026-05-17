# OpenLibrary Book Data Pipeline — MongoDB ETL

### Python · MongoDB · REST API · Pre-load DQ · Post-load Analytics

A complete **end-to-end data engineering pipeline** that extracts book metadata from the [Open Library Search API](https://openlibrary.org/developers/api), applies pre-load data quality checks and schema transformations, loads clean documents into **MongoDB**, and runs post-load analytical queries — all orchestrated from a single `main.py`.

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                  STAGE 1 — EXTRACT                              │
│         Open Library Search API  (REST → JSON)                  │
│         Query: "data engineering" → 100 book documents          │
└──────────────────────────┬──────────────────────────────────────┘
                           │  fetch_data.py
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│              STAGE 2 — PRE-LOAD DATA QUALITY CHECKS             │
│  ✔ Schema consistency (field count distribution)                 │
│  ✔ Nested field detection + flattening (json_normalize)         │
│  ✔ Null value counting per field                                │
│  ✔ Duplicate document detection                                 │
│  ✔ Spelling / format inconsistency scan                         │
│  ✔ Data type inconsistency scan                                 │
└──────────────────────────┬──────────────────────────────────────┘
                           │  transformation.py
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│              STAGE 3 — SCHEMA NORMALISATION                     │
│  Core fields kept at top level (11 consistent fields)           │
│  Non-core / irregular fields moved to nested 'extras' object    │
└──────────────────────────┬──────────────────────────────────────┘
                           │  extras_field.py
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│              STAGE 4 — LOAD INTO MONGODB                        │
│  Idempotent upsert (key field) — safe to re-run                 │
│  Batch BulkWrite for performance                                │
│  Indexes on: key, first_publish_year, language                  │
└──────────────────────────┬──────────────────────────────────────┘
                           │  load_into_mongodb.py
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│              STAGE 5 — POST-LOAD QUERY & ANALYSIS               │
│  Data inspection · Filtering · Counting · Aggregation pipelines │
│  Schema health report (field coverage %)                        │
└─────────────────────────────────────────────────────────────────┘
                           queries.py
```

---

## Project Roadmap

```mermaid
flowchart TD
    A["Stage 1 — Extract"] --> B["Stage 2 — Pre-load DQ Checks"]
    B --> C["Stage 3 — Schema Normalisation"]
    C --> D["Stage 4 — Load into MongoDB"]
    D --> E["Stage 5 — Post-load Query & Analysis"]

    subgraph Extract
        A1["Open Library REST API"]
        A2["Query: data engineering"]
        A3["100 raw JSON documents"]
    end

    subgraph DQ["Pre-load DQ Checks"]
        B1["Schema consistency"]
        B2["Nested field detection + flatten"]
        B3["Null value counts"]
        B4["Duplicate detection"]
        B5["Spelling inconsistencies"]
        B6["Type inconsistencies"]
    end

    subgraph Norm["Schema Normalisation"]
        C1["Identify 11 core fields"]
        C2["Move extras to nested object"]
        C3["Consistent top-level schema"]
    end

    subgraph Load
        D1["Idempotent upsert (key field)"]
        D2["Batch BulkWrite"]
        D3["Index creation"]
    end

    subgraph Query["Post-load Analysis"]
        E1["Data inspection & sampling"]
        E2["Filtering by year, language, access"]
        E3["Counting & distinct values"]
        E4["Aggregation pipelines"]
        E5["Schema health report"]
    end

    A --> A1 & A2 & A3
    B --> B1 & B2 & B3 & B4 & B5 & B6
    C --> C1 & C2 & C3
    D --> D1 & D2 & D3
    E --> E1 & E2 & E3 & E4 & E5
```

---

## Repository Structure

```
openlibrary-mongodb-etl-pipeline/
│
├── data_extraction/
│   └── fetch_data.py               # Stage 1: REST API call → list of dicts
│
├── data_transformation/
│   ├── transformation.py           # Stage 2: DQ checks + flatten (pre-load)
│   └── extras_field.py             # Stage 3: schema normalisation
│
├── load_into_mongodb/
│   └── load_into_mongodb.py        # Stage 4: idempotent upsert + indexes
│
├── queries/
│   └── queries.py                  # Stage 5: post-load queries & aggregations
│
├── config/
│   └── config.py                   # Centralized config (API URL, DB name, …)
│
├── images/
│   ├── outcome.png                 # Type consistency analysis output
│   └── outcome_post_load.png       # Post-load analysis output
│
├── .github/workflows/ci.yml        # CI: lint → smoke test with real MongoDB
├── docker-compose.yml              # Local MongoDB 7 + Mongo Express UI
├── main.py                         # Orchestration entry point
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

---

## Tech Stack

| Layer | Technology |
|---|---|
| Language | **Python 3.11** |
| Database | **MongoDB 7** |
| API | **Open Library Search API** (REST/JSON) |
| Data flattening | **pandas** `json_normalize` |
| DB driver | **pymongo** (MongoClient, BulkWrite, UpdateOne) |
| Config | **python-dotenv** |
| Local dev | **Docker Compose** (MongoDB + Mongo Express) |
| CI/CD | **GitHub Actions** (lint + live pipeline smoke test) |

---

## Getting Started

### Option A — Docker MongoDB (recommended)

```bash
# 1. Clone
git clone https://github.com/SaraZarei/openlibrary-mongodb-etl-pipeline.git
cd openlibrary-mongodb-etl-pipeline

# 2. Start MongoDB
docker compose up -d
# MongoDB available at mongodb://localhost:27017

# 3. Optional: Mongo Express UI at http://localhost:8081
docker compose --profile ui up -d
```

### Option B — Local MongoDB

Install MongoDB Community Edition and start it:
```bash
mongod --dbpath /data/db
```

### Install Python dependencies

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env       # optional: edit SEARCH_QUERY, REQUEST_LIMIT etc.
```

---

## Running the Pipeline

### Full pipeline (all 5 stages)

```bash
python main.py
```

### Individual stages

```bash
python main.py --stage extract   # Stage 1 only — fetch from API
python main.py --stage dq        # Stages 1-2 — fetch + DQ checks
python main.py --stage load      # Stages 1-3-4 — fetch + transform + load
python main.py --stage query     # Stage 5 only — queries (data must be loaded)
```

---

## Data Quality Checks (Pre-load)

All checks run on the raw API response **before any data enters MongoDB**.

| Check | Function | What it finds |
|---|---|---|
| Schema consistency | `validate_schema_structure` | Field count distribution; deviating documents |
| Nested field detection | `detect_and_flatten_nested_fields` | Dicts/lists as values; flattens with `json_normalize` |
| Null values | `detect_null_values` | Null count per field across all docs |
| Duplicates | `detect_duplicates` | Exact duplicate documents (by content, ignoring `_id`) |
| Spelling inconsistencies | `find_spelling_inconsistencies` | All unique values per field + frequency |
| Type inconsistencies | `find_type_inconsistencies` | Mixed types per field (e.g. `str` vs `list`) |

### Real findings from 100 documents

**Schema drift detected:**
- 61 docs had 11 fields (core schema)
- 25 docs had 13 fields; 4 docs had 17; 1 doc had 20
- Extra fields varied: `cover_i`, `ia`, `lending_edition_s`, `id_librivox`, etc.

**Nested fields found:** `author_name`, `author_key`, `language` were stored as lists — flattened before load.

**Type inconsistencies found:**

![Type consistency analysis](./images/outcome.png)

---

## Schema Normalisation

After flattening, the 11 **core fields** are kept at the document top level:

```
_id · author_key · author_name · ebook_access · edition_count
first_publish_year · has_fulltext · key · language · public_scan_b · title
```

All remaining irregular/low-frequency fields are moved into a single nested `extras` object:

```json
{
  "title": "Fundamentals of Data Engineering",
  "author_name": ["Joe Reis", "Matt Housley"],
  "first_publish_year": 2022,
  "ebook_access": "borrowable",
  ...
  "extras": {
    "cover_i": 12345678,
    "ia": ["fundsofdata0000reis"],
    "lending_edition_s": "OL35689M"
  }
}
```

**Why:** Every document then shares an identical top-level schema — predictable queries, stable indexes, easy export to flat formats like CSV or BigQuery.

---

## Post-load Queries

The `queries.py` module answers analytical questions using MongoDB operators:

| Category | Example question | Operator used |
|---|---|---|
| Inspection | What does the first document look like? | `find_one()` |
| Filtering | Books published after 2015? | `$gt` |
| Filtering | Books with multiple authors? | `author_name.1: $exists` |
| Counting | How many borrowable ebooks? | `count_documents` |
| Distinct | What languages are covered? | `distinct` |
| Aggregation | Books per language? | `$unwind + $group` |
| Aggregation | Average editions per access type? | `$group + $avg` |
| Aggregation | Books by decade? | `$floor + $divide + $group` |
| Health | Field coverage % across all docs? | `$exists + $ne null` |

---

## CI/CD

GitHub Actions (`.github/workflows/ci.yml`) runs on every push:

1. **Lint** — `ruff` + `black --check`
2. **Pipeline smoke test** — starts a real MongoDB 7 service, runs `python main.py --stage all`, then asserts documents were actually loaded

---

## Future Enhancements

- **Batch pagination** — fetch all pages from the API, not just first 100
- **Multiple search topics** — machine learning, data science, etc.
- **Incremental loading** — track last fetch timestamp; load only new books
- **Automated DQ report** — export DQ results to CSV or JSON after each run
- **Export layer** — dump clean collection to CSV / Parquet for use in BigQuery or Redshift
- **Dashboard** — connect Metabase or Mongo Charts to the collection

---

## Author

**Sara Zarei** — Data Analytics Engineer  
Munich, Germany
