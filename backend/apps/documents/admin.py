from django.contrib import admin
from apps.documents.models import (
    Document,
    DocumentChunk,
    DocumentPage,
    ExtractedTable,
    FinancialFact,
    ProcessingJob,
    WorkbookSheet,
)

admin.site.register(Document)
admin.site.register(ProcessingJob)
admin.site.register(DocumentPage)
admin.site.register(WorkbookSheet)
admin.site.register(ExtractedTable)
admin.site.register(FinancialFact)
admin.site.register(DocumentChunk)
