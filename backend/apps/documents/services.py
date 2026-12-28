import logging
import shutil
import threading
from collections import defaultdict
from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from apps.core.storage import get_page_image_dir, get_upload_path, safe_remove_file
from apps.documents.models import (
    Document,
    DocumentChunk,
    DocumentPage,
    ExtractedTable,
    FinancialFact,
    ProcessingJob,
    WorkbookSheet,
)
from apps.financial.calculator import compare_fact_pair, compute_margin, sum_normalized_facts
from apps.financial.extractor import (
    extract_facts_from_pdf_table,
    extract_facts_from_sheet,
    extract_facts_from_text_page,
)
from apps.financial.metrics import CORE_SUMMARY_METRICS, EXPENSE_BREAKDOWN_KEYS
from apps.financial.normalizer import format_inr
from apps.processors.pdf_processor import extract_pdf
from apps.processors.spreadsheet_processor import extract_spreadsheet
from apps.retrieval.chunker import build_pdf_chunks, build_spreadsheet_chunks
from apps.retrieval.vector_store import delete_document_chunks, index_document_chunks

logger = logging.getLogger(__name__)


def _update_job(job: ProcessingJob, stage: str, progress: int, status: str | None = None, error: str = ""):
    job.stage = stage
    job.progress = progress
    if status:
        job.status = status
    if error:
        job.error_message = error
    if status in (ProcessingJob.Status.COMPLETED, ProcessingJob.Status.FAILED):
        job.completed_at = timezone.now()
    job.save()


def process_document_sync(document_id: str, job_id: str | None = None) -> Document:
    doc = Document.objects.get(id=document_id)
    if job_id:
        job = ProcessingJob.objects.get(id=job_id)
    else:
        job = ProcessingJob.objects.create(
            document=doc,
            status=ProcessingJob.Status.QUEUED,
            stage="queued",
            progress=0,
        )

    doc.status = Document.Status.PROCESSING
    doc.error_message = ""
    doc.save(update_fields=["status", "error_message", "updated_at"])

    job.status = ProcessingJob.Status.PROCESSING
    job.stage = "classification"
    job.progress = 10
    job.started_at = timezone.now()
    job.save()

    try:
        file_path = get_upload_path(doc.stored_filename)
        if not file_path.exists():
            raise FileNotFoundError("Stored document file could not be found.")

        if doc.file_type == "pdf":
            _process_pdf_document(doc, job, file_path)
        elif doc.file_type in ("xlsx", "xls", "csv"):
            _process_spreadsheet_document(doc, job, file_path)
        else:
            raise ValueError(f"Unsupported file type: {doc.file_type}")

        doc.status = Document.Status.COMPLETED
        doc.processed_at = timezone.now()
        doc.save()
        _update_job(job, "completed", 100, status=ProcessingJob.Status.COMPLETED)
        return doc
    except Exception as exc:
        logger.exception("Document processing failed for %s", document_id)
        safe_msg = str(exc) if isinstance(exc, (FileNotFoundError, ValueError)) else f"Processing failed: {type(exc).__name__}"
        doc.status = Document.Status.FAILED
        doc.error_message = safe_msg
        doc.save(update_fields=["status", "error_message", "updated_at"])
        _update_job(job, "failed", job.progress, status=ProcessingJob.Status.FAILED, error=safe_msg)
        return doc


def _clear_previous_extractions(doc: Document):
    doc.pages.all().delete()
    doc.sheets.all().delete()
    doc.tables.all().delete()
    doc.financial_facts.all().delete()
    doc.chunks.all().delete()
    delete_document_chunks(str(doc.id))


