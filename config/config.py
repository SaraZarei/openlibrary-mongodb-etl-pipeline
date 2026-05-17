"""
config/config.py
─────────────────
Centralized configuration for the OpenLibrary MongoDB pipeline.
All settings live here — no hardcoded values in other scripts.
"""

import os
from dotenv import load_dotenv

load_dotenv()

# ── API ────────────────────────────────────────────────────────────────────────
API_BASE_URL   = "https://openlibrary.org/search.json"
SEARCH_QUERY   = os.getenv("SEARCH_QUERY", "data engineering")
API_URL        = f"{API_BASE_URL}?q={SEARCH_QUERY.replace(' ', '+')}"
REQUEST_LIMIT  = int(os.getenv("REQUEST_LIMIT", "100"))   # docs to fetch per call

# ── MongoDB ───────────────────────────────────────────────────────────────────
MONGO_URI       = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
DB_NAME         = os.getenv("DB_NAME",   "digital_publishing")
COLLECTION_NAME = os.getenv("COLLECTION_NAME", "books")

# ── Schema ────────────────────────────────────────────────────────────────────
# Fields considered part of the stable core schema.
# All other fields are moved to the 'extras' nested field.
CORE_FIELDS = {
    "_id",
    "author_key",
    "author_name",
    "ebook_access",
    "edition_count",
    "first_publish_year",
    "has_fulltext",
    "key",
    "language",
    "public_scan_b",
    "title",
}

# ── Logging ───────────────────────────────────────────────────────────────────
LOG_LEVEL  = os.getenv("LOG_LEVEL", "INFO")
LOG_FORMAT = "%(asctime)s  %(levelname)-8s  %(name)s  %(message)s"
