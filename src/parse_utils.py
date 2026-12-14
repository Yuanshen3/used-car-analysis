"""Safe parsers for fields found on used-car listing pages."""
from __future__ import annotations

import re
from typing import Optional


def _text(value: object) -> str:
    return "" if value is None else str(value).strip()


def parse_price(value: object) -> Optional[float]:
    """Return price in 万元; 面议, blanks and malformed values return None."""
    text = _text(value).replace(",", "")
    if not text or "面议" in text:
        return None
    match = re.search(r"(?<![\d.])(\d+(?:\.\d+)?)\s*(?:万|万元)", text)
    if not match:
        match = re.search(r"(?<![\d.])(\d+(?:\.\d+)?)", text)
    try:
        return float(match.group(1)) if match else None
    except (TypeError, ValueError):
        return None


def parse_mileage(value: object) -> Optional[float]:
    """Return mileage in 万公里, accepting common separators and units."""
    text = _text(value).replace(",", "")
    if not text or "未知" in text:
        return None
    match = re.search(r"(\d+(?:\.\d+)?)\s*(?:万公里|万千米|万km)", text, re.I)
    if match:
        return float(match.group(1))
    match = re.search(r"(\d+(?:\.\d+)?)\s*(?:公里|千米|km)", text, re.I)
    if match:
        return float(match.group(1)) / 10000
    try:
        return float(text)
    except ValueError:
        return None


def parse_registration_year_month(value: object) -> Optional[str]:
    """Normalize registration date to YYYY-MM when a year is available."""
    text = _text(value)
    match = re.search(r"((?:19|20)\d{2})\s*年?\s*(?:(\d{1,2})\s*月?)?", text)
    if not match:
        return None
    year, month = match.group(1), match.group(2)
    return f"{year}-{int(month):02d}" if month else f"{year}-01"


def extract_registration_year(value: object) -> Optional[int]:
    normalized = parse_registration_year_month(value)
    return int(normalized[:4]) if normalized else None
