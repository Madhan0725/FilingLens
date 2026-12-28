import uuid
from django.db import models


class Document(models.Model):
    class FileType(models.TextChoices):
        PDF = "pdf", "PDF"
        XLSX = "xlsx", "XLSX"
        XLS = "xls", "XLS"
        CSV = "csv", "CSV"

    class Status(models.TextChoices):
        UPLOADED = "uploaded", "Uploaded"
        QUEUED = "queued", "Queued"
        PROCESSING = "processing", "Processing"
        COMPLETED = "completed", "Completed"
        FAILED = "failed", "Failed"

    class PdfClassification(models.TextChoices):
        DIGITAL = "digital", "Digital"
        SCANNED = "scanned", "Scanned"
        MIXED = "mixed", "Mixed"
        NOT_APPLICABLE = "not_applicable", "Not Applicable"

    class SourceType(models.TextChoices):
        UPLOADED = "uploaded", "User Uploaded"
        AUTHORIZED_EXTERNAL = "authorized_external", "Authorized External"
        CACHED_EXTERNAL = "cached_external", "Cached External"
        SAMPLE = "sample", "Sample Document"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    original_filename = models.CharField(max_length=255)
    stored_filename = models.CharField(max_length=255, unique=True)
    file_type = models.CharField(max_length=10, choices=FileType.choices, db_index=True)
    file_size = models.BigIntegerField()
    sha256_hash = models.CharField(max_length=64, db_index=True)
    source_type = models.CharField(
        max_length=32, choices=SourceType.choices, default=SourceType.UPLOADED, db_index=True
    )
    retrieved_at = models.DateTimeField(null=True, blank=True)
    company_name = models.CharField(max_length=255, blank=True, db_index=True)
    cin = models.CharField(max_length=32, blank=True, db_index=True)
    financial_year = models.CharField(max_length=32, blank=True, db_index=True)
    available_years = models.JSONField(default=list, blank=True)
    pdf_classification = models.CharField(
        max_length=20,
        choices=PdfClassification.choices,
        default=PdfClassification.NOT_APPLICABLE,
    )
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.UPLOADED, db_index=True
    )
    error_message = models.TextField(blank=True)
    page_count = models.PositiveIntegerField(default=0)
    sheet_count = models.PositiveIntegerField(default=0)
    table_count = models.PositiveIntegerField(default=0)
    fact_count = models.PositiveIntegerField(default=0)
    chunk_count = models.PositiveIntegerField(default=0)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)
    processed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "-created_at"], name="doc_status_created_idx"),
            models.Index(fields=["file_type", "status", "-created_at"], name="doc_type_status_created_idx"),
            models.Index(
                fields=["created_at"],
                condition=models.Q(status="completed", fact_count__gt=0),
                name="doc_ready_reports_idx",
            ),
            models.Index(
                fields=["company_name"],
                condition=~models.Q(company_name=""),
                name="doc_nonempty_company_idx",
            ),
        ]

    def __str__(self):
        return f"{self.original_filename} ({self.status})"


class ProcessingJob(models.Model):
    class Status(models.TextChoices):
        QUEUED = "queued", "Queued"
        PROCESSING = "processing", "Processing"
        COMPLETED = "completed", "Completed"
        FAILED = "failed", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="jobs")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.QUEUED, db_index=True)
    stage = models.CharField(max_length=64, default="queued")
    progress = models.PositiveIntegerField(default=0)
    error_message = models.TextField(blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["document", "-created_at"], name="job_doc_created_idx"),
        ]


class DocumentPage(models.Model):
    class Status(models.TextChoices):
        COMPLETED = "completed", "Completed"
        FAILED = "failed", "Failed"
        EMPTY = "empty", "Empty"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="pages")
    page_number = models.PositiveIntegerField()
    text = models.TextField(blank=True)
    extraction_method = models.CharField(max_length=32, default="pymupdf")
    is_scanned = models.BooleanField(default=False)
    ocr_confidence = models.FloatField(null=True, blank=True)
    image_filename = models.CharField(max_length=128, blank=True)
    char_count = models.PositiveIntegerField(default=0)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.COMPLETED)
    error_message = models.TextField(blank=True)

    class Meta:
        ordering = ["page_number"]
        constraints = [
            models.UniqueConstraint(fields=["document", "page_number"], name="unique_doc_page")
        ]


