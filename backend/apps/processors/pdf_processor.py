import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional
import pymupdf
import pdfplumber
from apps.core.storage import get_page_image_path, persist_page_image
from apps.financial.normalizer import detect_currency, detect_unit, normalize_financial_year
from apps.processors.ocr import run_ocr_on_image

logger = logging.getLogger(__name__)

MIN_DIGITAL_TEXT_CHARS = 80
CIN_RE = re.compile(r"\b([LU]\d{5}[A-Z]{2}\d{4}[A-Z]{3}\d{6})\b")
COMPANY_LINE_RE = re.compile(
    r"^\s*([A-Z][A-Za-z0-9&.,'()\- ]{2,80}?(?:LIMITED|LTD\.?|PRIVATE LIMITED|PVT\.? LTD\.?|LLP))\s*$",
    re.MULTILINE,
)


@dataclass
class ExtractedPageData:
    page_number: int
    text: str
    extraction_method: str
    is_scanned: bool
    ocr_confidence: Optional[float] = None
    image_filename: str = ""
    status: str = "completed"
    error_message: str = ""


@dataclass
class ExtractedTableData:
    page_number: int
    table_index: int
    title: str
    headers: list[str]
    rows: list[list[str]]
    detected_years: list[str]
    detected_unit: str
    detected_currency: str
    extraction_method: str = "pdfplumber"
    needs_review: bool = False
    review_reason: str = ""


@dataclass
class PdfExtractionResult:
    page_count: int
    classification: str
    pages: list[ExtractedPageData] = field(default_factory=list)
    tables: list[ExtractedTableData] = field(default_factory=list)
    company_name: str = ""
    cin: str = ""
    detected_years: list[str] = field(default_factory=list)


def _clean_cell(cell) -> str:
    if cell is None:
        return ""
    return re.sub(r"\s+", " ", str(cell)).strip()


def _detect_table_years(headers: list[str], title: str) -> list[str]:
    years: list[str] = []
    for h in headers:
        fy = normalize_financial_year(h)
        if fy and fy not in years:
            years.append(fy)
    if not years and title:
        fy = normalize_financial_year(title)
        if fy:
            years.append(fy)
    return years


def _extract_metadata_hints(first_pages_text: str) -> tuple[str, str]:
    cin_match = CIN_RE.search(first_pages_text)
    cin = cin_match.group(1) if cin_match else ""
    company = ""
    for line in first_pages_text.splitlines()[:40]:
        candidate = line.strip()
        if 4 <= len(candidate) <= 100:
            m = COMPANY_LINE_RE.match(candidate)
            if m:
                company = m.group(1).strip()
                break
    return company, cin


def _table_needs_review(headers: list[str], rows: list[list[str]]) -> tuple[bool, str]:
    if not rows:
        return True, "Table contains no data rows."
    col_counts = {len(r) for r in rows}
    if len(col_counts) > 2:
        return True, "Inconsistent column structure detected across rows."
    total_cells = sum(len(r) for r in rows)
    non_empty = sum(1 for r in rows for c in r if c)
    if total_cells == 0 or (non_empty / total_cells) < 0.25:
        return True, "Table is mostly empty; manual verification recommended."
    header_non_empty = sum(1 for h in headers if h)
    if header_non_empty == 0:
        return True, "Table headers could not be reliably identified."
    return False, ""