def _process_pdf_document(doc: Document, job: ProcessingJob, file_path):
    _update_job(job, "extraction_and_ocr", 25)
    result = extract_pdf(file_path, str(doc.id))

    _update_job(job, "tables_and_normalization", 60)
    with transaction.atomic():
        _clear_previous_extractions(doc)

        page_map: dict[int, DocumentPage] = {}
        for p in result.pages:
            page_obj = DocumentPage.objects.create(
                document=doc,
                page_number=p.page_number,
                text=p.text,
                extraction_method=p.extraction_method,
                is_scanned=p.is_scanned,
                ocr_confidence=p.ocr_confidence,
                image_filename=p.image_filename,
                char_count=len(p.text or ""),
                status=p.status,
                error_message=p.error_message,
            )
            page_map[p.page_number] = page_obj

        fact_records_count = 0
        years_seen = set(result.detected_years)
        table_pages_with_facts: set[int] = set()

        for t in result.tables:
            page_obj = page_map.get(t.page_number)
            table_obj = ExtractedTable.objects.create(
                document=doc,
                page=page_obj,
                page_number=t.page_number,
                table_index=t.table_index,
                title=t.title[:255],
                headers=t.headers,
                rows=t.rows,
                detected_years=t.detected_years,
                detected_unit=t.detected_unit[:64],
                detected_currency=t.detected_currency[:16],
                extraction_method=t.extraction_method,
                needs_review=t.needs_review,
                review_reason=t.review_reason[:255],
            )
            extracted_facts = extract_facts_from_pdf_table(
                headers=t.headers,
                rows=t.rows,
                page_number=t.page_number,
                table_unit=t.detected_unit,
                table_currency=t.detected_currency,
                table_years=t.detected_years,
                extraction_method=f"{t.extraction_method}_table",
            )
            if extracted_facts:
                table_pages_with_facts.add(t.page_number)
            for f in extracted_facts:
                if f.financial_year:
                    years_seen.add(f.financial_year)
                FinancialFact.objects.create(
                    document=doc,
                    page=page_obj,
                    table=table_obj,
                    metric_key=f.metric_key,
                    metric_label=f.metric_label,
                    financial_year=f.financial_year,
                    reporting_period=f.reporting_period,
                    original_value=f.original_value,
                    numeric_value=f.numeric_value,
                    original_unit=f.original_unit,
                    currency=f.currency,
                    normalized_value_inr=f.normalized_value_inr,
                    page_number=f.page_number,
                    source_excerpt=f.source_excerpt,
                    extraction_method=f.extraction_method,
                    verification_status=f.verification_status,
                    confidence=f.confidence,
                    notes=f.notes,
                )
                fact_records_count += 1

        # Fallback text-line scanning on pages without table-extracted facts
        for p in result.pages:
            if p.page_number in table_pages_with_facts or not p.text:
                continue
            page_obj = page_map.get(p.page_number)
            fallback_facts = extract_facts_from_text_page(
                text=p.text,
                page_number=p.page_number,
                default_years=sorted(years_seen),
                extraction_method="ocr_line_scan" if p.is_scanned else "text_line_scan",
            )
            for f in fallback_facts:
                if f.financial_year:
                    years_seen.add(f.financial_year)
                FinancialFact.objects.create(
                    document=doc,
                    page=page_obj,
                    metric_key=f.metric_key,
                    metric_label=f.metric_label,
                    financial_year=f.financial_year,
                    reporting_period=f.reporting_period,
                    original_value=f.original_value,
                    numeric_value=f.numeric_value,
                    original_unit=f.original_unit,
                    currency=f.currency,
                    normalized_value_inr=f.normalized_value_inr,
                    page_number=f.page_number,
                    source_excerpt=f.source_excerpt,
                    extraction_method=f.extraction_method,
                    verification_status=f.verification_status,
                    confidence=f.confidence,
                    notes=f.notes,
                )
                fact_records_count += 1

        chunk_records = build_pdf_chunks(result.pages, result.tables)
        chunk_objects = [
            DocumentChunk(
                document=doc,
                chunk_index=c.chunk_index,
                content=c.content,
                page_number=c.page_number,
                sheet_name="",
                cell_range="",
                source_type=c.source_type,
                metadata=c.metadata,
            )
            for c in chunk_records
        ]
        created_chunks = DocumentChunk.objects.bulk_create(chunk_objects)

        sorted_years = sorted(years_seen)
        doc.pdf_classification = result.classification
        doc.page_count = result.page_count
        doc.table_count = len(result.tables)
        doc.fact_count = fact_records_count
        doc.chunk_count = len(created_chunks)
        if result.company_name and not doc.company_name:
            doc.company_name = result.company_name[:255]
        if result.cin and not doc.cin:
            doc.cin = result.cin[:32]
        doc.available_years = sorted_years
        if sorted_years and not doc.financial_year:
            doc.financial_year = sorted_years[-1]

    _update_job(job, "indexing", 85)
    index_document_chunks(str(doc.id), created_chunks)


