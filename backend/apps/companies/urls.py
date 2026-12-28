from django.urls import path
from apps.companies.views import CompanySearchView

urlpatterns = [
    path("search", CompanySearchView.as_view(), name="company-search"),
]
