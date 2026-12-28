import re
from dataclasses import dataclass
from decimal import Decimal
from typing import Optional
from apps.financial.metrics import classify_metric
from apps.financial.normalizer import (
    detect_currency,
    detect_unit,
    normalize_amount,
    normalize_financial_year,
)

SKIP_HEADER_RE = re.compile(r"\b(note|notes|sr\.?\s*no|sl\.?\s*no|s\.?\s*no|particulars|description|metric|account|item|unit|units|ref|reference)\b", re.I)
UNIT_HEADER_RE = re.compile(r"\b(unit|units)\b", re.I)


@dataclass
class ExtractedFactRecord:
    metric_key: str
    metric_label: str
    financial_year: str
    reporting_period: str
    original_value: str
    numeric_value: Optional[Decimal]
    original_unit: str
    currency: str
    normalized_value_inr: Optional[Decimal]
    page_number: Optional[int]
    sheet_name: str
    cell_reference: str
    source_excerpt: str
    extraction_method: str
    verification_status: str
    confidence: float
    notes: str = ""


def _resolve_value_columns(headers: list[str]) -> list[tuple[int, str, str]]:
    """Returns list of (col_idx, financial_year, col_unit)."""
    cols: list[tuple[int, str, str]] = []
    for idx, header in enumerate(headers):
        h = (header or "").strip()
        if not h:
            continue
        if SKIP_HEADER_RE.search(h) and not normalize_financial_year(h):
            continue
        fy = normalize_financial_year(h)
        col_unit, _ = detect_unit(h)
        cols.append((idx, fy, col_unit))
    return cols


def _find_unit_column(headers: list[str]) -> Optional[int]:
    for idx, h in enumerate(headers):
        if UNIT_HEADER_RE.search(h or "") and not normalize_financial_year(h or ""):
            return idx
    return None


