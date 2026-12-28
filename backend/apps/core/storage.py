import hashlib
import io
import logging
import shutil
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, Optional
from django.conf import settings
from apps.core.security import ensure_within_directory

logger = logging.getLogger(__name__)

_s3_client = None


def is_s3_enabled() -> bool:
    return bool(
        settings.S3_BUCKET_NAME
        and settings.S3_ACCESS_KEY_ID
        and settings.S3_SECRET_ACCESS_KEY
    )


def _get_s3_client():
    global _s3_client
    if _s3_client is not None:
        return _s3_client
    import boto3
    from botocore.config import Config

    kwargs = {
        "aws_access_key_id": settings.S3_ACCESS_KEY_ID,
        "aws_secret_access_key": settings.S3_SECRET_ACCESS_KEY,
        "region_name": settings.S3_REGION or "us-east-1",
        "config": Config(s3={"addressing_style": "path"}, signature_version="s3v4"),
    }
    if settings.S3_ENDPOINT_URL:
        kwargs["endpoint_url"] = settings.S3_ENDPOINT_URL
    _s3_client = boto3.client("s3", **kwargs)
    return _s3_client


def _upload_key(stored_name: str) -> str:
    return f"uploads/{stored_name}"


def _page_image_key(document_id: str, page_number: int) -> str:
    return f"page_images/{document_id}/page_{page_number:04d}.png"


def save_uploaded_file(uploaded_file, stored_name: str) -> tuple[str, str, int]:
    """Stores uploaded file in S3 object storage or local disk.
    Returns (storage_ref, sha256_hash, total_bytes).
    """
    hasher = hashlib.sha256()
    total_bytes = 0

    if is_s3_enabled():
        buf = io.BytesIO()
        for chunk in uploaded_file.chunks():
            buf.write(chunk)
            hasher.update(chunk)
            total_bytes += len(chunk)
        buf.seek(0)
        key = _upload_key(stored_name)
        _get_s3_client().upload_fileobj(
            buf,
            settings.S3_BUCKET_NAME,
            key,
            ExtraArgs={"ContentType": getattr(uploaded_file, "content_type", None) or "application/octet-stream"},
        )
        return f"s3://{settings.S3_BUCKET_NAME}/{key}", hasher.hexdigest(), total_bytes

    target = ensure_within_directory(settings.UPLOAD_DIR, settings.UPLOAD_DIR / stored_name)
    with open(target, "wb") as dest:
        for chunk in uploaded_file.chunks():
            dest.write(chunk)
            hasher.update(chunk)
            total_bytes += len(chunk)
    return str(target), hasher.hexdigest(), total_bytes


def get_upload_path(stored_name: str) -> Path:
    return ensure_within_directory(settings.UPLOAD_DIR, settings.UPLOAD_DIR / stored_name)


@contextmanager
def open_upload_local_path(stored_name: str) -> Iterator[Path]:
    """Yields a local Path to the uploaded file (downloads from S3 to temp if needed)."""
    if is_s3_enabled():
        suffix = Path(stored_name).suffix
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
        tmp_path = Path(tmp.name)
        tmp.close()
        try:
            _get_s3_client().download_file(
                settings.S3_BUCKET_NAME, _upload_key(stored_name), str(tmp_path)
            )
            yield tmp_path
        finally:
            safe_remove_file(tmp_path)
        return

    local_path = get_upload_path(stored_name)
    if not local_path.exists():
        raise FileNotFoundError("Stored document file could not be found.")
    yield local_path


def read_upload_stream(stored_name: str) -> tuple[io.BytesIO, bool]:
    """Returns (stream, exists)."""
    if is_s3_enabled():
        try:
            buf = io.BytesIO()
            _get_s3_client().download_fileobj(
                settings.S3_BUCKET_NAME, _upload_key(stored_name), buf
            )
            buf.seek(0)
            return buf, True
        except Exception as exc:
            logger.warning("Failed to fetch upload %s from S3: %s", stored_name, exc)
            return io.BytesIO(), False

    path = get_upload_path(stored_name)
    if not path.exists():
        return io.BytesIO(), False
    return io.BytesIO(path.read_bytes()), True


def get_page_image_dir(document_id: str) -> Path:
    path = ensure_within_directory(
        settings.PAGE_IMAGES_DIR, settings.PAGE_IMAGES_DIR / str(document_id)
    )
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_page_image_path(document_id: str, page_number: int) -> Path:
    base = get_page_image_dir(document_id)
    return ensure_within_directory(base, base / f"page_{page_number:04d}.png")


def persist_page_image(document_id: str, page_number: int, local_image_path: Path) -> str:
    """Uploads rendered PNG to S3 if configured and cleans local temp PNG."""
    filename = local_image_path.name
    if is_s3_enabled():
        key = _page_image_key(document_id, page_number)
        with open(local_image_path, "rb") as fh:
            _get_s3_client().upload_fileobj(
                fh,
                settings.S3_BUCKET_NAME,
                key,
                ExtraArgs={"ContentType": "image/png"},
            )
        safe_remove_file(local_image_path)
    return filename


def read_page_image_bytes(document_id: str, page_number: int) -> Optional[bytes]:
    if is_s3_enabled():
        try:
            buf = io.BytesIO()
            _get_s3_client().download_fileobj(
                settings.S3_BUCKET_NAME,
                _page_image_key(document_id, page_number),
                buf,
            )
            return buf.getvalue()
        except Exception as exc:
            logger.warning(
                "Failed to fetch page image %s/%s from S3: %s",
                document_id,
                page_number,
                exc,
            )
            return None

    img_path = get_page_image_path(str(document_id), int(page_number))
    if not img_path.exists():
        return None
    return img_path.read_bytes()


def delete_document_storage(document_id: str, stored_filename: str) -> None:
    if is_s3_enabled():
        client = _get_s3_client()
        try:
            client.delete_object(
                Bucket=settings.S3_BUCKET_NAME, Key=_upload_key(stored_filename)
            )
        except Exception as exc:
            logger.warning("Could not delete S3 object %s: %s", stored_filename, exc)
        try:
            prefix = f"page_images/{document_id}/"
            resp = client.list_objects_v2(Bucket=settings.S3_BUCKET_NAME, Prefix=prefix)
            objs = [{"Key": obj["Key"]} for obj in resp.get("Contents", [])]
            if objs:
                client.delete_objects(
                    Bucket=settings.S3_BUCKET_NAME, Delete={"Objects": objs}
                )
        except Exception as exc:
            logger.warning("Could not delete S3 page images for %s: %s", document_id, exc)

    try:
        safe_remove_file(get_upload_path(stored_filename))
    except Exception:
        pass
    try:
        img_dir = get_page_image_dir(document_id)
        if img_dir.exists():
            shutil.rmtree(img_dir, ignore_errors=True)
    except Exception:
        pass


def check_storage_health() -> dict:
    if is_s3_enabled():
        try:
            _get_s3_client().head_bucket(Bucket=settings.S3_BUCKET_NAME)
            return {
                "backend": "s3_compatible",
                "persistent": True,
                "connected": True,
                "bucket": settings.S3_BUCKET_NAME,
            }
        except Exception:
            return {
                "backend": "s3_compatible",
                "persistent": True,
                "connected": False,
                "bucket": settings.S3_BUCKET_NAME,
            }
    return {
        "backend": "local_disk",
        "persistent": False,
        "connected": True,
    }


def safe_remove_file(path: Path | None) -> None:
    if path and path.exists() and path.is_file():
        path.unlink(missing_ok=True)