def _process_spreadsheet_document(doc: Document, job: ProcessingJob, file_path):
    _update_job(job, "extraction", 30)
    result = extract_spreadsheet(file_path, doc.file_type)

    _update_job(job, "normalization", 65)
    with transaction.atomic():
        _clear_previous_extractions(doc)

        years_seen = set(result.detected_years)
        fact_records_count = 0
        table_count = 0

        for s in result.sheets:
            sheet_obj = WorkbookSheet.objects.create(
                document=doc,
                sheet_index=s.sheet_index,
                sheet_name=s.sheet_name[:255],
                row_count=s.row_count,
                column_count=s.column_count,
                headers=s.headers,
                merged_cells=s.merged_cells,
                detected_unit=s.detected_unit[:64],
                detected_currency=s.detected_currency[:16],
                preview_rows=s.preview_rows,
                formulas=s.formulas,
                text_representation=s.text_representation[:100000],
            )
            if s.structured_rows:
                table_rows = [[c.value for c in row] for row in s.structured_rows[:200]]
                table_obj = ExtractedTable.objects.create(
                    document=doc,
                    sheet=sheet_obj,
                    sheet_name=s.sheet_name[:255],
                    table_index=s.sheet_index,
                    title=s.sheet_name[:255],
                    headers=s.headers,
                    rows=table_rows,
                    detected_years=s.detected_years,
                    detected_unit=s.detected_unit[:64],
                    detected_currency=s.detected_currency[:16],
                    extraction_method=f"{doc.file_type}_sheet",
                    needs_review=s.needs_review,
                    review_reason=s.review_reason[:255],
                )
                table_count += 1
            else:
                table_obj = None

            extracted_facts = extract_facts_from_sheet(s)
            for f in extracted_facts:
                if f.financial_year:
                    years_seen.add(f.financial_year)
                FinancialFact.objects.create(
                    document=doc,
                    sheet=sheet_obj,
                    table=table_obj,
                    metric_key=f.metric_key,
                    metric_label=f.metric_label,
                    financial_year=f.financial_year,
                    reporting_period=f.reporting_period,
                    original_value=f.original_value,
                    numeric_value=f.numeric_value,
                    original_unit=f.original_unit,
                    currency=f.currency,
                    normalized_value_inr=f.normalized_value_inr,
                    sheet_name=f.sheet_name,
                    cell_reference=f.cell_reference,
                    source_excerpt=f.source_excerpt,
                    extraction_method=f.extraction_method,
                    verification_status=f.verification_status,
                    confidence=f.confidence,
                    notes=f.notes,
                )
                fact_records_count += 1

        chunk_records = build_spreadsheet_chunks(result.sheets)
        chunk_objects = [
            DocumentChunk(
                document=doc,
                chunk_index=c.chunk_index,
                content=c.content,
                page_number=None,
                sheet_name=c.sheet_name[:255],
                cell_range=c.cell_range[:64],
                source_type=c.source_type,
                metadata=c.metadata,
            )
            for c in chunk_records
        ]
        created_chunks = DocumentChunk.objects.bulk_create(chunk_objects)

        sorted_years = sorted(years_seen)
        doc.pdf_classification = Document.PdfClassification.NOT_APPLICABLE
        doc.sheet_count = len(result.sheets)
        doc.table_count = table_count
        doc.fact_count = fact_records_count
        doc.chunk_count = len(created_chunks)
        if result.company_name and not doc.company_name:
            doc.company_name = result.company_name[:255]
        doc.available_years = sorted_years
        if sorted_years and not doc.financial_year:
            doc.financial_year = sorted_years[-1]

    _update_job(job, "indexing", 85)
    index_document_chunks(str(doc.id), created_chunks)


def start_document_processing_async(document_id: str) -> ProcessingJob:
    doc = Document.objects.get(id=document_id)
    doc.status = Document.Status.QUEUED
    doc.error_message = ""
    doc.save(update_fields=["status", "error_message", "updated_at"])

    job = ProcessingJob.objects.create(
        document=doc,
        status=ProcessingJob.Status.QUEUED,
        stage="queued",
        progress=0,
    )

    def _runner():
        from django.db import close_old_connections

        close_old_connections()
        try:
            process_document_sync(str(doc.id), str(job.id))
        finally:
            close_old_connections()

    thread = threading.Thread(target=_runner, daemon=True)
    thread.start()
    return job


def delete_document_and_artifacts(doc: Document) -> None:
    doc_id = str(doc.id)
    delete_document_chunks(doc_id)
    try:
        upload_path = get_upload_path(doc.stored_filename)
        safe_remove_file(upload_path)
    except Exception:
        logger.warning("Could not delete upload file for %s", doc_id)
    try:
        img_dir = get_page_image_dir(doc_id)
        if img_dir.exists():
            shutil.rmtree(img_dir, ignore_errors=True)
    except Exception:
        logger.warning("Could not delete page images for %s", doc_id)
    doc.delete()