def extract_pdf(file_path: Path, document_id: str, render_all_pages: bool = True) -> PdfExtractionResult:
    pages: list[ExtractedPageData] = []
    tables: list[ExtractedTableData] = []
    scanned_count = 0
    digital_count = 0

    with pymupdf.open(str(file_path)) as doc:
        page_count = len(doc)
        for idx in range(page_count):
            page_num = idx + 1
            page = doc[idx]
            try:
                raw_text = (page.get_text("text") or "").strip()
            except Exception as exc:
                raw_text = ""
                logger.warning("PyMuPDF text extraction failed on page %s: %s", page_num, exc)

            has_images = len(page.get_images(full=False)) > 0
            needs_ocr = len(raw_text) < MIN_DIGITAL_TEXT_CHARS and (has_images or len(raw_text) < 20)

            img_filename = ""
            if render_all_pages or needs_ocr:
                try:
                    dpi = 200 if needs_ocr else 140
                    pix = page.get_pixmap(dpi=dpi)
                    img_path = get_page_image_path(document_id, page_num)
                    pix.save(str(img_path))
                    img_filename = img_path.name
                except Exception as exc:
                    logger.warning("Failed to render page %s image: %s", page_num, exc)

            if needs_ocr:
                scanned_count += 1
                img_path = get_page_image_path(document_id, page_num)
                if img_path.exists():
                    ocr_res = run_ocr_on_image(img_path)
                    img_filename = persist_page_image(document_id, page_num, img_path)
                    if ocr_res.success and ocr_res.text:
                        combined = ocr_res.text
                        if raw_text and raw_text not in ocr_res.text:
                            combined = f"{raw_text}\n{ocr_res.text}".strip()
                        pages.append(
                            ExtractedPageData(
                                page_number=page_num,
                                text=combined,
                                extraction_method="ocr_tesseract" if not raw_text else "hybrid",
                                is_scanned=True,
                                ocr_confidence=ocr_res.confidence,
                                image_filename=img_filename,
                                status="completed",
                            )
                        )
                    else:
                        pages.append(
                            ExtractedPageData(
                                page_number=page_num,
                                text=raw_text,
                                extraction_method="ocr_tesseract" if not raw_text else "pymupdf",
                                is_scanned=True,
                                ocr_confidence=None,
                                image_filename=img_filename,
                                status="failed" if not raw_text and not ocr_res.success else ("empty" if not raw_text else "completed"),
                                error_message=ocr_res.error,
                            )
                        )
                else:
                    pages.append(
                        ExtractedPageData(
                            page_number=page_num,
                            text=raw_text,
                            extraction_method="pymupdf",
                            is_scanned=True,
                            image_filename=img_filename,
                            status="failed",
                            error_message="Page image could not be rendered for OCR.",
                        )
                    )
            else:
                if img_filename:
                    persist_page_image(document_id, page_num, get_page_image_path(document_id, page_num))
                digital_count += 1
                pages.append(
                    ExtractedPageData(
                        page_number=page_num,
                        text=raw_text,
                        extraction_method="pymupdf",
                        is_scanned=False,
                        image_filename=img_filename,
                        status="completed" if raw_text else "empty",
                    )
                )

    if scanned_count > 0 and digital_count > 0:
        classification = "mixed"
    elif scanned_count > 0:
        classification = "scanned"
    else:
        classification = "digital"

    # Extract tables using pdfplumber for pages that are not purely failed.
    page_text_map = {p.page_number: p.text for p in pages}
    try:
        with pdfplumber.open(str(file_path)) as pdf:
            for idx, plumber_page in enumerate(pdf.pages):
                page_num = idx + 1
                page_text = page_text_map.get(page_num, "")
                raw_tables = plumber_page.extract_tables() or []
                for t_idx, raw_table in enumerate(raw_tables):
                    if not raw_table or len(raw_table) < 2:
                        continue
                    cleaned_rows = [[_clean_cell(c) for c in row] for row in raw_table if row]
                    cleaned_rows = [r for r in cleaned_rows if any(r)]
                    if len(cleaned_rows) < 2:
                        continue
                    headers = cleaned_rows[0]
                    data_rows = cleaned_rows[1:]
                    # If first row has only 1 populated cell, treat it as title and promote row 2 to headers.
                    title = ""
                    if sum(1 for c in headers if c) == 1 and len(data_rows) >= 2:
                        title = next(c for c in headers if c)
                        headers = data_rows[0]
                        data_rows = data_rows[1:]
                    if not title:
                        first_lines = [ln.strip() for ln in page_text.splitlines()[:8] if ln.strip()]
                        title = first_lines[0][:120] if first_lines else f"Table {t_idx + 1}"

                    unit_context = f"{title} {' '.join(headers)} {page_text[:600]}"
                    detected_unit, is_ambiguous = detect_unit(unit_context)
                    detected_currency = detect_currency(unit_context)
                    detected_years = _detect_table_years(headers, title)
                    needs_review, reason = _table_needs_review(headers, data_rows)
                    if is_ambiguous and not needs_review:
                        needs_review = True
                        reason = f"Ambiguous unit context detected: {detected_unit}"

                    tables.append(
                        ExtractedTableData(
                            page_number=page_num,
                            table_index=t_idx,
                            title=title,
                            headers=headers,
                            rows=data_rows,
                            detected_years=detected_years,
                            detected_unit=detected_unit,
                            detected_currency=detected_currency,
                            extraction_method="pdfplumber",
                            needs_review=needs_review,
                            review_reason=reason,
                        )
                    )
    except Exception as exc:
        logger.warning("pdfplumber table extraction error: %s", exc)

    combined_intro = "\n".join(p.text for p in pages[:3] if p.text)
    company_name, cin = _extract_metadata_hints(combined_intro)

    all_years: list[str] = []
    for t in tables:
        for y in t.detected_years:
            if y not in all_years:
                all_years.append(y)
    if not all_years:
        for match in re.findall(r"\bFY\s*20\d{2}(?:\s*-\s*\d{2,4})?\b", combined_intro, flags=re.I):
            fy = normalize_financial_year(match)
            if fy and fy not in all_years:
                all_years.append(fy)

    return PdfExtractionResult(
        page_count=page_count,
        classification=classification,
        pages=pages,
        tables=tables,
        company_name=company_name,
        cin=cin,
        detected_years=sorted(all_years),
    )
