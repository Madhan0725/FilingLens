import hashlib
from pathlib import Path
from django.conf import settings
from apps.core.security import ensure_within_directory


def save_uploaded_file(uploaded_file, stored_name: str) -> tuple[Path, str, int]:
    target = ensure_within_directory(settings.UPLOAD_DIR, settings.UPLOAD_DIR / stored_name)
    hasher = hashlib.sha256()
    total_bytes = 0
    with open(target, "wb") as dest:
        for chunk in uploaded_file.chunks():
            dest.write(chunk)
            hasher.update(chunk)
            total_bytes += len(chunk)
    return target, hasher.hexdigest(), total_bytes


def get_upload_path(stored_name: str) -> Path:
    return ensure_within_directory(settings.UPLOAD_DIR, settings.UPLOAD_DIR / stored_name)


def get_page_image_dir(document_id: str) -> Path:
    path = ensure_within_directory(settings.PAGE_IMAGES_DIR, settings.PAGE_IMAGES_DIR / str(document_id))
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_page_image_path(document_id: str, page_number: int) -> Path:
    base = get_page_image_dir(document_id)
    return ensure_within_directory(base, base / f"page_{page_number:04d}.png")


def safe_remove_file(path: Path | None) -> None:
    if path and path.exists() and path.is_file():
        path.unlink(missing_ok=True)
