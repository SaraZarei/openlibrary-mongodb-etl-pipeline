"""
data_transformation/transformation.py
───────────────────────────────────────
Pre-load Data Quality checks and transformations applied to raw API documents
BEFORE they are inserted into MongoDB.

Functions:
    validate_schema_structure        — schema consistency + field count analysis
    detect_and_flatten_nested_fields — flatten nested dicts with json_normalize
    detect_null_values               — count nulls per field
    detect_duplicates                — find exact duplicate documents
    find_spelling_inconsistencies    — surface unique values per field
    find_type_inconsistencies        — detect mixed types per field
    run_all_checks                   — convenience wrapper: runs all checks

All functions accept a list of dicts (API docs) and return results or
a modified list. No MongoDB connection is needed here.
"""

import json
import logging
import pprint
from collections import defaultdict
from typing import Any

from pandas import json_normalize

logger = logging.getLogger(__name__)


# ─── 1. Schema structure validation ─────────────────────────────────────────

def validate_schema_structure(docs: list[dict], limit: int = 100) -> dict[int, int]:
    """
    Analyse field-count distribution across documents.

    Args:
        docs:  List of raw document dicts.
        limit: Number of docs to sample.

    Returns:
        count_freq: {field_count → number_of_docs_with_that_count}

    Prints:
        - Set of distinct field counts found
        - Frequency table
        - Most common field count
        - Documents that deviate from the most common count (unexpected fields shown)
    """
    sample = docs[:limit]

    # Map doc index → its list of keys
    field_map: dict[int, list[str]] = {i: list(d.keys()) for i, d in enumerate(sample)}

    # Distinct counts
    distinct_counts = {len(v) for v in field_map.values()}
    print(f"\n[Schema] Distinct field counts found: {distinct_counts}")

    # Frequency table
    count_freq: dict[int, int] = {}
    for keys in field_map.values():
        n = len(keys)
        count_freq[n] = count_freq.get(n, 0) + 1

    for count, freq in sorted(count_freq.items()):
        print(f"  {freq:3d} documents with {count} fields")

    most_common = max(count_freq, key=count_freq.get)
    print(f"\n[Schema] Most common field count: {most_common} fields "
          f"({count_freq[most_common]} docs)\n")
    print("[Schema] Base (core) fields:")
    for i, doc in enumerate(sample):
        if len(doc.keys()) == most_common:
            print(" ", sorted(doc.keys()))
            break

    print("\n[Schema] Documents with unexpected field counts:")
    for i, keys in field_map.items():
        if len(keys) != most_common:
            extra = set(keys) - set(list(field_map.values())[0])
            print(f"  Doc #{i}: {len(keys)} fields | extra fields: {extra or '(fewer fields)'}")

    return count_freq


# ─── 2. Flatten nested fields ────────────────────────────────────────────────

def detect_and_flatten_nested_fields(
    docs: list[dict], limit: int = 100, preview: int = 3
) -> list[dict]:
    """
    Detect nested dict/list fields and flatten each document using
    pandas.json_normalize.

    Args:
        docs:    Raw document list.
        limit:   Max docs to process.
        preview: Number of raw docs to print for inspection.

    Returns:
        List of flattened document dicts.
    """
    print(f"\n[Flatten] Previewing {preview} raw documents:")
    for doc in docs[:preview]:
        pprint.pprint(doc)
        print("-" * 50)

    # Detect which fields are nested
    nested_seen: set[str] = set()
    for doc in docs[:limit]:
        for k, v in doc.items():
            if isinstance(v, (dict, list)):
                nested_seen.add(k)

    if nested_seen:
        print(f"\n[Flatten] Nested fields detected: {nested_seen}")
    else:
        print("\n[Flatten] No nested fields detected.")

    flattened: list[dict] = []
    for doc in docs[:limit]:
        try:
            flat = json_normalize(doc).to_dict(orient="records")[0]
            flattened.append(flat)
        except Exception as exc:
            logger.error("Failed to flatten document: %s", exc)

    print(f"[Flatten] Successfully flattened {len(flattened)} / {min(limit, len(docs))} documents.")
    return flattened


# ─── 3. Null value detection ─────────────────────────────────────────────────

def detect_null_values(docs: list[dict], limit: int = 100) -> dict[str, int]:
    """
    Count None values per field across documents.

    Returns:
        {field_name: null_count}
    """
    null_counts: dict[str, int] = defaultdict(int)

    for doc in docs[:limit]:
        for field, value in doc.items():
            if value is None:
                null_counts[field] += 1

    print("\n[Nulls] Null value counts per field:")
    if null_counts:
        for field, count in sorted(null_counts.items(), key=lambda x: -x[1]):
            print(f"  {field}: {count} null(s)")
    else:
        print("  ✅ No null values found.")

    return dict(null_counts)


