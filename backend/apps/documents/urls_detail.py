from django.urls import path
from apps.documents.views import (
    DocumentDetailView,
    DocumentFileDownloadView,
    DocumentFinancialsView,
    DocumentPageDetailView,
    DocumentPageImageView,
    DocumentPagesListView,
    DocumentProcessView,
    DocumentSheetsView,
    DocumentStatusView,
    DocumentSummaryView,
    DocumentUploadView,
)

urlpatterns = [
    path("upload", DocumentUploadView.as_view(), name="document-upload"),
    path("summary", DocumentSummaryView.as_view(), name="document-summary"),
    path("<uuid:document_id>", DocumentDetailView.as_view(), name="document-detail"),
    path("<uuid:document_id>/process", DocumentProcessView.as_view(), name="document-process"),
    path("<uuid:document_id>/status", DocumentStatusView.as_view(), name="document-status"),
    path("<uuid:document_id>/financials", DocumentFinancialsView.as_view(), name="document-financials"),
    path("<uuid:document_id>/pages", DocumentPagesListView.as_view(), name="document-pages"),
    path("<uuid:document_id>/pages/<int:page_number>", DocumentPageDetailView.as_view(), name="document-page-detail"),
    path("<uuid:document_id>/pages/<int:page_number>/image", DocumentPageImageView.as_view(), name="document-page-image"),
    path("<uuid:document_id>/sheets", DocumentSheetsView.as_view(), name="document-sheets"),
    path("<uuid:document_id>/file", DocumentFileDownloadView.as_view(), name="document-file"),
]
