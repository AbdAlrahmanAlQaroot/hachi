"""Regression tests for recoverable file metadata and blob lifecycle consistency (BB-253)."""

from __future__ import annotations

import io
from pathlib import Path
from typing import IO
from unittest.mock import patch

import pytest

from hachi.core.storage import (
    FileMeta,
    FileMetaStore,
    FilePipeline,
    LocalStorageProvider,
    ScanResult,
)


class _FailingScanner:
    """Scanner that raises an unexpected error during scan."""

    def scan(self, file_id: str, data: IO[bytes]) -> ScanResult:
        del file_id, data
        raise RuntimeError("scanner engine crashed")


class _FailingStorage:
    """Storage provider whose put() always fails with an OSError."""

    def put(self, file_id: str, data: IO[bytes]) -> None:
        del file_id, data
        raise OSError("disk full")

    def open(self, file_id: str) -> IO[bytes]:
        raise FileNotFoundError(file_id)

    def delete(self, file_id: str) -> None:
        del file_id


class _MidStreamFailingReader(io.RawIOBase):
    """Stream that yields one chunk and then fails with an OSError."""

    def __init__(self) -> None:
        self._sent_first = False

    def readable(self) -> bool:
        return True

    def read(self, size: int = -1) -> bytes:
        del size
        if not self._sent_first:
            self._sent_first = True
            return b"partial-data"
        raise OSError("network read interrupted")


class TestFileLifecycleConsistency:
    """Metadata and blobs stay consistent across scanner, storage, and DB failures."""

    def test_storage_failure_marks_file_failed_not_validated_and_allows_retry(
        self, tmp_path: Path
    ) -> None:
        store = FileMetaStore(tmp_path / "files.db")
        failing_pipeline = FilePipeline(meta_store=store, storage=_FailingStorage())
        payload = b"recoverable file payload"

        with pytest.raises(OSError, match="disk full"):
            failing_pipeline.ingest("report.txt", "text/plain", io.BytesIO(payload))

        records = store.list_all()
        assert len(records) == 1
        assert records[0].status == "failed"

        # Retrying once storage recovers transitions cleanly to 'stored'.
        real_storage = LocalStorageProvider(tmp_path / "blobs")
        healthy_pipeline = FilePipeline(meta_store=store, storage=real_storage)
        meta = healthy_pipeline.ingest("report.txt", "text/plain", io.BytesIO(payload))
        assert meta.status == "stored"
        saved = store.get(meta.file_id)
        assert saved is not None
        assert saved.status == "stored"
        with real_storage.open(meta.file_id) as fh:
            assert fh.read() == payload

    def test_scanner_exception_marks_file_failed_and_writes_no_blob(self, tmp_path: Path) -> None:
        store = FileMetaStore(tmp_path / "files.db")
        storage = LocalStorageProvider(tmp_path / "blobs")
        pipeline = FilePipeline(
            meta_store=store,
            storage=storage,
            scanner=_FailingScanner(),
        )

        with pytest.raises(RuntimeError, match="scanner engine crashed"):
            pipeline.ingest("scan-fail.txt", "text/plain", io.BytesIO(b"hello"))

        records = store.list_all()
        assert len(records) == 1
        assert records[0].status == "failed"
        assert list((tmp_path / "blobs").iterdir()) == []

    def test_metadata_save_failure_after_blob_write_cleans_up_orphaned_blob(
        self, tmp_path: Path
    ) -> None:
        store = FileMetaStore(tmp_path / "files.db")
        storage = LocalStorageProvider(tmp_path / "blobs")
        pipeline = FilePipeline(meta_store=store, storage=storage)
        put_calls: list[str] = []
        orig_put = storage.put

        def _spy_put(file_id: str, data: IO[bytes]) -> None:
            put_calls.append(file_id)
            orig_put(file_id, data)

        with (
            patch.object(storage, "put", side_effect=_spy_put),
            patch.object(store, "save", side_effect=OSError("sqlite disk full")),
            pytest.raises(OSError, match="sqlite disk full"),
        ):
            pipeline.ingest("db-fail.txt", "text/plain", io.BytesIO(b"orphan test"))

        # Blob was written before the failed metadata commit and rolled back.
        assert len(put_calls) == 1
        assert list((tmp_path / "blobs").iterdir()) == []

    def test_failed_reupload_does_not_corrupt_existing_extracted_file(self, tmp_path: Path) -> None:
        store = FileMetaStore(tmp_path / "files.db")
        storage = LocalStorageProvider(tmp_path / "blobs")
        payload = b"already extracted content"

        healthy_pipeline = FilePipeline(meta_store=store, storage=storage)
        meta = healthy_pipeline.ingest("doc.txt", "text/plain", io.BytesIO(payload))
        store.update_status(meta.file_id, "extracted", extracted_text_ref=f"{meta.file_id}.txt")

        failing_pipeline = FilePipeline(meta_store=store, storage=_FailingStorage())
        with pytest.raises(OSError, match="disk full"):
            failing_pipeline.ingest("doc.txt", "text/plain", io.BytesIO(payload))

        current = store.get(meta.file_id)
        assert current is not None
        assert current.status == "extracted"
        assert current.extracted_text_ref == f"{meta.file_id}.txt"

    def test_local_storage_put_cleans_temp_part_file_on_stream_or_replace_error(
        self, tmp_path: Path
    ) -> None:
        blobs_dir = tmp_path / "blobs"
        storage = LocalStorageProvider(blobs_dir)

        with pytest.raises(OSError, match="network read interrupted"):
            storage.put("a" * 64, _MidStreamFailingReader())
        assert list(blobs_dir.iterdir()) == []

        with (
            patch("hachi.core.storage._files.os.replace", side_effect=OSError("replace failed")),
            pytest.raises(OSError, match="replace failed"),
        ):
            storage.put("b" * 64, io.BytesIO(b"hello world"))
        assert list(blobs_dir.iterdir()) == []

    def test_failed_metadata_status_is_not_served_by_content_route(self, tmp_path: Path) -> None:
        from types import SimpleNamespace

        from fastapi.testclient import TestClient

        from hachi.gateway.control_plane import GatewayControlPlane
        from hachi.gateway.fastapi_app import create_gateway_app

        blobs_dir = tmp_path / "blobs"
        blobs_dir.mkdir()
        store = FileMetaStore(tmp_path / "files.db")
        file_id = "c" * 64
        # Simulate a stale failed record whose blob somehow exists on disk.
        (blobs_dir / file_id).write_bytes(b"stale partial")
        store.save(
            FileMeta(
                file_id=file_id,
                name="bad.bin",
                media_type="application/octet-stream",
                size=13,
                status="failed",
            )
        )
        fake_paths = SimpleNamespace(files_db=tmp_path / "files.db", blobs_dir=blobs_dir)
        app = create_gateway_app(GatewayControlPlane(), auth_token="tok")

        with (
            patch("hachi.core.config._paths.get_hachi_paths", return_value=fake_paths),
            TestClient(app) as client,
        ):
            resp = client.get(
                f"/files/{file_id}/content",
                headers={"Authorization": "Bearer tok"},
            )
        assert resp.status_code == 404