# ─── 4. Duplicate detection ──────────────────────────────────────────────────

def detect_duplicates(docs: list[dict], limit: int = 100) -> list[int]:
    """
    Detect exact duplicate documents (excluding '_id') by hashing
    JSON-serialized content.

    Returns:
        List of indices of duplicate documents.
    """
    seen:       set[str]  = set()
    duplicates: list[int] = []

    for i, doc in enumerate(docs[:limit]):
        doc_no_id = {k: v for k, v in doc.items() if k != "_id"}
        try:
            doc_key = json.dumps(doc_no_id, sort_keys=True, default=str)
        except TypeError:
            doc_key = str(doc_no_id)

        if doc_key in seen:
            duplicates.append(i)
        else:
            seen.add(doc_key)

    print(f"\n[Duplicates] Found {len(duplicates)} duplicate document(s).")
    if duplicates:
        print(f"  Duplicate indices: {duplicates}")
    else:
        print("  ✅ No duplicates found.")

    return duplicates


# ─── 5. Spelling / value inconsistencies ─────────────────────────────────────

def find_spelling_inconsistencies(
    docs: list[dict], field: str, limit: int = 100
) -> dict[str, int]:
    """
    Surface all unique values in a field to help spot spelling or
    formatting inconsistencies.

    Returns:
        {value: count}
    """
    values_seen: dict[str, int] = defaultdict(int)

    for doc in docs[:limit]:
        value = doc.get(field)
        if isinstance(value, list):
            value = ", ".join(map(str, value))
        if value is not None and value != "":
            values_seen[str(value)] += 1

    print(f"\n[Spelling] Unique values in field '{field}':")
    for val, count in sorted(values_seen.items(), key=lambda x: -x[1])[:20]:
        print(f"  {val!r:60s} → {count}×")

    return dict(values_seen)


# ─── 6. Data type inconsistencies ────────────────────────────────────────────

def find_type_inconsistencies(
    docs: list[dict], field: str, limit: int = 100
) -> dict[str, int]:
    """
    Check whether a field carries consistent data types across documents.

    Returns:
        {type_name: count}
    """
    type_counts: dict[str, int] = defaultdict(int)

    for doc in docs[:limit]:
        value = doc.get(field)
        if value is not None:
            type_counts[type(value).__name__] += 1

    print(f"\n[Types] Type distribution for field '{field}':")
    for t, count in sorted(type_counts.items(), key=lambda x: -x[1]):
        mark = "✅" if len(type_counts) == 1 else "⚠️"
        print(f"  {mark} {t}: {count}×")

    return dict(type_counts)


# ─── 7. All-in-one runner ────────────────────────────────────────────────────

def run_all_checks(
    docs: list[dict],
    limit: int = 100,
    spelling_fields: list[str] | None = None,
    type_fields:     list[str] | None = None,
) -> list[dict]:
    """
    Run the complete pre-load DQ check suite and return flattened docs.

    Args:
        docs:             Raw API documents.
        limit:            Number of docs to analyse.
        spelling_fields:  Fields to check for spelling inconsistencies.
        type_fields:      Fields to check for type inconsistencies.

    Returns:
        Flattened + cleaned document list ready for extras normalisation.
    """
    spelling_fields = spelling_fields or [
        "author_key", "author_name", "ebook_access", "language", "title"
    ]
    type_fields = type_fields or [
        "author_key", "author_name", "ebook_access", "edition_count",
        "first_publish_year", "has_fulltext", "key", "language",
        "public_scan_b", "title",
    ]

    print("=" * 60)
    print("  PRE-LOAD DATA QUALITY CHECKS")
    print("=" * 60)

    validate_schema_structure(docs, limit)
    flattened = detect_and_flatten_nested_fields(docs, limit)
    detect_null_values(flattened, limit)
    detect_duplicates(flattened, limit)

    print("\n--- Spelling Inconsistency Checks ---")
    for field in spelling_fields:
        find_spelling_inconsistencies(flattened, field, limit)

    print("\n--- Data Type Inconsistency Checks ---")
    for field in type_fields:
        find_type_inconsistencies(flattened, field, limit)

    print("\n" + "=" * 60)
    print(f"  DQ CHECKS COMPLETE — {len(flattened)} documents ready")
    print("=" * 60)

    return flattened
