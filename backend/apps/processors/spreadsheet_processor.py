import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
import openpyxl
from openpyxl.utils import get_column_letter
import pandas as pd
from apps.financial.normalizer import detect_currency, detect_unit, normalize_financial_year

logger = logging.getLogger(__name__)

MAX_PREVIEW_ROWS = 150
MAX_SCAN_ROWS = 2000
MAX_FORMULAS_STORED = 500


@dataclass
class CellRecord:
    ref: str
    row: int
    col: int
    value: str
    formula: str = ""


@dataclass
class ExtractedSheetData:
    sheet_index: int
    sheet_name: str
    row_count: int
    column_count: int
    headers: list[str]
    merged_cells: list[str]
    detected_unit: str
    detected_currency: str
    detected_years: list[str]
    preview_rows: list[list[dict[str, str]]]
    structured_rows: list[list[CellRecord]]
    formulas: list[dict[str, Any]]
    text_representation: str
    needs_review: bool = False
    review_reason: str = ""


@dataclass
class SpreadsheetExtractionResult:
    sheets: list[ExtractedSheetData] = field(default_factory=list)
    company_name: str = ""
    detected_years: list[str] = field(default_factory=list)


def _stringify(val: Any) -> str:
    if val is None:
        return ""
    if isinstance(val, float) and pd.isna(val):
        return ""
    return str(val).strip()


def _detect_header_row(rows: list[list[CellRecord]]) -> int:
    """Finds the most likely header row within the top 15 rows."""
    best_idx = 0
    best_score = -1
    for i, row in enumerate(rows[:15]):
        non_empty = [c.value for c in row if c.value]
        if len(non_empty) < 2:
            continue
        year_hits = sum(1 for v in non_empty if normalize_financial_year(v))
        alpha_hits = sum(1 for v in non_empty if any(ch.isalpha() for ch in v))
        score = len(non_empty) + (year_hits * 4) + alpha_hits
        if score > best_score:
            best_score = score
            best_idx = i
    return best_idx


def _build_sheet_text(sheet_name: str, headers: list[str], rows: list[list[CellRecord]]) -> str:
    lines = [f"Worksheet: {sheet_name}"]
    if headers:
        lines.append("Headers: " + " | ".join(h for h in headers if h))
    for row in rows[:MAX_SCAN_ROWS]:
        parts = [f"{c.ref}={c.value}" for c in row if c.value]
        if parts:
            lines.append(" | ".join(parts))
    return "\n".join(lines)


