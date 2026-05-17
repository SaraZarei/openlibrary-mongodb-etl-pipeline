"""
queries/queries.py
───────────────────
Post-load MongoDB query and exploration layer.

Demonstrates analytical queries on the loaded book collection:
  1. Data Inspection & Sampling
  2. Filtering Documents
  3. Counting & Distinct Values
  4. Aggregation & Grouping

This layer runs AFTER data is in MongoDB and answers real business questions.

Usage:
    python queries/queries.py
    # Or call run_all_queries() from main.py
"""

import logging
import pprint
import sys
from pathlib import Path

from pymongo import MongoClient
from pymongo.errors import ConnectionFailure

sys.path.insert(0, str(Path(__file__).parent.parent))
from config.config import MONGO_URI, DB_NAME, COLLECTION_NAME

logger = logging.getLogger(__name__)


def get_collection(mongo_uri: str = MONGO_URI, db_name: str = DB_NAME,
                   collection_name: str = COLLECTION_NAME):
    """Return a MongoDB collection handle."""
    try:
        client = MongoClient(mongo_uri, serverSelectionTimeoutMS=5000)
        client.admin.command("ping")
        return client[db_name][collection_name]
    except ConnectionFailure as exc:
        logger.error("Cannot connect to MongoDB: %s", exc)
        raise


def section(title: str) -> None:
    print(f"\n{'─'*60}")
    print(f"  {title}")
    print(f"{'─'*60}")


# ─── 1. Data Inspection & Sampling ───────────────────────────────────────────

def inspect_sample_documents(collection, n: int = 3) -> None:
    """Print a sample of documents for quick structural inspection."""
    section("1. DATA INSPECTION & SAMPLING")

    print("\n[1a] First document in collection:")
    first = collection.find_one()
    pprint.pprint(first)

    print(f"\n[1b] Field names in first document ({len(first.keys())} fields):")
    print(sorted(first.keys()))

    print(f"\n[1c] First {n} documents (title + year):")
    for doc in collection.find({}, {"title": 1, "first_publish_year": 1, "_id": 0}).limit(n):
        print(f"  {doc.get('first_publish_year', 'N/A')} — {doc.get('title', 'N/A')}")


# ─── 2. Filtering Documents ──────────────────────────────────────────────────

def filter_documents(collection) -> None:
    """Run filter-based queries on the collection."""
    section("2. FILTERING DOCUMENTS")

    # Books published after 2015
    recent = list(
        collection.find(
            {"first_publish_year": {"$gt": 2015}},
            {"title": 1, "first_publish_year": 1, "_id": 0}
        ).limit(5)
    )
    print(f"\n[2a] Books published after 2015 (showing up to 5):")
    for r in recent:
        print(f"  {r.get('first_publish_year')} — {r.get('title')}")

    # Books with more than one author
    multi_author = list(
        collection.find(
            {"author_name.1": {"$exists": True}},
            {"title": 1, "author_name": 1, "_id": 0}
        ).limit(5)
    )
    print(f"\n[2b] Books with multiple authors (showing up to 5):")
    for m in multi_author:
        print(f"  {m.get('title')} — {m.get('author_name')}")

    # Books with ebook_access = 'borrowable'
    borrowable = collection.count_documents({"ebook_access": "borrowable"})
    print(f"\n[2c] Books available as borrowable ebooks: {borrowable}")

    # Books with edition_count > 5
    many_editions = list(
        collection.find(
            {"edition_count": {"$gt": 5}},
            {"title": 1, "edition_count": 1, "_id": 0}
        ).sort("edition_count", -1).limit(5)
    )
    print(f"\n[2d] Top 5 books by edition count (> 5 editions):")
    for e in many_editions:
        print(f"  {e.get('edition_count'):3d} editions — {e.get('title')}")


# ─── 3. Counting & Distinct Values ───────────────────────────────────────────

def count_and_distinct(collection) -> None:
    """Count documents and explore distinct field values."""
    section("3. COUNTING & DISTINCT VALUES")

    total = collection.count_documents({})
    print(f"\n[3a] Total documents in collection: {total}")

    # Distinct ebook_access values
    ebook_vals = collection.distinct("ebook_access")
    print(f"\n[3b] Distinct 'ebook_access' values: {ebook_vals}")

    # Distinct language values (top 15)
    lang_vals = collection.distinct("language")
    print(f"\n[3c] Distinct 'language' values ({len(lang_vals)} total):")
    print("  ", lang_vals[:15], "...")

    # Count with public_scan_b = True
    public_scan = collection.count_documents({"public_scan_b": True})
    print(f"\n[3d] Books with public scan available: {public_scan}")

    # Count with has_fulltext = True
    fulltext = collection.count_documents({"has_fulltext": True})
    print(f"\n[3e] Books with full text: {fulltext}")


