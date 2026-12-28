import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Optional

UNIT_MULTIPLIERS: dict[str, Decimal] = {
    "rupees": Decimal("1"),
    "inr": Decimal("1"),
    "rs": Decimal("1"),
    "absolute": Decimal("1"),
    "unit": Decimal("1"),
    "thousands": Decimal("1000"),
    "thousand": Decimal("1000"),
    "lakhs": Decimal("100000"),
    "lakh": Decimal("100000"),
    "lacs": Decimal("100000"),
    "lac": Decimal("100000"),
    "millions": Decimal("1000000"),
    "million": Decimal("1000000"),
    "mn": Decimal("1000000"),
    "crores": Decimal("10000000"),
    "crore": Decimal("10000000"),
    "cr": Decimal("10000000"),
    "billions": Decimal("1000000000"),
    "billion": Decimal("1000000000"),
    "bn": Decimal("1000000000"),
}

UNIT_PATTERNS: list[tuple[str, re.Pattern]] = [
    ("crores", re.compile(r"\b(?:in\s+)?(?:inr|rs\.?|₹)?\s*(?:crores?|cr\.?)\b", re.IGNORECASE)),
    ("lakhs", re.compile(r"\b(?:in\s+)?(?:inr|rs\.?|₹)?\s*(?:lakhs?|lacs?)\b", re.IGNORECASE)),
    ("thousands", re.compile(r"\b(?:in\s+)?(?:inr|rs\.?|₹)?\s*(?:thousands?|'000s?)\b|\b000s\b", re.IGNORECASE)),
    ("billions", re.compile(r"\b(?:in\s+)?(?:inr|rs\.?|₹|usd|\$)?\s*(?:billions?|bn\.?)\b", re.IGNORECASE)),
    ("millions", re.compile(r"\b(?:in\s+)?(?:inr|rs\.?|₹|usd|\$)?\s*(?:millions?|mn\.?)\b", re.IGNORECASE)),
    ("rupees", re.compile(r"\b(?:in\s+)?(?:inr|rs\.?|rupees?)\b|₹", re.IGNORECASE)),
]

MISSING_TOKENS = {
    "",
    "-",
    "--",
    "---",
    "—",
    "–",
    "n/a",
    "na",
    "n.a.",
    "n.a",
    "nil",
    "null",
    "none",
    "not available",
    "not applicable",
    "nan",
}

FY_PATTERNS: list[re.Pattern] = [
    re.compile(r"\bFY\s*(\d{4})\s*[-/]\s*(\d{2,4})\b", re.IGNORECASE),
    re.compile(r"\bFY\s*['`’]?(\d{2,4})\b", re.IGNORECASE),
    re.compile(r"\b(20\d{2})\s*[-/]\s*(\d{2,4})\b"),
    re.compile(r"\b(?:31(?:st)?\s*(?:march|mar)|march\s*31|mar\s*31|31[./-]03[./-])\s*,?\s*(20\d{2})\b", re.IGNORECASE),
    re.compile(r"\b31[./-]03[./-](\d{2})\b"),
    re.compile(r"\b(20\d{2})\b"),
]


@dataclass
class NormalizedAmount:
    original_value: str
    numeric_value: Optional[Decimal]
    original_unit: str
    currency: str
    normalized_value_inr: Optional[Decimal]
    is_missing: bool = False
    is_negative: bool = False
    ambiguous: bool = False
    note: str = ""


def detect_currency(text: str) -> str:
    if not text:
        return "INR"
    if re.search(r"₹|\bINR\b|\bRs\.?\b|\brupees?\b|\blakhs?\b|\blacs?\b|\bcrores?\b", text, re.IGNORECASE):
        return "INR"
    if re.search(r"\bUSD\b|\bUS\$|\$", text, re.IGNORECASE):
        return "USD"
    if re.search(r"\bEUR\b|€", text, re.IGNORECASE):
        return "EUR"
    if re.search(r"\bGBP\b|£", text, re.IGNORECASE):
        return "GBP"
    return "INR"


