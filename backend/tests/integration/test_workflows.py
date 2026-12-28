import io
from decimal import Decimal
import openpyxl
import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image, ImageDraw, ImageFont
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet
from rest_framework.test import APIClient
from apps.ai.providers.base import LLMProvider, StructuredFinancialAnswer
from apps.ai.providers.groq_provider import INSUFFICIENT_MSG
from apps.core.security import sanitize_original_filename
from apps.documents.models import Document
from apps.documents.services import process_document_sync
from apps.qa.services import answer_question
from apps.retrieval.hybrid import hybrid_retrieve


class FakeLLMProvider(LLMProvider):
    provider_name = "mock_groq"

    def __init__(self, response: StructuredFinancialAnswer):
        self._response = response

    def is_configured(self) -> bool:
        return True

    def generate_structured_answer(self, system_prompt: str, user_prompt: str):
        return self._response, "mock-model"


def _build_digital_financial_pdf() -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=letter)
    styles = getSampleStyleSheet()
    elements = [
        Paragraph("ACME TECHNOLOGIES LIMITED", styles["Heading1"]),
        Paragraph("CIN: L12345KA2010PLC012345", styles["Normal"]),
        Paragraph("Statement of Profit and Loss (All amounts in INR lakhs)", styles["Heading2"]),
        Spacer(1, 12),
    ]
    data = [
        ["Particulars", "FY2024", "FY2025"],
        ["Revenue from operations", "100.00", "125.50"],
        ["Employee benefits expense", "25.00", "30.00"],
        ["Other expenses", "15.00", "20.00"],
        ["Total expenses", "40.00", "50.00"],
        ["Profit before tax", "60.00", "75.50"],
        ["Profit after tax", "45.00", "56.60"],
        ["Total assets", "300.00", "360.00"],
        ["Total liabilities", "120.00", "135.00"],
        ["Cash and cash equivalents", "22.50", "31.00"],
        ["Net cash generated from operating activities", "48.00", "62.00"],
    ]
    table = Table(data, colWidths=[260, 100, 100])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                ("GRID", (0, 0), (-1, -1), 0.75, colors.black),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(table)
    doc.build(elements)
    return buf.getvalue()


def _build_scanned_pdf() -> bytes:
    img = Image.new("RGB", (1400, 420), color="white")
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arial.ttf", 34)
    except OSError:
        font = ImageFont.load_default()
    draw.text((60, 50), "SCANNED ANNUAL REPORT FY2025", fill="black", font=font)
    draw.text((60, 130), "All amounts in INR crores", fill="black", font=font)
    draw.text((60, 210), "Revenue from operations: 250.00", fill="black", font=font)
    draw.text((60, 290), "Profit after tax: 42.50", fill="black", font=font)

    img_buf = io.BytesIO()
    img.save(img_buf, format="PNG")
    img_buf.seek(0)

    import pymupdf
    pdf = pymupdf.open()
    page = pdf.new_page(width=612, height=300)
    page.insert_image(page.rect, stream=img_buf.getvalue())
    out = pdf.tobytes()
    pdf.close()
    return out


def _build_multi_sheet_xlsx() -> bytes:
    wb = openpyxl.Workbook()
    ws_pl = wb.active
    ws_pl.title = "Profit and Loss"
    ws_pl.append(["Bharat Infra Limited"])
    ws_pl.append(["Amounts in INR lakhs"])
    ws_pl.append(["Particulars", "FY2024", "FY2025"])
    ws_pl.append(["Revenue from operations", 120.0, 150.5])
    ws_pl.append(["Employee benefits expense", 30.0, 38.0])
    ws_pl.append(["Other expenses", 20.0, 22.0])
    ws_pl.append(["Total expenses", "=SUM(B5:B6)", "=SUM(C5:C6)"])
    ws_pl.append(["Profit after tax", 42.0, 55.25])

    ws_bs = wb.create_sheet("Balance Sheet")
    ws_bs.append(["Amounts in INR crores"])
    ws_bs.append(["Particulars", "FY2024", "FY2025"])
    ws_bs.append(["Total assets", 80.0, 95.0])
    ws_bs.append(["Total liabilities", 35.0, 40.0])
    ws_bs.append(["Cash and cash equivalents", 10.5, 14.2])

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


@pytest.mark.django_db
def test_health_endpoint():
    client = APIClient()
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    assert res.data["database"]["connected"] is True
    assert "pdf" in res.data["supported_formats"]
    assert "xlsx" in res.data["supported_formats"]


