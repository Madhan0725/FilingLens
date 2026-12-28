from django.contrib import admin
from django.urls import include, path
from apps.core.views import HealthCheckView

api_v1_patterns = [
    path("health", HealthCheckView.as_view(), name="health"),
    path("documents", include("apps.documents.urls")),
    path("documents/", include("apps.documents.urls_detail")),
    path("questions/", include("apps.qa.urls")),
    path("companies/", include("apps.companies.urls")),
]

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/", include(api_v1_patterns)),
]
