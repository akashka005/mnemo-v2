"""Bitemporal knowledge engine: valid time vs. transaction time management."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Optional

from app.schemas.common import FactStatus, utc_now
from app.schemas.fact import FactRecord

MONTH_MAP = {
    "january": 1,
    "jan": 1,
    "february": 2,
    "feb": 2,
    "march": 3,
    "mar": 3,
    "april": 4,
    "apr": 4,
    "may": 5,
    "june": 6,
    "jun": 6,
    "july": 7,
    "jul": 7,
    "august": 8,
    "aug": 8,
    "september": 9,
    "sep": 9,
    "sept": 9,
    "october": 10,
    "oct": 10,
    "november": 11,
    "nov": 11,
    "december": 12,
    "dec": 12,
}

ISO_DATE_RE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
MONTH_YEAR_RE = re.compile(
    r"\b(" + "|".join(MONTH_MAP.keys()) + r")\s+(\d{4})\b",
    re.IGNORECASE,
)
YEAR_ONLY_RE = re.compile(r"\b(?:in|since|from|starting)\s+(19\d{2}|20\d{2})\b", re.IGNORECASE)


def ensure_utc(dt: datetime) -> datetime:
    """Ensure a datetime is timezone-aware in UTC."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def parse_temporal_expression(text: Optional[str]) -> Optional[datetime]:
    """Extract an approximate UTC valid_from timestamp from natural-language temporal cues."""
    if not text:
        return None

    iso_match = ISO_DATE_RE.search(text)
    if iso_match:
        year, month, day = (int(iso_match.group(1)), int(iso_match.group(2)), int(iso_match.group(3)))
        try:
            return datetime(year, month, day, tzinfo=timezone.utc)
        except ValueError:
            pass

    month_year = MONTH_YEAR_RE.search(text)
    if month_year:
        month = MONTH_MAP[month_year.group(1).lower()]
        year = int(month_year.group(2))
        return datetime(year, month, 1, tzinfo=timezone.utc)

    year_only = YEAR_ONLY_RE.search(text)
    if year_only:
        return datetime(int(year_only.group(1)), 1, 1, tzinfo=timezone.utc)

    return None


def is_valid_at(
    fact: FactRecord,
    as_of: datetime,
    *,
    timeline: str = "valid",
) -> bool:
    """Evaluate whether `fact` holds at timestamp `as_of` under the chosen timeline.

    - `valid`: checks `[valid_from, valid_until)` (world time)
    - `transaction`: checks `recorded_at <= as_of` (system knowledge time)
    - `bitemporal`: requires both valid time AND transaction time constraints
    """
    target = ensure_utc(as_of)
    valid_from = ensure_utc(fact.valid_from)
    valid_until = ensure_utc(fact.valid_until) if fact.valid_until else None
    recorded_at = ensure_utc(fact.recorded_at)

    valid_ok = valid_from <= target and (valid_until is None or target < valid_until)
    tx_ok = recorded_at <= target

    if timeline == "transaction":
        return tx_ok
    if timeline == "bitemporal":
        return valid_ok and tx_ok
    return valid_ok


def temporal_relevance_score(fact: FactRecord, as_of: Optional[datetime] = None) -> float:
    """Compute a [0, 1] temporal relevance weight for retrieval ranking."""
    target = ensure_utc(as_of) if as_of else utc_now()
    if is_valid_at(fact, target, timeline="valid"):
        if fact.status == FactStatus.ACTIVE:
            return 1.0
        if fact.status == FactStatus.CONTESTED:
            return 0.75
        return 0.65
    # Historical / expired fact: small non-zero weight only when explicitly requested
    return 0.2


def is_temporally_newer(
    incoming_valid_from: datetime,
    existing_valid_from: datetime,
) -> bool:
    """Return True if the incoming assertion's valid_from strictly post-dates the existing fact."""
    return ensure_utc(incoming_valid_from) > ensure_utc(existing_valid_from)


def close_validity_interval(
    existing_fact: FactRecord,
    *,
    new_fact_id: str,
    closed_at: Optional[datetime] = None,
) -> FactRecord:
    """Close a superseded fact's validity interval without destroying its historical record."""
    close_ts = ensure_utc(closed_at) if closed_at else utc_now()
    if close_ts < ensure_utc(existing_fact.valid_from):
        close_ts = ensure_utc(existing_fact.valid_from)
    existing_fact.valid_until = close_ts
    existing_fact.superseded_by = new_fact_id
    existing_fact.status = FactStatus.SUPERSEDED
    return existing_fact