@pytest.mark.django_db
def test_upload_security_validation():
    client = APIClient()
    # Unsupported extension
    bad_ext = SimpleUploadedFile("script.exe", b"MZ123", content_type="application/octet-stream")
    r1 = client.post("/api/v1/documents/upload", {"file": bad_ext}, format="multipart")
    assert r1.status_code == 400

    # Fake PDF header
    fake_pdf = SimpleUploadedFile("fake.pdf", b"not a real pdf", content_type="application/pdf")
    r2 = client.post("/api/v1/documents/upload", {"file": fake_pdf}, format="multipart")
    assert r2.status_code == 400

    # Path traversal filename sanitization
    assert ".." not in sanitize_original_filename("../../etc/passwd.pdf")
    assert "/" not in sanitize_original_filename("folder/sub/report.pdf")


@pytest.mark.django_db
def test_digital_pdf_end_to_end():
    client = APIClient()
    pdf_bytes = _build_digital_financial_pdf()
    uploaded = SimpleUploadedFile("acme_fy2025.pdf", pdf_bytes, content_type="application/pdf")
    res = client.post(
        "/api/v1/documents/upload",
        {"file": uploaded, "auto_process": "true", "sync": "true"},
        format="multipart",
    )
    assert res.status_code == 201
    doc_id = res.data["id"]
    assert res.data["status"] == "completed"
    assert res.data["pdf_classification"] == "digital"
    assert res.data["page_count"] == 1
    assert res.data["fact_count"] >= 6

    fin = client.get(f"/api/v1/documents/{doc_id}/financials")
    assert fin.status_code == 200
    assert "FY2024" in fin.data["available_years"]
    assert "FY2025" in fin.data["available_years"]

    rev_2025 = next(
        f for f in fin.data["facts"] if f["metric_key"] == "revenue" and f["financial_year"] == "FY2025"
    )
    assert Decimal(rev_2025["normalized_value_inr"]) == Decimal("12550000.0000")
    assert rev_2025["page_number"] == 1

    # YoY comparison must be calculated deterministically: (125.5 - 100)/100 = 25.50%
    rev_comp = next(c for c in fin.data["comparisons"] if c["metric_key"] == "revenue")
    assert rev_comp["compatible"] is True
    assert rev_comp["change"]["percentage_change"] == "25.50"

    # Page endpoint & rendered image endpoint
    page_res = client.get(f"/api/v1/documents/{doc_id}/pages/1")
    assert page_res.status_code == 200
    assert "ACME TECHNOLOGIES" in page_res.data["text"]
    img_res = client.get(f"/api/v1/documents/{doc_id}/pages/1/image")
    assert img_res.status_code == 200
    assert img_res["Content-Type"] == "image/png"

    # Company search marks uploaded docs as NOT live data
    search_res = client.get("/api/v1/companies/search?q=ACME")
    assert search_res.status_code == 200
    assert search_res.data["count"] >= 1
    assert search_res.data["results"][0]["is_live_data"] is False

    # Cleanup
    del_res = client.delete(f"/api/v1/documents/{doc_id}")
    assert del_res.status_code == 204
    assert Document.objects.filter(id=doc_id).count() == 0


@pytest.mark.django_db
def test_scanned_pdf_ocr_extraction():
    client = APIClient()
    scanned_bytes = _build_scanned_pdf()
    uploaded = SimpleUploadedFile("scanned_report.pdf", scanned_bytes, content_type="application/pdf")
    res = client.post(
        "/api/v1/documents/upload",
        {"file": uploaded, "auto_process": "true", "sync": "true"},
        format="multipart",
    )
    assert res.status_code == 201
    doc_id = res.data["id"]
    assert res.data["pdf_classification"] == "scanned"

    page_res = client.get(f"/api/v1/documents/{doc_id}/pages/1")
    assert page_res.status_code == 200
    assert page_res.data["is_scanned"] is True
    assert page_res.data["extraction_method"] == "ocr_tesseract"
    assert "250" in page_res.data["text"] or "SCANNED" in page_res.data["text"].upper()

    client.delete(f"/api/v1/documents/{doc_id}")