class WorkbookSheet(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="sheets")
    sheet_index = models.PositiveIntegerField()
    sheet_name = models.CharField(max_length=255)
    row_count = models.PositiveIntegerField(default=0)
    column_count = models.PositiveIntegerField(default=0)
    headers = models.JSONField(default=list, blank=True)
    merged_cells = models.JSONField(default=list, blank=True)
    detected_unit = models.CharField(max_length=64, blank=True)
    detected_currency = models.CharField(max_length=16, blank=True)
    preview_rows = models.JSONField(default=list, blank=True)
    formulas = models.JSONField(default=list, blank=True)
    text_representation = models.TextField(blank=True)

    class Meta:
        ordering = ["sheet_index"]
        constraints = [
            models.UniqueConstraint(fields=["document", "sheet_name"], name="unique_doc_sheet")
        ]


class ExtractedTable(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="tables")
    page = models.ForeignKey(DocumentPage, on_delete=models.CASCADE, null=True, blank=True, related_name="tables")
    sheet = models.ForeignKey(WorkbookSheet, on_delete=models.CASCADE, null=True, blank=True, related_name="tables")
    page_number = models.PositiveIntegerField(null=True, blank=True)
    sheet_name = models.CharField(max_length=255, blank=True)
    table_index = models.PositiveIntegerField(default=0)
    title = models.CharField(max_length=255, blank=True)
    headers = models.JSONField(default=list, blank=True)
    rows = models.JSONField(default=list, blank=True)
    detected_years = models.JSONField(default=list, blank=True)
    detected_unit = models.CharField(max_length=64, blank=True)
    detected_currency = models.CharField(max_length=16, blank=True)
    extraction_method = models.CharField(max_length=32, default="pdfplumber")
    needs_review = models.BooleanField(default=False)
    review_reason = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["page_number", "sheet_name", "table_index"]
        indexes = [
            models.Index(
                fields=["document"],
                condition=models.Q(needs_review=True),
                name="table_needs_review_idx",
            ),
        ]


class FinancialFact(models.Model):
    class VerificationStatus(models.TextChoices):
        EXTRACTED = "extracted", "Extracted"
        VERIFIED = "verified", "Verified"
        AMBIGUOUS = "ambiguous", "Ambiguous"
        NEEDS_REVIEW = "needs_review", "Needs Review"
        UNAVAILABLE = "unavailable", "Unavailable"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="financial_facts")
    page = models.ForeignKey(DocumentPage, on_delete=models.SET_NULL, null=True, blank=True, related_name="facts")
    sheet = models.ForeignKey(WorkbookSheet, on_delete=models.SET_NULL, null=True, blank=True, related_name="facts")
    table = models.ForeignKey(ExtractedTable, on_delete=models.SET_NULL, null=True, blank=True, related_name="facts")
    metric_key = models.CharField(max_length=64, db_index=True)
    metric_label = models.CharField(max_length=255)
    financial_year = models.CharField(max_length=32, blank=True, db_index=True)
    reporting_period = models.CharField(max_length=64, blank=True)
    original_value = models.CharField(max_length=128)
    numeric_value = models.DecimalField(max_digits=28, decimal_places=6, null=True, blank=True)
    original_unit = models.CharField(max_length=64, blank=True)
    currency = models.CharField(max_length=16, default="INR")
    normalized_value_inr = models.DecimalField(max_digits=30, decimal_places=4, null=True, blank=True)
    normalized_unit = models.CharField(max_length=32, default="INR")
    page_number = models.PositiveIntegerField(null=True, blank=True)
    sheet_name = models.CharField(max_length=255, blank=True)
    cell_reference = models.CharField(max_length=32, blank=True)
    source_excerpt = models.TextField(blank=True)
    extraction_method = models.CharField(max_length=48)
    verification_status = models.CharField(
        max_length=20,
        choices=VerificationStatus.choices,
        default=VerificationStatus.EXTRACTED,
        db_index=True,
    )
    confidence = models.FloatField(default=0.0)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["metric_key", "financial_year", "page_number", "sheet_name"]
        indexes = [
            models.Index(fields=["document", "metric_key", "financial_year"]),
            models.Index(
                fields=["document", "metric_key", "-confidence", "financial_year"],
                name="fact_doc_metric_conf_yr_idx",
            ),
            models.Index(
                fields=["document", "metric_key", "financial_year"],
                condition=models.Q(normalized_value_inr__isnull=False),
                name="fact_doc_norm_val_idx",
            ),
        ]


class DocumentChunk(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="chunks")
    chunk_index = models.PositiveIntegerField()
    content = models.TextField()
    page_number = models.PositiveIntegerField(null=True, blank=True)
    sheet_name = models.CharField(max_length=255, blank=True)
    cell_range = models.CharField(max_length=64, blank=True)
    source_type = models.CharField(max_length=32, default="page_text")
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["chunk_index"]
        indexes = [
            models.Index(fields=["document", "page_number"]),
            models.Index(fields=["document", "chunk_index"], name="chunk_doc_idx"),
        ]
