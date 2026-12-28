from io import BytesIO
from unittest.mock import MagicMock, patch
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from apps.core import storage


@override_settings(
    S3_BUCKET_NAME="filinglens-bucket",
    S3_ACCESS_KEY_ID="test-key",
    S3_SECRET_ACCESS_KEY="test-secret",
    S3_ENDPOINT_URL="https://example.supabase.co/storage/v1/s3",
    S3_REGION="us-east-1",
)
def test_s3_storage_upload_read_delete():
    fake_client = MagicMock()
    uploaded = SimpleUploadedFile("sample.pdf", b"%PDF-1.4 hello", content_type="application/pdf")

    def fake_download(bucket, key, buf):
        buf.write(b"%PDF-1.4 hello")

    fake_client.download_fileobj.side_effect = fake_download
    fake_client.list_objects_v2.return_value = {"Contents": [{"Key": "page_images/doc1/page_0001.png"}]}

    with patch.object(storage, "_get_s3_client", return_value=fake_client):
        assert storage.is_s3_enabled() is True
        ref, sha, size = storage.save_uploaded_file(uploaded, "abc.pdf")
        assert ref == "s3://filinglens-bucket/uploads/abc.pdf"
        assert size == len(b"%PDF-1.4 hello")
        assert len(sha) == 64
        fake_client.upload_fileobj.assert_called_once()

        stream, exists = storage.read_upload_stream("abc.pdf")
        assert exists is True
        assert stream.read() == b"%PDF-1.4 hello"

        health = storage.check_storage_health()
        assert health["backend"] == "s3_compatible"
        assert health["persistent"] is True
        assert health["connected"] is True

        storage.delete_document_storage("doc1", "abc.pdf")
        fake_client.delete_object.assert_called_once()
        fake_client.delete_objects.assert_called_once()


@override_settings(ENABLE_CHROMADB=False)
def test_health_reports_low_ram_retrieval_when_chroma_disabled():
    from apps.core.views import _check_vector_store

    info = _check_vector_store()
    assert info["backend"] == "bm25_tfidf_hybrid"
    assert info["available"] is True
