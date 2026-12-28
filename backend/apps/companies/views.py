from rest_framework.response import Response
from rest_framework.views import APIView
from apps.companies.mca_provider import get_company_providers


class CompanySearchView(APIView):
    def get(self, request):
        query = (request.query_params.get("q") or "").strip()
        providers = get_company_providers()
        sources_info = [p.metadata() for p in providers]

        results = []
        if query:
            for provider in providers:
                if provider.is_available():
                    for item in provider.search(query):
                        results.append(
                            {
                                "name": item.name,
                                "cin": item.cin,
                                "source_type": item.source_type,
                                "source_label": item.source_label,
                                "retrieved_at": item.retrieved_at,
                                "document_ids": item.document_ids,
                                "available_years": sorted(item.available_years),
                                "status": item.status,
                                "is_live_data": item.source_type == "authorized_external",
                            }
                        )

        return Response(
            {
                "query": query,
                "results": results,
                "count": len(results),
                "data_sources": sources_info,
                "note": (
                    "Uploaded and cached documents are never labeled as live data. "
                    "External live MCA filing access requires an authorized API configuration."
                ),
            }
        )
