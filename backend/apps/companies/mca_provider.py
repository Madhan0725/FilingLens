from django.conf import settings
from django.db.models import Q
from apps.companies.providers import CompanyDataProvider, CompanyResult
from apps.documents.models import Document


class UploadedDocumentsCompanyProvider(CompanyDataProvider):
    provider_id = "local_uploaded_documents"
    source_type = "uploaded"

    def is_available(self) -> bool:
        return True

    def search(self, query: str) -> list[CompanyResult]:
        qs = Document.objects.exclude(company_name="").filter(
            Q(company_name__icontains=query) | Q(cin__icontains=query) | Q(original_filename__icontains=query)
        )
        grouped: dict[str, CompanyResult] = {}
        for doc in qs:
            key = doc.cin or doc.company_name.lower()
            source_label = {
                "uploaded": "User Uploaded Document",
                "authorized_external": "Authorized External Filing",
                "cached_external": "Cached External Filing",
                "sample": "Sample Document",
            }.get(doc.source_type, doc.source_type)

            if key not in grouped:
                grouped[key] = CompanyResult(
                    name=doc.company_name or doc.original_filename,
                    cin=doc.cin,
                    source_type=doc.source_type,
                    source_label=source_label,
                    retrieved_at=doc.retrieved_at.isoformat() if doc.retrieved_at else doc.created_at.isoformat(),
                    document_ids=[str(doc.id)],
                    available_years=list(doc.available_years or []),
                    status="available",
                )
            else:
                entry = grouped[key]
                entry.document_ids.append(str(doc.id))
                for y in doc.available_years or []:
                    if y not in entry.available_years:
                        entry.available_years.append(y)
        return list(grouped.values())

    def metadata(self) -> dict:
        return {
            "provider_id": self.provider_id,
            "name": "Uploaded Documents Index",
            "source_type": "uploaded",
            "live_data": False,
            "configured": True,
            "description": "Searches companies identified inside documents uploaded to this FilingLens AI workspace.",
        }


class McaAuthorizedProvider(CompanyDataProvider):
    provider_id = "mca_authorized_api"
    source_type = "authorized_external"

    def is_available(self) -> bool:
        return bool(settings.MCA_API_BASE_URL and settings.MCA_API_KEY)

    def search(self, query: str) -> list[CompanyResult]:
        if not self.is_available():
            return []
        return []

    def metadata(self) -> dict:
        return {
            "provider_id": self.provider_id,
            "name": "MCA / Authorized Corporate Registry API",
            "source_type": "authorized_external",
            "live_data": True,
            "configured": self.is_available(),
            "access_notes": (
                "Official MCA v3 portal requires registered user authentication, CAPTCHA verification, "
                "and per-document viewing fees (Rs. 100/company under MCA public inspection rules). "
                "No unrestricted free public MCA filing-download REST API exists. "
                "FilingLens AI never scrapes restricted portals or bypasses CAPTCHA/auth/payment controls. "
                "Configure MCA_API_BASE_URL and MCA_API_KEY to connect an authorized licensed data provider."
            ),
            "terms": "Subject to official MCA terms of use and API provider licensing.",
            "rate_limits": "Provider-dependent.",
        }


def get_company_providers() -> list[CompanyDataProvider]:
    return [UploadedDocumentsCompanyProvider(), McaAuthorizedProvider()]
