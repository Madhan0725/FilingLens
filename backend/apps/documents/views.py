from django.db.models import Q
from django.http import FileResponse, HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView
from apps.core.exceptions import AppError
from apps.core.security import validate_uploaded_file
from apps.core.storage import (
    read_page_image_bytes,
    read_upload_stream,
    save_uploaded_file,
)
from apps.documents.models import Document, DocumentPage, FinancialFact
from apps.documents.serializers import (
    DocumentDetailSerializer,
    DocumentListSerializer,
    DocumentPageSerializer,
    ExtractedTableSerializer,
    FinancialFactSerializer,
    ProcessingJobSerializer,
    WorkbookSheetSerializer,
)
from apps.documents.services import (
    build_financial_summary,
    delete_document_and_artifacts,
    process_document_sync,
    start_document_processing_async,
)


class DocumentListView(APIView):
    def get(self, request):
        qs = Document.objects.all()
        q = (request.query_params.get("q") or "").strip()
        if q:
            qs = qs.filter(
                Q(original_filename__icontains=q)
                | Q(company_name__icontains=q)
                | Q(cin__icontains=q)
                | Q(financial_year__icontains=q)
            )
        doc_status = (request.query_params.get("status") or "").strip()
        if doc_status:
            qs = qs.filter(status=doc_status)
        file_type = (request.query_params.get("file_type") or "").strip().lower()
        if file_type:
            qs = qs.filter(file_type=file_type)
        year = (request.query_params.get("year") or "").strip()
        if year:
            qs = qs.filter(Q(financial_year=year) | Q(available_years__contains=year))
        company = (request.query_params.get("company") or "").strip()
        if company:
            qs = qs.filter(company_name__icontains=company)

        serializer = DocumentListSerializer(qs, many=True)
        return Response({"documents": serializer.data, "count": qs.count()})


class DocumentSummaryView(APIView):
    def get(self, request):
        qs = Document.objects.all()
        total = qs.count()
        completed = qs.filter(status=Document.Status.COMPLETED).count()
        failed = qs.filter(status=Document.Status.FAILED).count()
        processing = qs.filter(
            status__in=[Document.Status.PROCESSING, Document.Status.QUEUED]
        ).count()
        reports = qs.filter(status=Document.Status.COMPLETED, fact_count__gt=0).count()
        recent = DocumentListSerializer(qs[:8], many=True).data
        return Response(
            {
                "total_documents": total,
                "processed_documents": completed,
                "processing_documents": processing,
                "failed_documents": failed,
                "available_financial_reports": reports,
                "total_extracted_facts": FinancialFact.objects.count(),
                "pdf_count": qs.filter(file_type="pdf").count(),
                "spreadsheet_count": qs.filter(file_type__in=["xlsx", "xls", "csv"]).count(),
                "recent_activity": recent,
            }
        )


class DocumentUploadView(APIView):
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        uploaded_file = request.FILES.get("file")
        safe_original, stored_name, file_type = validate_uploaded_file(uploaded_file)

        company_name = (request.data.get("company_name") or "").strip()[:255]
        financial_year = (request.data.get("financial_year") or "").strip()[:32]
        source_type = (request.data.get("source_type") or Document.SourceType.UPLOADED).strip()
        if source_type not in dict(Document.SourceType.choices):
            source_type = Document.SourceType.UPLOADED

        _, sha256_hash, total_bytes = save_uploaded_file(uploaded_file, stored_name)

        doc = Document.objects.create(
            original_filename=safe_original,
            stored_filename=stored_name,
            file_type=file_type,
            file_size=total_bytes,
            sha256_hash=sha256_hash,
            source_type=source_type,
            company_name=company_name,
            financial_year=financial_year,
            status=Document.Status.UPLOADED,
        )

        auto_process = str(request.data.get("auto_process", "true")).lower() in ("1", "true", "yes")
        sync_mode = str(request.data.get("sync", "false")).lower() in ("1", "true", "yes")

        job_data = None
        if auto_process:
            if sync_mode:
                doc = process_document_sync(str(doc.id))
                latest_job = doc.jobs.first()
                job_data = ProcessingJobSerializer(latest_job).data if latest_job else None
            else:
                job = start_document_processing_async(str(doc.id))
                doc.refresh_from_db()
                job_data = ProcessingJobSerializer(job).data

        data = DocumentDetailSerializer(doc).data
        if job_data:
            data["latest_job"] = job_data
        return Response(data, status=status.HTTP_201_CREATED)