def detect_unit(text: str) -> tuple[str, bool]:
    """Returns (canonical_unit_label, is_ambiguous)."""
    if not text:
        return "", False
    # Check non-rupee scale units first so phrases like "INR in lakhs" resolve to lakhs.
    matched_scales: list[str] = []
    for unit_name, pattern in UNIT_PATTERNS[:-1]:
        if pattern.search(text):
            matched_scales.append(unit_name)
    if len(matched_scales) > 1:
        return f"ambiguous ({', '.join(matched_scales)})", True
    if len(matched_scales) == 1:
        currency = detect_currency(text)
        return f"{currency} {matched_scales[0]}", False
    if UNIT_PATTERNS[-1][1].search(text):
        currency = detect_currency(text)
        return f"{currency} rupees" if currency == "INR" else currency, False
    return "", False


def resolve_unit_multiplier(unit_text: str) -> tuple[Optional[Decimal], bool, str]:
    if not unit_text or not unit_text.strip():
        return Decimal("1"), False, "No explicit unit provided; assuming base currency units."
    if unit_text.startswith("ambiguous"):
        return None, True, f"Ambiguous unit detected: {unit_text}."
    cleaned = re.sub(r"\b(inr|usd|eur|gbp|in|amount|amounts|value|rs\.?)\b", "", unit_text.lower())
    cleaned = re.sub(r"[₹$€£(),.:]", " ", cleaned).strip()
    tokens = [t for t in cleaned.split() if t]
    found: set[Decimal] = set()
    for token in tokens:
        if token in UNIT_MULTIPLIERS:
            found.add(UNIT_MULTIPLIERS[token])
    if len(found) > 1:
        return None, True, f"Conflicting unit multipliers in '{unit_text}'."
    if len(found) == 1:
        return next(iter(found)), False, ""
    if "%" in unit_text or "percent" in unit_text.lower() or "per share" in unit_text.lower() or "ratio" in unit_text.lower():
        return None, False, f"Non-scalable unit '{unit_text}'."
    return None, True, f"Unrecognized unit '{unit_text}'."


def parse_financial_number(raw: object) -> tuple[Optional[Decimal], bool, bool, str]:
    """Returns (decimal_value, is_missing, is_negative, note)."""
    if raw is None:
        return None, True, False, ""
    if isinstance(raw, Decimal):
        return raw, False, raw < 0, ""
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        try:
            d = Decimal(str(raw))
            if d.is_nan() or d.is_infinite():
                return None, True, False, ""
            return d, False, d < 0, ""
        except InvalidOperation:
            return None, True, False, "Invalid numeric value."

    text = str(raw).strip()
    if text.lower() in MISSING_TOKENS:
        return None, True, False, ""

    is_negative = False
    working = text.replace("\u2212", "-").replace("\u2013", "-").replace("\u00a0", " ").strip()

    if working.startswith("(") and working.endswith(")"):
        is_negative = True
        working = working[1:-1].strip()
    elif working.startswith("-"):
        is_negative = True
        working = working[1:].strip()
    elif working.endswith("-") and len(working) > 1:
        is_negative = True
        working = working[:-1].strip()

    # Strip currency symbols and common inline labels
    working = re.sub(r"^(?:INR|Rs\.?|₹|USD|\$|EUR|€|GBP|£)\s*", "", working, flags=re.IGNORECASE)
    working = re.sub(r"\s*(?:INR|Rs\.?|₹|USD|\$|EUR|€|GBP|£)$", "", working, flags=re.IGNORECASE)
    working = working.replace(",", "").replace(" ", "")

    # Reject percentages and ratios when callers expect monetary values unless handled outside
    if working.endswith("%"):
        return None, False, is_negative, "Value is a percentage, not a monetary amount."

    if not re.fullmatch(r"\d+(?:\.\d+)?", working):
        return None, False, is_negative, f"Unparseable financial value: '{text}'."

    try:
        value = Decimal(working)
    except InvalidOperation:
        return None, False, is_negative, f"Invalid decimal value: '{text}'."

    if is_negative:
        value = -value
    return value, False, is_negative, ""