def _extract_xlsx(file_path: Path) -> SpreadsheetExtractionResult:
    wb_formulas = openpyxl.load_workbook(str(file_path), data_only=False, read_only=False)
    wb_values = openpyxl.load_workbook(str(file_path), data_only=True, read_only=False)

    sheets: list[ExtractedSheetData] = []
    all_years: list[str] = []
    company_name = ""

    try:
        for s_idx, sheet_name in enumerate(wb_formulas.sheetnames):
            ws_f = wb_formulas[sheet_name]
            ws_v = wb_values[sheet_name]

            merged = [str(rng) for rng in ws_f.merged_cells.ranges]
            max_row = min(ws_f.max_row or 0, MAX_SCAN_ROWS)
            max_col = min(ws_f.max_column or 0, 50)

            structured_rows: list[list[CellRecord]] = []
            formulas: list[dict[str, Any]] = []

            for r in range(1, max_row + 1):
                row_records: list[CellRecord] = []
                has_any = False
                for c in range(1, max_col + 1):
                    col_letter = get_column_letter(c)
                    ref = f"{col_letter}{r}"
                    raw_f = ws_f.cell(row=r, column=c).value
                    raw_v = ws_v.cell(row=r, column=c).value

                    formula_str = ""
                    if isinstance(raw_f, str) and raw_f.startswith("="):
                        formula_str = raw_f
                        cached = _stringify(raw_v)
                        if len(formulas) < MAX_FORMULAS_STORED:
                            formulas.append(
                                {
                                    "cell": ref,
                                    "formula": formula_str,
                                    "cached_value": cached if cached else None,
                                }
                            )
                        display_val = cached if cached else formula_str
                    else:
                        display_val = _stringify(raw_v if raw_v is not None else raw_f)

                    if display_val:
                        has_any = True
                    row_records.append(CellRecord(ref=ref, row=r, col=c, value=display_val, formula=formula_str))

                if has_any:
                    structured_rows.append(row_records)

            if not structured_rows:
                sheets.append(
                    ExtractedSheetData(
                        sheet_index=s_idx,
                        sheet_name=sheet_name,
                        row_count=0,
                        column_count=0,
                        headers=[],
                        merged_cells=merged,
                        detected_unit="",
                        detected_currency="INR",
                        detected_years=[],
                        preview_rows=[],
                        structured_rows=[],
                        formulas=formulas,
                        text_representation=f"Worksheet: {sheet_name} (empty)",
                        needs_review=True,
                        review_reason="Worksheet contains no readable data.",
                    )
                )
                continue

            header_idx = _detect_header_row(structured_rows)
            headers = [c.value for c in structured_rows[header_idx]]

            intro_text = " ".join(
                c.value for row in structured_rows[: min(header_idx + 2, len(structured_rows))] for c in row if c.value
            )
            if not company_name:
                for row in structured_rows[:3]:
                    non_empty = [c.value for c in row if c.value]
                    if len(non_empty) == 1 and 4 <= len(non_empty[0]) <= 100:
                        if any(k in non_empty[0].lower() for k in ("ltd", "limited", "llp", "corp", "inc")):
                            company_name = non_empty[0]
                            break

            detected_unit, is_ambiguous = detect_unit(f"{sheet_name} {intro_text}")
            detected_currency = detect_currency(f"{sheet_name} {intro_text}")
            detected_years = []
            for h in headers:
                fy = normalize_financial_year(h)
                if fy and fy not in detected_years:
                    detected_years.append(fy)
            for y in detected_years:
                if y not in all_years:
                    all_years.append(y)

            preview_rows = [
                [
                    {"ref": c.ref, "value": c.value, "formula": c.formula}
                    for c in row
                ]
                for row in structured_rows[:MAX_PREVIEW_ROWS]
            ]

            text_repr = _build_sheet_text(sheet_name, headers, structured_rows)
            needs_review = is_ambiguous
            review_reason = f"Ambiguous unit context: {detected_unit}" if is_ambiguous else ""

            sheets.append(
                ExtractedSheetData(
                    sheet_index=s_idx,
                    sheet_name=sheet_name,
                    row_count=ws_f.max_row or len(structured_rows),
                    column_count=ws_f.max_column or max_col,
                    headers=headers,
                    merged_cells=merged,
                    detected_unit=detected_unit,
                    detected_currency=detected_currency,
                    detected_years=detected_years,
                    preview_rows=preview_rows,
                    structured_rows=structured_rows,
                    formulas=formulas,
                    text_representation=text_repr,
                    needs_review=needs_review,
                    review_reason=review_reason,
                )
            )
    finally:
        wb_formulas.close()
        wb_values.close()

    return SpreadsheetExtractionResult(
        sheets=sheets,
        company_name=company_name,
        detected_years=sorted(all_years),
    )