class DocumentDetailView(APIView):
    def get(self, request, document_id):
        doc = get_object_or_404(Document, id=document_id)
        return Response(DocumentDetailSerializer(doc).data)

    def delete(self, request, document_id):
        doc = get_object_or_404(Document, id=document_id)
        delete_document_and_artifacts(doc)
        return Response(status=status.HTTP_204_NO_CONTENT)


class DocumentProcessView(APIView):
    def post(self, request, document_id):
        doc = get_object_or_404(Document, id=document_id)
        sync_mode = str(request.query_params.get("sync") or request.data.get("sync") or "false").lower() in (
            "1",
            "true",
            "yes",
        )
        if sync_mode:
            doc = process_document_sync(str(doc.id))
            job = doc.jobs.first()
            return Response(
                {
                    "document_id": str(doc.id),
                    "status": doc.status,
                    "job": ProcessingJobSerializer(job).data if job else None,
                    "error_message": doc.error_message,
                }
            )
        job = start_document_processing_async(str(doc.id))
        return Response(
            {
                "document_id": str(doc.id),
                "status": Document.Status.QUEUED,
                "job": ProcessingJobSerializer(job).data,
            },
            status=status.HTTP_202_ACCEPTED,
        )


class DocumentStatusView(APIView):
    def get(self, request, document_id):
        doc = get_object_or_404(Document, id=document_id)
        job = doc.jobs.first()
        return Response(
            {
                "document_id": str(doc.id),
                "status": doc.status,
                "error_message": doc.error_message,
                "pdf_classification": doc.pdf_classification,
                "page_count": doc.page_count,
                "sheet_count": doc.sheet_count,
                "table_count": doc.table_count,
                "fact_count": doc.fact_count,
                "chunk_count": doc.chunk_count,
                "job": ProcessingJobSerializer(job).data if job else None,
            }
        )


class DocumentFinancialsView(APIView):
    def get(self, request, document_id):
        doc = get_object_or_404(Document, id=document_id)
        summary = build_financial_summary(doc)
        facts = FinancialFactSerializer(doc.financial_facts.all(), many=True).data
        tables = ExtractedTableSerializer(doc.tables.all(), many=True).data
        summary["facts"] = facts
        summary["tables"] = tables
        summary["document"] = DocumentListSerializer(doc).data
        return Response(summary)


class DocumentPagesListView(APIView):
    def get(self, request, document_id):
        doc = get_object_or_404(Document, id=document_id)
        pages = DocumentPageSerializer(doc.pages.all(), many=True).data
        return Response({"document_id": str(doc.id), "pages": pages, "count": len(pages)})


class DocumentPageDetailView(APIView):
    def get(self, request, document_id, page_number):
        doc = get_object_or_404(Document, id=document_id)
        page = get_object_or_404(DocumentPage, document=doc, page_number=page_number)
        data = DocumentPageSerializer(page).data
        data["document_name"] = doc.original_filename
        data["tables"] = ExtractedTableSerializer(page.tables.all(), many=True).data
        data["facts"] = FinancialFactSerializer(page.facts.all(), many=True).data
        return Response(data)


class DocumentPageImageView(APIView):
    def get(self, request, document_id, page_number):
        doc = get_object_or_404(Document, id=document_id)
        get_object_or_404(DocumentPage, document=doc, page_number=page_number)
        img_bytes = read_page_image_bytes(str(doc.id), int(page_number))
        if img_bytes is None:
            raise AppError("Rendered page image is not available.", status_code=404)
        return HttpResponse(img_bytes, content_type="image/png")


class DocumentSheetsView(APIView):
    def get(self, request, document_id):
        doc = get_object_or_404(Document, id=document_id)
        sheets = WorkbookSheetSerializer(doc.sheets.all(), many=True).data
        return Response(
            {
                "document_id": str(doc.id),
                "document_name": doc.original_filename,
                "sheets": sheets,
                "count": len(sheets),
            }
        )


class DocumentFileDownloadView(APIView):
    def get(self, request, document_id):
        doc = get_object_or_404(Document, id=document_id)
        stream, exists = read_upload_stream(doc.stored_filename)
        if not exists:
            raise AppError("Stored document file is not available.", status_code=404)
        content_types = {
            "pdf": "application/pdf",
            "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "xls": "application/vnd.ms-excel",
            "csv": "text/csv",
        }
        response = FileResponse(
            stream,
            content_type=content_types.get(doc.file_type, "application/octet-stream"),
        )
        disposition = "inline" if doc.file_type == "pdf" else "attachment"
        response["Content-Disposition"] = f'{disposition}; filename="{doc.original_filename}"'
        return response
