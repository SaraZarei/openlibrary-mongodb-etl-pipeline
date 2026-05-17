"""
data_transformation/extras_field.py
─────────────────────────────────────
Schema normalisation: moves non-core fields into a nested 'extras' field.

Why:
  The Open Library API returns documents with varying field counts (10–20 fields).
  Only 11 fields are consistently present (core schema). The remaining fields
  are irregular / low-frequency.

  By moving non-core fields into a single 'extras' object, every document
  in MongoDB shares the same top-level structure — making queries, indexes,
  and downstream analytics predictable.

Function:
    move_extra_fields_to_nested_extras(docs, core_fields) → list[dict]
"""

import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from config.config import CORE_FIELDS

logger = logging.getLogger(__name__)


def move_extra_fields_to_nested_extras(
    docs:        list[dict],
    core_fields: set[str] | None = None,
) -> list[dict]:
    """
    Restructure each document by separating core fields from extras.

    For each document:
      - Keep all core fields at the top level.
      - Collect all non-core fields into a nested dict under 'extras'.
      - Remove non-core fields from the top level.

    Args:
        docs:        List of flat document dicts (post-flatten).
        core_fields: Set of field names considered core schema.
                     Defaults to CORE_FIELDS from config.

    Returns:
        List of restructured documents with consistent top-level schema.
    """
    if core_fields is None:
        core_fields = CORE_FIELDS

    updated: list[dict] = []
    extra_field_counts: dict[str, int] = {}

    for doc in docs:
        extras  = {k: v for k, v in doc.items() if k not in core_fields}
        cleaned = {k: v for k, v in doc.items() if k   in core_fields}

        if extras:
            cleaned["extras"] = extras
            for k in extras:
                extra_field_counts[k] = extra_field_counts.get(k, 0) + 1

        updated.append(cleaned)

    logger.info(
        "Schema normalisation complete: %d docs processed. "
        "Non-core fields moved to 'extras': %s",
        len(updated),
        sorted(extra_field_counts.keys()),
    )

    if extra_field_counts:
        print("\n[Extras] Non-core fields moved to 'extras' (field → docs affected):")
        for field, count in sorted(extra_field_counts.items(), key=lambda x: -x[1]):
            print(f"  {field}: {count} doc(s)")
    else:
        print("\n[Extras] All documents contained only core fields — no extras created.")

    return updated