def normalize_amount(
    raw_value: object,
    unit_text: str = "",
    currency: str = "",
    scale_allowed: bool = True,
) -> NormalizedAmount:
    original_str = "" if raw_value is None else str(raw_value).strip()
    inferred_currency = currency or detect_currency(f"{original_str} {unit_text}")
    numeric, is_missing, is_negative, parse_note = parse_financial_number(raw_value)

    if is_missing:
        return NormalizedAmount(
            original_value=original_str,
            numeric_value=None,
            original_unit=unit_text,
            currency=inferred_currency,
            normalized_value_inr=None,
            is_missing=True,
            is_negative=False,
            ambiguous=False,
            note=parse_note,
        )

    if numeric is None:
        return NormalizedAmount(
            original_value=original_str,
            numeric_value=None,
            original_unit=unit_text,
            currency=inferred_currency,
            normalized_value_inr=None,
            is_missing=False,
            is_negative=is_negative,
            ambiguous=True,
            note=parse_note,
        )

    if not scale_allowed:
        return NormalizedAmount(
            original_value=original_str,
            numeric_value=numeric,
            original_unit=unit_text or "per share",
            currency=inferred_currency,
            normalized_value_inr=numeric if inferred_currency == "INR" else None,
            is_missing=False,
            is_negative=is_negative,
            ambiguous=False,
            note="",
        )

    multiplier, is_ambiguous, unit_note = resolve_unit_multiplier(unit_text)
    if is_ambiguous or multiplier is None:
        return NormalizedAmount(
            original_value=original_str,
            numeric_value=numeric,
            original_unit=unit_text,
            currency=inferred_currency,
            normalized_value_inr=None,
            is_missing=False,
            is_negative=is_negative,
            ambiguous=True,
            note=unit_note,
        )

    if inferred_currency != "INR":
        return NormalizedAmount(
            original_value=original_str,
            numeric_value=numeric,
            original_unit=unit_text or inferred_currency,
            currency=inferred_currency,
            normalized_value_inr=None,
            is_missing=False,
            is_negative=is_negative,
            ambiguous=False,
            note=f"Currency is {inferred_currency}; INR FX conversion not applied.",
        )

    normalized = (numeric * multiplier).quantize(Decimal("0.0001"))
    canonical_unit = unit_text.strip() or f"{inferred_currency} rupees"
    return NormalizedAmount(
        original_value=original_str,
        numeric_value=numeric,
        original_unit=canonical_unit,
        currency=inferred_currency,
        normalized_value_inr=normalized,
        is_missing=False,
        is_negative=is_negative,
        ambiguous=False,
        note=unit_note,
    )


def normalize_financial_year(text: str) -> str:
    if not text:
        return ""
    s = str(text).strip()
    m = FY_PATTERNS[0].search(s)
    if m:
        start = int(m.group(1))
        end_part = m.group(2)
        end = int(end_part) if len(end_part) == 4 else (start // 100) * 100 + int(end_part)
        if end == start + 1:
            return f"FY{end}"
    m = FY_PATTERNS[1].search(s)
    if m:
        yr = int(m.group(1))
        if yr < 100:
            yr += 2000
        if 2000 <= yr <= 2100:
            return f"FY{yr}"
    m = FY_PATTERNS[2].search(s)
    if m:
        start = int(m.group(1))
        end_part = m.group(2)
        end = int(end_part) if len(end_part) == 4 else (start // 100) * 100 + int(end_part)
        if end == start + 1:
            return f"FY{end}"
    m = FY_PATTERNS[3].search(s)
    if m:
        return f"FY{m.group(1)}"
    m = FY_PATTERNS[4].search(s)
    if m:
        return f"FY{2000 + int(m.group(1))}"
    m = FY_PATTERNS[5].search(s)
    if m:
        yr = int(m.group(1))
        if 2000 <= yr <= 2035:
            return f"FY{yr}"
    return ""


def format_inr(value: Optional[Decimal]) -> str:
    if value is None:
        return "Unavailable"
    sign = "-" if value < 0 else ""
    abs_val = abs(value)
    if abs_val >= Decimal("10000000"):
        cr = (abs_val / Decimal("10000000")).quantize(Decimal("0.01"))
        return f"{sign}₹{cr:,} Cr"
    if abs_val >= Decimal("100000"):
        lk = (abs_val / Decimal("100000")).quantize(Decimal("0.01"))
        return f"{sign}₹{lk:,} Lakhs"
    return f"{sign}₹{abs_val.quantize(Decimal('0.01')):,}"