def _dataframe_to_sheet(df: pd.DataFrame, sheet_index: int, sheet_name: str) -> ExtractedSheetData:
    df = df.head(MAX_SCAN_ROWS)
    max_col = min(len(df.columns), 50)
    df = df.iloc[:, :max_col]

    structured_rows: list[list[CellRecord]] = []
    # Header row as row 1
    header_records = [
        CellRecord(ref=f"{get_column_letter(c + 1)}1", row=1, col=c + 1, value=_stringify(col))
        for c, col in enumerate(df.columns)
    ]
    if any(r.value and not r.value.startswith("Unnamed:") for r in header_records):
        structured_rows.append(header_records)

    for idx, (_, row_series) in enumerate(df.iterrows()):
        excel_row = idx + 2
        row_records = [
            CellRecord(
                ref=f"{get_column_letter(c + 1)}{excel_row}",
                row=excel_row,
                col=c + 1,
                value=_stringify(val),
            )
            for c, val in enumerate(row_series.tolist())
        ]
        if any(r.value for r in row_records):
            structured_rows.append(row_records)

    if not structured_rows:
        return ExtractedSheetData(
            sheet_index=sheet_index,
            sheet_name=sheet_name,
            row_count=0,
            column_count=0,
            headers=[],
            merged_cells=[],
            detected_unit="",
            detected_currency="INR",
            detected_years=[],
            preview_rows=[],
            structured_rows=[],
            formulas=[],
            text_representation=f"Worksheet: {sheet_name} (empty)",
            needs_review=True,
            review_reason="Sheet contains no readable data.",
        )

    header_idx = _detect_header_row(structured_rows)
    headers = [c.value for c in structured_rows[header_idx]]
    intro_text = " ".join(c.value for row in structured_rows[: min(header_idx + 2, len(structured_rows))] for c in row if c.value)
    detected_unit, is_ambiguous = detect_unit(f"{sheet_name} {intro_text}")
    detected_currency = detect_currency(f"{sheet_name} {intro_text}")
    detected_years = []
    for h in headers:
        fy = normalize_financial_year(h)
        if fy and fy not in detected_years:
            detected_years.append(fy)

    preview_rows = [
        [{"ref": c.ref, "value": c.value, "formula": ""} for c in row]
        for row in structured_rows[:MAX_PREVIEW_ROWS]
    ]

    return ExtractedSheetData(
        sheet_index=sheet_index,
        sheet_name=sheet_name,
        row_count=len(df) + 1,
        column_count=max_col,
        headers=headers,
        merged_cells=[],
        detected_unit=detected_unit,
        detected_currency=detected_currency,
        detected_years=detected_years,
        preview_rows=preview_rows,
        structured_rows=structured_rows,
        formulas=[],
        text_representation=_build_sheet_text(sheet_name, headers, structured_rows),
        needs_review=is_ambiguous,
        review_reason=f"Ambiguous unit context: {detected_unit}" if is_ambiguous else "",
    )


def extract_spreadsheet(file_path: Path, file_type: str) -> SpreadsheetExtractionResult:
    if file_type == "xlsx":
        return _extract_xlsx(file_path)

    if file_type == "xls":
        excel_file = pd.ExcelFile(str(file_path), engine="xlrd")
        sheets = []
        all_years = []
        for idx, name in enumerate(excel_file.sheet_names):
            df = excel_file.parse(name, header=None)
            # Promote non-numeric clean labels when possible via _detect_header_row
            sheet_data = _dataframe_to_sheet(df, idx, name)
            # Clean pandas synthetic integer column headers from row 1 if raw
            if sheet_data.structured_rows and all(c.value.isdigit() for c in sheet_data.structured_rows[0] if c.value):
                sheet_data.structured_rows = sheet_data.structured_rows[1:]
                if sheet_data.structured_rows:
                    h_idx = _detect_header_row(sheet_data.structured_rows)
                    sheet_data.headers = [c.value for c in sheet_data.structured_rows[h_idx]]
                    sheet_data.detected_years = [
                        fy for fy in (normalize_financial_year(h) for h in sheet_data.headers) if fy
                    ]
                    sheet_data.preview_rows = [
                        [{"ref": c.ref, "value": c.value, "formula": ""} for c in r]
                        for r in sheet_data.structured_rows[:MAX_PREVIEW_ROWS]
                    ]
            for y in sheet_data.detected_years:
                if y not in all_years:
                    all_years.append(y)
            sheets.append(sheet_data)
        return SpreadsheetExtractionResult(sheets=sheets, detected_years=sorted(all_years))

    if file_type == "csv":
        try:
            df = pd.read_csv(str(file_path), dtype=str, keep_default_na=False)
        except UnicodeDecodeError:
            df = pd.read_csv(str(file_path), dtype=str, keep_default_na=False, encoding="latin-1")
        sheet_data = _dataframe_to_sheet(df, 0, file_path.stem)
        return SpreadsheetExtractionResult(sheets=[sheet_data], detected_years=sorted(sheet_data.detected_years))

    raise ValueError(f"Unsupported spreadsheet format: {file_type}")
