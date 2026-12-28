import mimetypes
import re
import uuid
from pathlib import Path
from django.conf import settings
from apps.core.exceptions import AppError

ALLOWED_EXTENSIONS = {".pdf", ".xlsx", ".xls", ".csv"}

ALLOWED_MIME_TYPES = {
    ".pdf": {"application/pdf", "application/x-pdf", "application/octet-stream"},
    ".xlsx": {
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "application/octet-stream",
        "application/zip",
    },
    ".xls": {
        "application/vnd.ms-excel",
        "application/msexcel",
        "application/octet-stream",
        "application/cdfv2",
    },
    ".csv": {
        "text/csv",
        "application/csv",
        "text/plain",
        "application/vnd.ms-excel",
        "application/octet-stream",
    },
}

SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


def sanitize_original_filename(filename: str) -> str:
    base = Path(filename or "upload").name
    cleaned = SAFE_NAME_RE.sub("_", base).strip("._")
    if not cleaned:
        cleaned = "document"
    return cleaned[:200]


def get_file_extension(filename: str) -> str:
    return Path(filename or "").suffix.lower()


def validate_uploaded_file(uploaded_file) -> tuple[str, str, str]:
    if uploaded_file is None:
        raise AppError("No file provided.", status_code=400)

    original_name = Path(uploaded_file.name or "").name
    ext = get_file_extension(original_name)
    if ext not in ALLOWED_EXTENSIONS:
        raise AppError(
            f"Unsupported file type '{ext or 'unknown'}'. Allowed: .pdf, .xlsx, .xls, .csv.",
            status_code=400,
        )

    size = getattr(uploaded_file, "size", 0) or 0
    if size <= 0:
        raise AppError("Uploaded file is empty.", status_code=400)
    if size > settings.MAX_UPLOAD_SIZE:
        max_mb = round(settings.MAX_UPLOAD_SIZE / (1024 * 1024), 1)
        raise AppError(f"File exceeds maximum allowed size of {max_mb} MB.", status_code=413)

    content_type = (getattr(uploaded_file, "content_type", "") or "").split(";")[0].strip().lower()
    if not content_type:
        guessed, _ = mimetypes.guess_type(original_name)
        content_type = (guessed or "application/octet-stream").lower()

    if content_type not in ALLOWED_MIME_TYPES[ext]:
        raise AppError(
            f"MIME type '{content_type}' is not valid for '{ext}' files.",
            status_code=400,
        )

    head = uploaded_file.read(16)
    uploaded_file.seek(0)
    if ext == ".pdf" and not head.startswith(b"%PDF-"):
        raise AppError("Invalid PDF file header.", status_code=400)
    if ext == ".xlsx" and not head.startswith(b"PK\x03\x04"):
        raise AppError("Invalid XLSX archive header.", status_code=400)
    if ext == ".xls" and not (
        head.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1") or head.startswith(b"PK\x03\x04")
    ):
        raise AppError("Invalid XLS file header.", status_code=400)
    if ext == ".csv":
        if b"\x00" in head:
            raise AppError("CSV file appears to contain binary data.", status_code=400)

    safe_original = sanitize_original_filename(original_name)
    stored_name = f"{uuid.uuid4().hex}{ext}"
    return safe_original, stored_name, ext.lstrip(".")


def ensure_within_directory(base_dir: Path, target_path: Path) -> Path:
    resolved_base = base_dir.resolve()
    resolved_target = target_path.resolve()
    try:
        resolved_target.relative_to(resolved_base)
    except ValueError as exc:
        raise AppError("Invalid storage path.", status_code=400) from exc
    return resolved_target
