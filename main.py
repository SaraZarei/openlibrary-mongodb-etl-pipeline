"""
main.py
────────
Pipeline orchestration entry point.

Full pipeline flow:
  1. EXTRACT   — fetch book docs from Open Library API
  2. DQ CHECKS — validate schema, flatten nested fields, detect nulls/dupes
  3. TRANSFORM — move non-core fields into nested 'extras'
  4. LOAD      — insert cleaned docs into MongoDB (idempotent upsert)
  5. QUERY     — run post-load exploration and analytics queries

Run the complete pipeline:
    python main.py

Run a specific stage only:
    python main.py --stage extract
    python main.py --stage dq
    python main.py --stage load
    python main.py --stage query
"""

import argparse
import logging
import sys
from pathlib import Path

# ─── Logging setup ────────────────────────────────────────────────────────────
sys.path.insert(0, str(Path(__file__).parent))
from config.config import LOG_LEVEL, LOG_FORMAT, API_URL, REQUEST_LIMIT

logging.basicConfig(level=LOG_LEVEL, format=LOG_FORMAT)
logger = logging.getLogger("pipeline")

# ─── Module imports ───────────────────────────────────────────────────────────
from data_extraction.fetch_data              import connect_to_data
from data_transformation.transformation      import run_all_checks
from data_transformation.extras_field        import move_extra_fields_to_nested_extras
from load_into_mongodb.load_into_mongodb     import load_data_to_mongodb
from queries.queries                         import run_all_queries


# ─── Pipeline stages ─────────────────────────────────────────────────────────

def stage_extract() -> list[dict]:
    logger.info("─" * 50)
    logger.info("STAGE 1 — EXTRACT")
    logger.info("─" * 50)
    docs = connect_to_data(url=API_URL, limit=REQUEST_LIMIT)
    logger.info("Extracted %d documents from API.", len(docs))
    return docs


def stage_dq_and_transform(docs: list[dict]) -> list[dict]:
    logger.info("─" * 50)
    logger.info("STAGE 2 — PRE-LOAD DATA QUALITY CHECKS")
    logger.info("─" * 50)
    flattened = run_all_checks(docs)

    logger.info("─" * 50)
    logger.info("STAGE 3 — SCHEMA NORMALISATION (extras field)")
    logger.info("─" * 50)
    normalised = move_extra_fields_to_nested_extras(flattened)
    logger.info("Schema normalisation complete: %d documents.", len(normalised))
    return normalised


def stage_load(docs: list[dict]) -> dict:
    logger.info("─" * 50)
    logger.info("STAGE 4 — LOAD INTO MONGODB")
    logger.info("─" * 50)
    stats = load_data_to_mongodb(docs)
    logger.info(
        "Load complete → inserted: %d, modified: %d, errors: %d",
        stats["inserted"], stats["modified"], stats["errors"]
    )
    return stats


def stage_query() -> None:
    logger.info("─" * 50)
    logger.info("STAGE 5 — POST-LOAD QUERY & ANALYSIS")
    logger.info("─" * 50)
    run_all_queries()


# ─── Main ─────────────────────────────────────────────────────────────────────

def run_full_pipeline() -> None:
    """Run all five pipeline stages end-to-end."""
    logger.info("=" * 60)
    logger.info("  OPEN LIBRARY MONGODB PIPELINE — START")
    logger.info("=" * 60)

    docs       = stage_extract()
    if not docs:
        logger.error("No documents fetched — aborting pipeline.")
        sys.exit(1)

    cleaned    = stage_dq_and_transform(docs)
    stats      = stage_load(cleaned)
    stage_query()

    logger.info("=" * 60)
    logger.info("  PIPELINE COMPLETE")
    logger.info(
        "  Docs fetched: %d | inserted: %d | modified: %d | errors: %d",
        len(docs), stats["inserted"], stats["modified"], stats["errors"]
    )
    logger.info("=" * 60)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Open Library → MongoDB ETL pipeline"
    )
    parser.add_argument(
        "--stage",
        choices=["extract", "dq", "load", "query", "all"],
        default="all",
        help="Pipeline stage to run (default: all)",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()

    if args.stage == "all":
        run_full_pipeline()
    elif args.stage == "extract":
        docs = stage_extract()
        print(f"\nFetched {len(docs)} documents.")
    elif args.stage == "dq":
        docs    = stage_extract()
        cleaned = stage_dq_and_transform(docs)
        print(f"\n{len(cleaned)} documents ready after DQ checks.")
    elif args.stage == "load":
        docs    = stage_extract()
        cleaned = stage_dq_and_transform(docs)
        stage_load(cleaned)
    elif args.stage == "query":
        stage_query()