def build_financial_summary(doc: Document) -> dict:
    facts = list(doc.financial_facts.all().order_by("metric_key", "-confidence", "financial_year"))
    years = sorted({f.financial_year for f in facts if f.financial_year} | set(doc.available_years or []))

    # Pick highest-confidence fact per (metric_key, year)
    best_by_metric_year: dict[str, dict[str, FinancialFact]] = defaultdict(dict)
    for f in facts:
        yr_key = f.financial_year or "unspecified"
        existing = best_by_metric_year[f.metric_key].get(yr_key)
        if existing is None or (f.normalized_value_inr is not None and existing.normalized_value_inr is None) or f.confidence > existing.confidence:
            best_by_metric_year[f.metric_key][yr_key] = f

    summary_cards = []
    for metric_key in CORE_SUMMARY_METRICS:
        year_map = best_by_metric_year.get(metric_key, {})
        if not year_map:
            continue
        sorted_yrs = sorted([y for y in year_map if y != "unspecified"])
        latest_yr = sorted_yrs[-1] if sorted_yrs else "unspecified"
        fact = year_map[latest_yr]
        prev_fact = year_map[sorted_yrs[-2]] if len(sorted_yrs) >= 2 else None
        yoy = compare_fact_pair(prev_fact, fact) if prev_fact else None
        summary_cards.append(
            {
                "metric_key": metric_key,
                "metric_label": fact.metric_label,
                "financial_year": fact.financial_year,
                "original_value": fact.original_value,
                "original_unit": fact.original_unit,
                "currency": fact.currency,
                "normalized_value_inr": str(fact.normalized_value_inr) if fact.normalized_value_inr is not None else None,
                "formatted_value": format_inr(fact.normalized_value_inr) if fact.normalized_value_inr is not None else f"{fact.original_value} {fact.original_unit}".strip(),
                "verification_status": fact.verification_status,
                "page_number": fact.page_number,
                "sheet_name": fact.sheet_name,
                "cell_reference": fact.cell_reference,
                "source_excerpt": fact.source_excerpt,
                "yoy": yoy,
            }
        )

    # Chart series: revenue & profit by financial year (actual extracted data only)
    yearly_series = []
    for yr in years:
        rev = best_by_metric_year.get("revenue", {}).get(yr)
        pat = best_by_metric_year.get("pat", {}).get(yr)
        pbt = best_by_metric_year.get("pbt", {}).get(yr)
        exp = best_by_metric_year.get("expenses", {}).get(yr)
        if any([rev, pat, pbt, exp]):
            yearly_series.append(
                {
                    "financial_year": yr,
                    "revenue_inr": float(rev.normalized_value_inr) if rev and rev.normalized_value_inr is not None else None,
                    "expenses_inr": float(exp.normalized_value_inr) if exp and exp.normalized_value_inr is not None else None,
                    "pbt_inr": float(pbt.normalized_value_inr) if pbt and pbt.normalized_value_inr is not None else None,
                    "pat_inr": float(pat.normalized_value_inr) if pat and pat.normalized_value_inr is not None else None,
                }
            )

    # Expense breakdown for latest year
    expense_breakdown = []
    latest_year = years[-1] if years else "unspecified"
    for key in EXPENSE_BREAKDOWN_KEYS:
        yr_map = best_by_metric_year.get(key, {})
        fact = yr_map.get(latest_year) or (next(iter(yr_map.values())) if yr_map else None)
        if fact and fact.normalized_value_inr is not None:
            expense_breakdown.append(
                {
                    "metric_key": key,
                    "label": fact.metric_label,
                    "financial_year": fact.financial_year,
                    "value_inr": float(fact.normalized_value_inr),
                    "formatted": format_inr(fact.normalized_value_inr),
                    "page_number": fact.page_number,
                    "sheet_name": fact.sheet_name,
                    "cell_reference": fact.cell_reference,
                }
            )

    # Year-over-year comparisons for all metrics with >= 2 years
    comparisons = []
    for metric_key, yr_map in best_by_metric_year.items():
        real_years = sorted([y for y in yr_map if y != "unspecified"])
        if len(real_years) >= 2:
            comparisons.append(compare_fact_pair(yr_map[real_years[-2]], yr_map[real_years[-1]]))

    # Deterministic net profit margin when both revenue and PAT exist for latest year
    margins = []
    if years:
        ly = years[-1]
        rev = best_by_metric_year.get("revenue", {}).get(ly)
        pat = best_by_metric_year.get("pat", {}).get(ly)
        if rev and pat and rev.normalized_value_inr is not None and pat.normalized_value_inr is not None and rev.currency == pat.currency:
            m = compute_margin(pat.normalized_value_inr, rev.normalized_value_inr, f"Net Profit Margin ({ly})")
            m["financial_year"] = ly
            margins.append(m)

    expense_facts_for_sum = [
        best_by_metric_year[k][latest_year]
        for k in EXPENSE_BREAKDOWN_KEYS
        if k in best_by_metric_year and latest_year in best_by_metric_year[k]
    ]
    operating_expense_sum = sum_normalized_facts(expense_facts_for_sum) if expense_facts_for_sum else None

    return {
        "document_id": str(doc.id),
        "available_years": years,
        "summary_cards": summary_cards,
        "yearly_series": yearly_series,
        "expense_breakdown": expense_breakdown,
        "operating_expense_sum": operating_expense_sum,
        "comparisons": comparisons,
        "margins": margins,
        "facts_count": len(facts),
        "tables_needing_review": doc.tables.filter(needs_review=True).count(),
    }
