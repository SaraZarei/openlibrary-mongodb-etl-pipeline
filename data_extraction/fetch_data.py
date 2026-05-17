"""
data_extraction/fetch_data.py
──────────────────────────────
Extraction layer: fetches book metadata from the Open Library Search API.

Function:
    connect_to_data(url, limit) → list[dict]
        Sends a GET request to the API, parses the JSON response,
        and returns the list of book documents from the 'docs' field.

Usage:
    python data_extraction/fetch_data.py
"""

import logging
import sys
from pathlib import Path

import requests

# Allow imports from the project root
sys.path.insert(0, str(Path(__file__).parent.parent))
from config.config import API_URL, REQUEST_LIMIT, LOG_FORMAT, LOG_LEVEL

logging.basicConfig(level=LOG_LEVEL, format=LOG_FORMAT)
logger = logging.getLogger(__name__)


def connect_to_data(url: str = API_URL, limit: int = REQUEST_LIMIT) -> list[dict]:
    """
    Fetch book documents from the Open Library Search API.

    Args:
        url:   Full API URL including query string.
        limit: Maximum number of documents to return.

    Returns:
        List of book document dictionaries.
        Returns an empty list on failure.
    """
    logger.info("Fetching data from: %s", url)

    try:
        response = requests.get(url, timeout=30)
    except requests.exceptions.RequestException as exc:
        logger.error("Network error when calling API: %s", exc)
        return []

    if response.status_code != 200:
        logger.error(
            "API returned non-200 status: %d — %s",
            response.status_code,
            response.text[:200],
        )
        return []

    data     = response.json()
    docs     = data.get("docs", [])
    total    = data.get("numFound", "unknown")
    returned = docs[:limit]

    logger.info(
        "API reported %s total results. Fetched %d documents (limit=%d).",
        total, len(returned), limit
    )
    return returned


if __name__ == "__main__":
    docs = connect_to_data()
    print(f"Fetched {len(docs)} documents.")
    if docs:
        print("Sample fields from first document:", list(docs[0].keys()))