@pytest.mark.django_db
def test_excel_multisheet_and_cross_doc_rag():
    client = APIClient()
    # Upload multi-sheet XLSX
    xlsx_file = SimpleUploadedFile(
        "annual_financials.xlsx",
        _build_multi_sheet_xlsx(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    r_xlsx = client.post(
        "/api/v1/documents/upload",
        {"file": xlsx_file, "auto_process": "true", "sync": "true"},
        format="multipart",
    )
    assert r_xlsx.status_code == 201
    xlsx_id = r_xlsx.data["id"]
    assert r_xlsx.data["sheet_count"] == 2

    sheets_res = client.get(f"/api/v1/documents/{xlsx_id}/sheets")
    assert sheets_res.status_code == 200
    assert len(sheets_res.data["sheets"]) == 2
    pl_sheet = next(s for s in sheets_res.data["sheets"] if s["sheet_name"] == "Profit and Loss")
    assert len(pl_sheet["formulas"]) == 2

    fin_xlsx = client.get(f"/api/v1/documents/{xlsx_id}/financials")
    rev_cell = next(
        f
        for f in fin_xlsx.data["facts"]
        if f["metric_key"] == "revenue" and f["financial_year"] == "FY2025"
    )
    assert rev_cell["sheet_name"] == "Profit and Loss"
    assert rev_cell["cell_reference"] == "C4"
    assert Decimal(rev_cell["normalized_value_inr"]) == Decimal("15050000.0000")

    # Upload uncached formula check
    uncached = [
        f for f in fin_xlsx.data["facts"] if f["extraction_method"] == "spreadsheet_formula_uncached"
    ]
    assert len(uncached) >= 1
    assert uncached[0]["verification_status"] == "needs_review"

    # Upload CSV
    csv_bytes = b"Particulars,FY2024,FY2025\nRevenue from operations (INR lakhs),80.0,96.0\nProfit after tax (INR lakhs),12.0,15.0\n"
    csv_file = SimpleUploadedFile("summary.csv", csv_bytes, content_type="text/csv")
    r_csv = client.post(
        "/api/v1/documents/upload",
        {"file": csv_file, "auto_process": "true", "sync": "true"},
        format="multipart",
    )
    assert r_csv.status_code == 201
    csv_id = r_csv.data["id"]

    # Upload PDF
    pdf_file = SimpleUploadedFile(
        "acme.pdf", _build_digital_financial_pdf(), content_type="application/pdf"
    )
    r_pdf = client.post(
        "/api/v1/documents/upload",
        {"file": pdf_file, "auto_process": "true", "sync": "true"},
        format="multipart",
    )
    pdf_id = r_pdf.data["id"]

    # Cross-doc hybrid retrieval respects filters
    both_hits = hybrid_retrieve("revenue FY2025", document_ids=[xlsx_id, pdf_id], top_k=10)
    assert any(str(h.chunk.document_id) == xlsx_id for h in both_hits)
    assert any(str(h.chunk.document_id) == pdf_id for h in both_hits)

    only_xlsx = hybrid_retrieve("revenue FY2025", document_ids=[xlsx_id], top_k=5)
    assert all(str(h.chunk.document_id) == xlsx_id for h in only_xlsx)

    # Full Q&A flow with mocked LLM returning valid citation
    mock_llm = FakeLLMProvider(
        StructuredFinancialAnswer(
            answer="Revenue in FY2025 was 150.5 INR lakhs (₹1.51 Cr).",
            answer_type="calculated",
            insufficient_evidence=False,
            cited_evidence=[{"evidence_id": "E1", "reason": "Excel cell citation"}],
        )
    )
    qa = answer_question("Compare revenue between FY2024 and FY2025", document_ids=[xlsx_id], provider=mock_llm)
    assert qa["verification_status"] in ("calculated", "extracted", "partially_verified")
    assert len(qa["calculations"]) >= 1
    assert len(qa["evidence"]) == 1
    assert qa["evidence"][0]["sheet_name"] == "Profit and Loss"

    # Unsupported question
    mock_unsup = FakeLLMProvider(
        StructuredFinancialAnswer(
            answer=INSUFFICIENT_MSG,
            answer_type="insufficient_evidence",
            insufficient_evidence=True,
            cited_evidence=[],
        )
    )
    qa_unsup = answer_question("What is the CEO's favorite food?", document_ids=[xlsx_id], provider=mock_unsup)
    assert qa_unsup["verification_status"] == "unsupported"
    assert qa_unsup["answer"] == INSUFFICIENT_MSG

    # Cleanup
    client.delete(f"/api/v1/documents/{xlsx_id}")
    client.delete(f"/api/v1/documents/{csv_id}")
    client.delete(f"/api/v1/documents/{pdf_id}")
