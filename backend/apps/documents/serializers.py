from rest_framework import serializers
from apps.documents.models import (
    Document,
    DocumentPage,
    ExtractedTable,
    FinancialFact,
    ProcessingJob,
    WorkbookSheet,
)


class ProcessingJobSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProcessingJob
        fields = [
            "id",
            "status",
            "stage",
            "progress",
            "error_message",
            "started_at",
            "completed_at",
            "created_at",
        ]


class DocumentListSerializer(serializers.ModelSerializer):
    class Meta:
        model = Document
        fields = [
            "id",
            "original_filename",
            "file_type",
            "file_size",
            "source_type",
            "retrieved_at",
            "company_name",
            "cin",
            "financial_year",
            "available_years",
            "pdf_classification",
            "status",
            "error_message",
            "page_count",
            "sheet_count",
            "table_count",
            "fact_count",
            "chunk_count",
            "created_at",
            "updated_at",
            "processed_at",
        ]


class DocumentDetailSerializer(DocumentListSerializer):
    latest_job = serializers.SerializerMethodField()

    class Meta(DocumentListSerializer.Meta):
        fields = DocumentListSerializer.Meta.fields + ["sha256_hash", "metadata", "latest_job"]

    def get_latest_job(self, obj):
        job = obj.jobs.first()
        return ProcessingJobSerializer(job).data if job else None


class DocumentPageSerializer(serializers.ModelSerializer):
    image_url = serializers.SerializerMethodField()

    class Meta:
        model = DocumentPage
        fields = [
            "id",
            "page_number",
            "text",
            "extraction_method",
            "is_scanned",
            "ocr_confidence",
            "image_url",
            "char_count",
            "status",
            "error_message",
        ]

    def get_image_url(self, obj):
        if obj.image_filename:
            return f"/api/v1/documents/{obj.document_id}/pages/{obj.page_number}/image"
        return None


class WorkbookSheetSerializer(serializers.ModelSerializer):
    class Meta:
        model = WorkbookSheet
        fields = [
            "id",
            "sheet_index",
            "sheet_name",
            "row_count",
            "column_count",
            "headers",
            "merged_cells",
            "detected_unit",
            "detected_currency",
            "preview_rows",
            "formulas",
        ]


class ExtractedTableSerializer(serializers.ModelSerializer):
    class Meta:
        model = ExtractedTable
        fields = [
            "id",
            "page_number",
            "sheet_name",
            "table_index",
            "title",
            "headers",
            "rows",
            "detected_years",
            "detected_unit",
            "detected_currency",
            "extraction_method",
            "needs_review",
            "review_reason",
        ]


class FinancialFactSerializer(serializers.ModelSerializer):
    numeric_value = serializers.CharField(allow_null=True)
    normalized_value_inr = serializers.CharField(allow_null=True)

    class Meta:
        model = FinancialFact
        fields = [
            "id",
            "metric_key",
            "metric_label",
            "financial_year",
            "reporting_period",
            "original_value",
            "numeric_value",
            "original_unit",
            "currency",
            "normalized_value_inr",
            "normalized_unit",
            "page_number",
            "sheet_name",
            "cell_reference",
            "source_excerpt",
            "extraction_method",
            "verification_status",
            "confidence",
            "notes",
        ]