def _find_label_column(headers: list[str], rows: list[list[str]]) -> int:
    for idx, h in enumerate(headers):
        if re.search(r"particulars|description|metric|account|line\s*item|item", h or "", re.I):
            return idx
    # Otherwise pick first column with mostly alphabetic strings
    if not rows:
        return 0
    num_cols = max((len(r) for r in rows), default=1)
    for c in range(num_cols):
        vals = [r[c] for r in rows[:15] if c < len(r) and r[c]]
        if vals and sum(1 for v in vals if any(ch.isalpha() for ch in v)) >= max(1, len(vals) // 2):
            return c
    return 0


def extract_facts_from_pdf_table(
    headers: list[str],
    rows: list[list[str]],
    page_number: int,
    table_unit: str,
    table_currency: str,
    table_years: list[str],
    extraction_method: str = "pdfplumber_table",
) -> list[ExtractedFactRecord]:
    facts: list[ExtractedFactRecord] = []
    if not rows:
        return facts

    label_col = _find_label_column(headers, rows)
    unit_col = _find_unit_column(headers)
    value_cols = [c for c in _resolve_value_columns(headers) if c[0] != label_col and c[0] != unit_col]

    if not value_cols:
        max_len = max((len(r) for r in rows), default=0)
        for idx in range(max_len):
            if idx != label_col and idx != unit_col:
                fy = table_years[len(value_cols)] if len(value_cols) < len(table_years) else ""
                value_cols.append((idx, fy, ""))

    for row in rows:
        if label_col >= len(row):
            continue
        label = (row[label_col] or "").strip()
        classified = classify_metric(label)
        if not classified:
            continue
        metric_key, _display, scale_allowed = classified

        row_unit = table_unit
        if unit_col is not None and unit_col < len(row) and row[unit_col].strip():
            detected_row_unit, row_amb = detect_unit(row[unit_col])
            row_unit = detected_row_unit if detected_row_unit else row[unit_col].strip()
            if row_amb:
                row_unit = f"ambiguous ({row[unit_col].strip()})"

        excerpt = " | ".join(c for c in row if c)[:400]

        for col_idx, col_fy, col_unit in value_cols:
            if col_idx >= len(row):
                continue
            raw_val = (row[col_idx] or "").strip()
            if not raw_val:
                continue

            effective_unit = col_unit or row_unit
            effective_currency = detect_currency(f"{raw_val} {effective_unit}") if raw_val else table_currency
            norm = normalize_amount(
                raw_val,
                unit_text=effective_unit if scale_allowed else "per share",
                currency=effective_currency,
                scale_allowed=scale_allowed,
            )

            if norm.is_missing:
                continue

            if norm.ambiguous:
                v_status = "ambiguous"
                conf = 0.35
            elif norm.normalized_value_inr is not None:
                v_status = "extracted"
                conf = 0.85 if col_fy else 0.7
            else:
                v_status = "needs_review"
                conf = 0.5

            facts.append(
                ExtractedFactRecord(
                    metric_key=metric_key,
                    metric_label=label[:255],
                    financial_year=col_fy,
                    reporting_period="annual" if col_fy else "",
                    original_value=norm.original_value[:128],
                    numeric_value=norm.numeric_value,
                    original_unit=norm.original_unit[:64],
                    currency=norm.currency[:16],
                    normalized_value_inr=norm.normalized_value_inr,
                    page_number=page_number,
                    sheet_name="",
                    cell_reference="",
                    source_excerpt=excerpt,
                    extraction_method=extraction_method,
                    verification_status=v_status,
                    confidence=conf,
                    notes=norm.note,
                )
            )
    return facts


def extract_facts_from_sheet(sheet_data) -> list[ExtractedFactRecord]:
    """Extracts facts from an ExtractedSheetData preserving exact cell coordinates."""
    facts: list[ExtractedFactRecord] = []
    rows = sheet_data.structured_rows
    if not rows:
        return facts

    headers = sheet_data.headers
    str_rows = [[c.value for c in row] for row in rows]
    label_col = _find_label_column(headers, str_rows)
    unit_col = _find_unit_column(headers)
    value_cols = [c for c in _resolve_value_columns(headers) if c[0] != label_col and c[0] != unit_col]

    # Identify header row index to avoid re-scanning headers as facts
    header_set = tuple(h.strip() for h in headers if h.strip())

    for row in rows:
        non_empty_tuple = tuple(c.value.strip() for c in row if c.value.strip())
        if non_empty_tuple == header_set:
            continue
        if label_col >= len(row):
            continue
        label_cell = row[label_col]
        label = label_cell.value.strip()
        classified = classify_metric(label)
        if not classified:
            continue
        metric_key, _display, scale_allowed = classified

        row_unit = sheet_data.detected_unit
        if unit_col is not None and unit_col < len(row) and row[unit_col].value.strip():
            raw_u = row[unit_col].value.strip()
            det_u, amb_u = detect_unit(raw_u)
            if det_u:
                row_unit = det_u
            elif amb_u:
                row_unit = f"ambiguous ({raw_u})"
            else:
                row_unit = raw_u

        excerpt = " | ".join(f"{c.ref}={c.value}" for c in row if c.value)[:400]

        if not value_cols:
            # Try scanning numeric cells to the right of label_col
            for c_idx in range(label_col + 1, len(row)):
                cell = row[c_idx]
                if not cell.value or c_idx == unit_col:
                    continue
                col_fy = sheet_data.detected_years[0] if sheet_data.detected_years else ""
                _append_sheet_fact(
                    facts, sheet_data, cell, metric_key, label, scale_allowed,
                    col_fy, row_unit, excerpt,
                )
        else:
            for col_idx, col_fy, col_unit in value_cols:
                if col_idx >= len(row):
                    continue
                cell = row[col_idx]
                if not cell.value:
                    continue
                eff_unit = col_unit or row_unit
                _append_sheet_fact(
                    facts, sheet_data, cell, metric_key, label, scale_allowed,
                    col_fy, eff_unit, excerpt,
                )
    return facts


def _append_sheet_fact(
    facts: list[ExtractedFactRecord],
    sheet_data,
    cell,
    metric_key: str,
    label: str,
    scale_allowed: bool,
    financial_year: str,
    unit_text: str,
    excerpt: str,
) -> None:
    currency = detect_currency(f"{cell.value} {unit_text}") or sheet_data.detected_currency
    if cell.value.startswith("="):
        # Formula without cached value cannot be evaluated reliably without Excel engine
        facts.append(
            ExtractedFactRecord(
                metric_key=metric_key,
                metric_label=label[:255],
                financial_year=financial_year,
                reporting_period="annual" if financial_year else "",
                original_value=cell.value[:128],
                numeric_value=None,
                original_unit=unit_text[:64],
                currency=currency[:16],
                normalized_value_inr=None,
                page_number=None,
                sheet_name=sheet_data.sheet_name[:255],
                cell_reference=cell.ref,
                source_excerpt=excerpt,
                extraction_method="spreadsheet_formula_uncached",
                verification_status="needs_review",
                confidence=0.3,
                notes="Formula cell has no cached value stored in workbook.",
            )
        )
        return

    norm = normalize_amount(
        cell.value,
        unit_text=unit_text if scale_allowed else "per share",
        currency=currency,
        scale_allowed=scale_allowed,
    )
    if norm.is_missing:
        return

    if norm.ambiguous:
        v_status = "ambiguous"
        conf = 0.4
    elif norm.normalized_value_inr is not None:
        v_status = "extracted"
        conf = 0.9 if financial_year else 0.75
    else:
        v_status = "needs_review"
        conf = 0.55

    note = norm.note
    if cell.formula:
        note = f"Formula: {cell.formula}. {note}".strip()

    facts.append(
        ExtractedFactRecord(
            metric_key=metric_key,
            metric_label=label[:255],
            financial_year=financial_year,
            reporting_period="annual" if financial_year else "",
            original_value=norm.original_value[:128],
            numeric_value=norm.numeric_value,
            original_unit=norm.original_unit[:64],
            currency=norm.currency[:16],
            normalized_value_inr=norm.normalized_value_inr,
            page_number=None,
            sheet_name=sheet_data.sheet_name[:255],
            cell_reference=cell.ref,
            source_excerpt=excerpt,
            extraction_method="spreadsheet_formula_cached" if cell.formula else "spreadsheet_cell",
            verification_status=v_status,
            confidence=conf,
            notes=note,
        )
    )


TEXT_LINE_METRIC_RE = re.compile(
    r"^([A-Za-z][A-Za-z0-9 &/(),'-]{2,70}?)\s{2,}([-−(]?₹?\s*(?:Rs\.?|INR)?\s*[\d,]+(?:\.\d+)?\)?)(?:\s{2,}([-−(]?₹?\s*(?:Rs\.?|INR)?\s*[\d,]+(?:\.\d+)?\)?))?$"
)


def extract_facts_from_text_page(
    text: str,
    page_number: int,
    default_years: list[str],
    extraction_method: str = "text_line_scan",
) -> list[ExtractedFactRecord]:
    """Fallback line scanner when borderless financial statements are not detected as tables."""
    facts: list[ExtractedFactRecord] = []
    if not text:
        return facts
    page_unit, page_amb = detect_unit(text[:1000])
    page_currency = detect_currency(text[:1000])

    # Detect years near top of page if present
    page_years = list(default_years)
    found_years = []
    for m in re.findall(r"\b(?:FY\s*20\d{2}(?:\s*[-/]\s*\d{2,4})?|31(?:st)?\s*March,?\s*20\d{2}|20\d{2}\s*[-/]\s*\d{2})\b", text[:800], flags=re.I):
        fy = normalize_financial_year(m)
        if fy and fy not in found_years:
            found_years.append(fy)
    if found_years:
        page_years = found_years[:2]

    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        m = TEXT_LINE_METRIC_RE.match(stripped)
        if not m:
            continue
        label = m.group(1).strip()
        classified = classify_metric(label)
        if not classified:
            continue
        metric_key, _display, scale_allowed = classified
        vals = [v for v in (m.group(2), m.group(3)) if v]
        for idx, raw_val in enumerate(vals):
            fy = page_years[idx] if idx < len(page_years) else ""
            eff_unit = page_unit if not page_amb else f"ambiguous ({page_unit})"
            norm = normalize_amount(
                raw_val,
                unit_text=eff_unit if scale_allowed else "per share",
                currency=page_currency,
                scale_allowed=scale_allowed,
            )
            if norm.is_missing or norm.numeric_value is None:
                continue
            facts.append(
                ExtractedFactRecord(
                    metric_key=metric_key,
                    metric_label=label[:255],
                    financial_year=fy,
                    reporting_period="annual" if fy else "",
                    original_value=norm.original_value[:128],
                    numeric_value=norm.numeric_value,
                    original_unit=norm.original_unit[:64],
                    currency=norm.currency[:16],
                    normalized_value_inr=norm.normalized_value_inr,
                    page_number=page_number,
                    sheet_name="",
                    cell_reference="",
                    source_excerpt=stripped[:400],
                    extraction_method=extraction_method,
                    verification_status="ambiguous" if norm.ambiguous else "extracted",
                    confidence=0.4 if norm.ambiguous else 0.72,
                    notes=norm.note,
                )
            )
    return facts
