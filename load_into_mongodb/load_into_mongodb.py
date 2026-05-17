"""
load_into_mongodb/load_into_mongodb.py
───────────────────────────────────────
Load layer: inserts cleaned, normalised documents into MongoDB.

Features:
  - Idempotent: uses upsert on the 'key' field to avoid duplicates on re-runs
  - Batch inserts with BulkWrite for performance
  - Full error logging
  - Returns load statistics

Function:
    load_data_to_mongodb(docs, db_name, collection_name, mongo_uri) → dict
"""

import logging
import sys
from pathlib import Path

from pymongo import MongoClient, UpdateOne
from pymongo.errors import BulkWriteError, ConnectionFailure

sys.path.insert(0, str(Path(__file__).parent.parent))
from config.config import MONGO_URI, DB_NAME, COLLECTION_NAME

logger = logging.getLogger(__name__)


def load_data_to_mongodb(
    docs:            list[dict],
    db_name:         str = DB_NAME,
    collection_name: str = COLLECTION_NAME,
    mongo_uri:       str = MONGO_URI,
    batch_size:      int = 100,
) -> dict:
    """
    Load a list of cleaned documents into MongoDB using upsert operations.

    Uses the 'key' field (Open Library book key) as the upsert identifier
    so the pipeline is idempotent — re-running does not create duplicates.

    Args:
        docs:            List of cleaned, normalised document dicts.
        db_name:         Target MongoDB database name.
        collection_name: Target collection name.
        mongo_uri:       MongoDB connection URI.
        batch_size:      Number of documents per bulk write batch.

    Returns:
        dict with keys: inserted, modified, errors
    """
    if not docs:
        logger.warning("No documents to load — skipping MongoDB insert.")
        return {"inserted": 0, "modified": 0, "errors": 0}

    try:
        client     = MongoClient(mongo_uri, serverSelectionTimeoutMS=5000)
        client.admin.command("ping")          # verify connection
        db         = client[db_name]
        collection = db[collection_name]
        logger.info("Connected to MongoDB: %s / %s.%s", mongo_uri, db_name, collection_name)
    except ConnectionFailure as exc:
        logger.error("Cannot connect to MongoDB at %s: %s", mongo_uri, exc)
        return {"inserted": 0, "modified": 0, "errors": 1}

    # Build upsert operations
    operations = []
    for doc in docs:
        filter_key = {"key": doc.get("key")} if doc.get("key") else {"title": doc.get("title")}
        operations.append(
            UpdateOne(filter_key, {"$set": doc}, upsert=True)
        )

    # Execute in batches
    total_inserted = 0
    total_modified = 0
    total_errors   = 0

    for i in range(0, len(operations), batch_size):
        batch = operations[i : i + batch_size]
        try:
            result = collection.bulk_write(batch, ordered=False)
            total_inserted += result.upserted_count
            total_modified += result.modified_count
            logger.info(
                "Batch %d/%d → upserted: %d, modified: %d",
                i // batch_size + 1,
                -(-len(operations) // batch_size),
                result.upserted_count,
                result.modified_count,
            )
        except BulkWriteError as bwe:
            total_errors += len(bwe.details.get("writeErrors", []))
            logger.error("Bulk write error in batch: %s", bwe.details)

    # Create index on 'key' for fast lookups
    try:
        collection.create_index("key", unique=True, sparse=True)
        collection.create_index("first_publish_year")
        collection.create_index("language")
        logger.info("Indexes ensured on: key, first_publish_year, language")
    except Exception as exc:
        logger.warning("Index creation warning: %s", exc)

    client.close()

    stats = {"inserted": total_inserted, "modified": total_modified, "errors": total_errors}
    logger.info(
        "Load complete — inserted: %d, modified: %d, errors: %d",
        **stats
    )
    return stats