# ─── 4. Aggregation & Grouping ───────────────────────────────────────────────

def aggregate_and_group(collection) -> None:
    """Run aggregation pipelines for analytics."""
    section("4. AGGREGATION & GROUPING")

    # Books per ebook_access category
    print("\n[4a] Books per ebook_access category:")
    pipeline_ebook = [
        {"$group": {"_id": "$ebook_access", "count": {"$sum": 1}}},
        {"$sort": {"count": -1}},
    ]
    for r in collection.aggregate(pipeline_ebook):
        print(f"  {r['_id']:20s}: {r['count']}")

    # Books per publish year (top 10 years)
    print("\n[4b] Books per publish year (top 10):")
    pipeline_year = [
        {"$match": {"first_publish_year": {"$exists": True, "$ne": None}}},
        {"$group": {"_id": "$first_publish_year", "count": {"$sum": 1}}},
        {"$sort": {"count": -1}},
        {"$limit": 10},
    ]
    for r in collection.aggregate(pipeline_year):
        print(f"  {r['_id']}: {r['count']} book(s)")

    # Books per language (unwound — each language value counted separately)
    print("\n[4c] Books per language (top 10, unwound from list):")
    pipeline_lang = [
        {"$unwind": {"path": "$language", "preserveNullAndEmptyArrays": False}},
        {"$group": {"_id": "$language", "count": {"$sum": 1}}},
        {"$sort": {"count": -1}},
        {"$limit": 10},
    ]
    for r in collection.aggregate(pipeline_lang):
        print(f"  {r['_id']:10s}: {r['count']}")

    # Average edition count per ebook_access category
    print("\n[4d] Average edition count per ebook_access category:")
    pipeline_avg = [
        {"$group": {
            "_id": "$ebook_access",
            "avg_editions": {"$avg": "$edition_count"},
            "count": {"$sum": 1}
        }},
        {"$sort": {"avg_editions": -1}},
    ]
    for r in collection.aggregate(pipeline_avg):
        print(f"  {r['_id']:20s}: avg {r['avg_editions']:.1f} editions ({r['count']} books)")

    # Decade distribution
    print("\n[4e] Books by decade:")
    pipeline_decade = [
        {"$match": {"first_publish_year": {"$exists": True, "$ne": None, "$gt": 1900}}},
        {"$project": {"decade": {"$multiply": [{"$floor": {"$divide": ["$first_publish_year", 10]}}, 10]}}},
        {"$group": {"_id": "$decade", "count": {"$sum": 1}}},
        {"$sort": {"_id": 1}},
    ]
    for r in collection.aggregate(pipeline_decade):
        print(f"  {int(r['_id'])}s: {r['count']} book(s)")


# ─── 5. Schema health report ─────────────────────────────────────────────────

def schema_health_report(collection) -> None:
    """Report field presence rate across all documents."""
    section("5. POST-LOAD SCHEMA HEALTH REPORT")

    total   = collection.count_documents({})
    fields  = [
        "author_key", "author_name", "ebook_access", "edition_count",
        "first_publish_year", "has_fulltext", "key", "language",
        "public_scan_b", "title", "extras"
    ]
    print(f"\n  Total documents: {total}\n")
    print(f"  {'Field':<25} {'Present':>8}  {'Coverage':>10}")
    print(f"  {'─'*25} {'─'*8}  {'─'*10}")
    for field in fields:
        count    = collection.count_documents({field: {"$exists": True, "$ne": None}})
        coverage = count / total * 100 if total > 0 else 0
        mark     = "✅" if coverage == 100 else ("⚠️" if coverage >= 90 else "❌")
        print(f"  {field:<25} {count:>8}   {coverage:>8.1f}%  {mark}")


# ─── Run all ──────────────────────────────────────────────────────────────────

def run_all_queries(
    mongo_uri:       str = MONGO_URI,
    db_name:         str = DB_NAME,
    collection_name: str = COLLECTION_NAME,
) -> None:
    """Run the complete post-load query suite."""
    print("\n" + "=" * 60)
    print("  POST-LOAD QUERY & ANALYSIS LAYER")
    print("=" * 60)

    collection = get_collection(mongo_uri, db_name, collection_name)

    inspect_sample_documents(collection)
    filter_documents(collection)
    count_and_distinct(collection)
    aggregate_and_group(collection)
    schema_health_report(collection)

    print("\n" + "=" * 60)
    print("  QUERY LAYER COMPLETE")
    print("=" * 60)


if __name__ == "__main__":
    logging.basicConfig(level="INFO", format="%(asctime)s %(levelname)s %(message)s")
    run_all_queries()
