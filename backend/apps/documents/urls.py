from django.urls import path
from apps.documents.views import DocumentListView

urlpatterns = [
    path("", DocumentListView.as_view(), name="document-list"),
]
