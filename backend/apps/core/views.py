import shutil
from pathlib import Path
import pytesseract
from django.conf import settings
from django.db import connection
from rest_framework.response import Response
from rest_framework.views import APIView
from apps.core.storage import check_storage_health


def _check_tesseract() -> dict:
    cmd = settings.TESSERACT_CMD or shutil.which("tesseract")
    if cmd and Path(cmd).exists():
        pytesseract.pytesseract.tesseract_cmd = cmd
        try:
            version = str(pytesseract.get_tesseract_version())
            return {"available": True, "version": version}
        except Exception:
            return {"available": False, "version": None}
    return {"available": False, "version": None}


def _check_vector_store() -> dict:
    if not settings.ENABLE_CHROMADB:
        return {"backend": "bm25_tfidf_hybrid", "available": True}
    try:
        import chromadb  # noqa: F401
        return {"backend": "chromadb", "available": True}
    except Exception:
        return {"backend": "bm25_tfidf_hybrid", "available": True}


class HealthCheckView(APIView):
    def get(self, request):
        db_ok = True
        db_engine = "postgresql" if "postgresql" in connection.vendor else connection.vendor
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
        except Exception:
            db_ok = False

        ocr = _check_tesseract()
        vector_store = _check_vector_store()
        storage = check_storage_health()

        return Response(
            {
                "status": "ok" if db_ok else "degraded",
                "database": {"connected": db_ok, "engine": db_engine},
                "storage": storage,
                "ocr": ocr,
                "ai": {
                    "provider": "groq",
                    "configured": bool(settings.GROQ_API_KEY and settings.GROQ_MODEL),
                    "model_configured": bool(settings.GROQ_MODEL),
                },
                "retrieval": vector_store,
                "supported_formats": ["pdf", "xlsx", "xls", "csv"],
            }
        )
