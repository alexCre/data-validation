"""Explicit column allowlists for each raw source table.

Only columns listed here are ever read out of the raw CSV exports and into
the canonical validation database. This is an allowlist, not a denylist, so
an unrecognized new column in a future export is excluded by default rather
than silently leaking through.

Columns deliberately excluded as PII: `owner_name` (farmer's name) and
`rice_specialist` (staff member's name) on the fields source. `taken_by_user_id`
/ `reviewed_by_user_id` / `reviewed_by_user_account_id` on the photos source
are excluded too since they identify individual staff accounts and are not
needed by C1-C9.
"""

FIELDS_ALLOWED_COLUMNS = [
    "field_id",
    "participant_id",
    "unique_name",
    "group_id",
    "geojson",
    "tenurial_status",
    "field_area_self_reported_sqm",
    "field_area_from_geojson_sqm",
    "region_id",
    "area_id",
    "is_validated",
    "physical_field_id",
    "irrisystem",
    "ia",
    "tsag",
    "is_deleted",
]

DIARIES_ALLOWED_COLUMNS = [
    "field_diary_id",
    "field_id",
    "planting_date",
    "straw_management_date",
    "harvest_date",
    "crop",
]

PHOTOS_ALLOWED_COLUMNS = [
    "photo_id",
    "field_id",
    "season_id",
    "date_time",
    "category",
    "status",
    "latitude",
    "longitude",
    "is_deleted",
]

FERTILIZER_ALLOWED_COLUMNS = [
    "field_fertilizer_application_id",
    "field_id",
    "fertilizer_type_id",
    "applied_date",
    "applied_amount_kg",
]


# --- Raw-export scrubbing (used by scripts/scrub_pii.py and tests/test_pii_values.py)
# The allowlists above protect the database. The raw CSVs are also committed to
# git, so they must be scrubbed BEFORE they are added to data/<region>/csv/.

# Columns that must never appear in a raw export that is committed.
RAW_PII_COLUMNS = {
    "owner_name",
    "rice_specialist",
    "taken_by_user_id",
    "reviewed_by_user_id",
    "reviewed_by_user_account_id",
}

REDACTED = "REDACTED"

# `unique_name` is a plot code (always contains a digit) but is free text in the
# source system, so staff sometimes type a farmer's name into it. Any value with
# no digit is treated as a possible personal name unless it was reviewed and is
# listed here as a plot label.
REVIEWED_NON_NAMES = {
    REDACTED,
    "UNIDENTIFIED LOT. NO. PA PO",
    "GUEBSAN-",
    "BNNM",
    "CPK-",
    "SRC-",
}


def looks_like_personal_name(value: str | None) -> bool:
    """True for a non-empty ``unique_name`` with no digit that has not been reviewed."""
    import re

    v = (value or "").strip()
    return bool(v) and not re.search(r"\d", v) and v not in REVIEWED_NON_NAMES
