"""Regression tests for bounded streaming file uploads without RAM duplication (BB-254)."""

from __future__ import annotations

import hashlib
import io
import tracemalloc
from pathlib import Path
from types import SimpleNamespace
from typing import IO
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from hachi.core.storage import (
    FileMetaStore,
    FilePipeline,
    FileTooLargeError,
    LocalStorageProvider,
    ScanResult,
)
from hachi.gateway.control_plane import GatewayControlPlane
from hachi.gateway.fastapi_app import create_gateway_app


class _NonSeekableChunkStream(io.RawIOBase):
    """Unseekable binary stream yielding deterministic bytes while counting reads."""

    def __init__(self, total_bytes: int, fill: bytes = b"A") -> None:
        self._remaining = total_bytes
        self._fill = fill
        self.bytes_read = 0
        self.max_read_arg = 0

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return False

    def read(self, size: int = -1) -> bytes:
        if size is None or size < 0:
            to_read = self._remaining
        else:
            self.max_read_arg = max(self.max_read_arg, size)
            to_read = min(size, self._remaining)
        if to_read <= 0:
            return b""
        self._remaining -= to_read
        self.bytes_read += to_read
        return self._fill * to_read


class _NoRewindScanner:
    """Scanner that consumes the whole stream and intentionally forgets to rewind."""

    def __init__(self) -> None:
        self.scanned_bytes = 0

    def scan(self, file_id: str, data: IO[bytes]) -> ScanResult:
        del file_id
        while True:
            chunk = data.read(65536)
            if not chunk:
                break
            self.scanned_bytes += len(chunk)
        return ScanResult(safe=True, threat=None, scanner="NoRewindScanner")


def _make_pipeline(
    tmp_path: Path,
    *,
    max_size_bytes: int = 10 * 1024 * 1024,
    scanner: _NoRewindScanner | None = None,
) -> tuple[FileMetaStore, LocalStorageProvider, FilePipeline]:
    store = FileMetaStore(tmp_path / "files.db")
    storage = LocalStorageProvider(tmp_path / "blobs", max_size_bytes=max_size_bytes)
    pipeline = FilePipeline(
        meta_store=store,
        storage=storage,
        scanner=scanner,
        max_size_bytes=max_size_bytes,
    )
    return store, storage, pipeline


class TestFilePipelineStreamingMemory:
    """FilePipeline streams without retaining full-file copies in memory."""

    def test_large_seekable_ingest_does_not_duplicate_file_in_ram(self, tmp_path: Path) -> None:
        size = 4 * 1024 * 1024  # 4 MiB
        src_path = tmp_path / "upload_source.bin"
        chunk = b"0123456789abcdef" * 4096  # 64 KiB
        with src_path.open("wb") as fh:
            for _ in range(size // len(chunk)):
                fh.write(chunk)

        _, storage, pipeline = _make_pipeline(tmp_path, max_size_bytes=size + 1024)

        tracemalloc.start()
        try:
            tracemalloc.reset_peak()
            with src_path.open("rb") as fh:
                meta = pipeline.ingest("big.bin", "application/octet-stream", fh)
            _, peak_bytes = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()

        assert meta.size == size
        assert meta.status == "stored"
        # Streaming a 4 MiB disk-backed file must stay well below 2 MiB peak RAM.
        assert peak_bytes < 2 * 1024 * 1024
        with storage.open(meta.file_id) as stored:
            assert stored.read(len(chunk)) == chunk

    def test_non_seekable_stream_ingests_and_enforces_early_abort_on_oversize(
        self, tmp_path: Path
    ) -> None:
        _, storage, pipeline = _make_pipeline(tmp_path, max_size_bytes=128 * 1024)

        ok_stream = _NonSeekableChunkStream(96 * 1024, fill=b"B")
        meta = pipeline.ingest("stream.bin", "application/octet-stream", ok_stream)
        assert meta.size == 96 * 1024
        assert meta.file_id == hashlib.sha256(b"B" * (96 * 1024)).hexdigest()
        with storage.open(meta.file_id) as stored:
            assert stored.read() == b"B" * (96 * 1024)

        huge_stream = _NonSeekableChunkStream(10 * 1024 * 1024, fill=b"C")
        with pytest.raises(FileTooLargeError, match="exceeds maximum allowed size"):
            pipeline.ingest("huge.bin", "application/octet-stream", huge_stream)
        assert huge_stream.bytes_read <= 256 * 1024

    def test_scanner_that_omits_rewind_still_stores_full_blob(self, tmp_path: Path) -> None:
        scanner = _NoRewindScanner()
        _, storage, pipeline = _make_pipeline(tmp_path, scanner=scanner)
        payload = b"important payload bytes" * 100

        meta = pipeline.ingest("doc.txt", "text/plain", io.BytesIO(payload))
        assert scanner.scanned_bytes == len(payload)
        assert meta.size == len(payload)
        with storage.open(meta.file_id) as stored:
            assert stored.read() == payload

    def test_seekable_stream_at_nonzero_offset_ingests_only_remaining_slice(
        self, tmp_path: Path
    ) -> None:
        _, storage, pipeline = _make_pipeline(tmp_path)
        buf = io.BytesIO(b"PREFIX-SKIP-ME" + b"ACTUAL-CONTENT")
        buf.seek(len(b"PREFIX-SKIP-ME"))

        meta = pipeline.ingest("slice.txt", "text/plain", buf)
        assert meta.size == len(b"ACTUAL-CONTENT")
        assert meta.file_id == hashlib.sha256(b"ACTUAL-CONTENT").hexdigest()
        with storage.open(meta.file_id) as stored:
            assert stored.read() == b"ACTUAL-CONTENT"


class TestFilesRouteStreamingUpload:
    """POST /files streams UploadFile without reading the whole body into RAM."""

    def test_post_files_streams_upload_and_returns_413_on_oversize(self, tmp_path: Path) -> None:
        blobs = tmp_path / "blobs"
        blobs.mkdir()
        fake_paths = SimpleNamespace(files_db=tmp_path / "files.db", blobs_dir=blobs)

        cp = GatewayControlPlane()
        app = create_gateway_app(cp, auth_token="stream-tok")
        payload = b"Z" * (256 * 1024)

        with (
            patch("hachi.core.config._paths.get_hachi_paths", return_value=fake_paths),
            patch("hachi.gateway.routes.files._files_max_bytes", return_value=512 * 1024),
            TestClient(app) as client,
        ):
            ok_resp = client.post(
                "/files",
                files={"file": ("chunked.bin", payload, "application/octet-stream")},
                headers={"Authorization": "Bearer stream-tok"},
            )
            assert ok_resp.status_code == 200
            body = ok_resp.json()
            assert body["size"] == len(payload)
            assert body["file_id"] == hashlib.sha256(payload).hexdigest()

        with (
            patch("hachi.core.config._paths.get_hachi_paths", return_value=fake_paths),
            patch("hachi.gateway.routes.files._files_max_bytes", return_value=64),
            TestClient(app) as client,
        ):
            too_big = client.post(
                "/files",
                files={"file": ("oversized.bin", b"X" * 1024, "application/octet-stream")},
                headers={"Authorization": "Bearer stream-tok"},
            )
            assert too_big.status_code == 413

    def test_post_files_returns_413_via_streaming_pipeline_when_upload_size_is_unknown(
        self, tmp_path: Path
    ) -> None:
        blobs = tmp_path / "blobs"
        blobs.mkdir()
        fake_paths = SimpleNamespace(files_db=tmp_path / "files.db", blobs_dir=blobs)

        cp = GatewayControlPlane()
        app = create_gateway_app(cp, auth_token="stream-tok")

        def _forbid_read(self: object, size: int = -1) -> bytes:
            del self, size
            raise AssertionError("upload_file must not call UploadFile.read() into RAM")

        with (
            patch("hachi.core.config._paths.get_hachi_paths", return_value=fake_paths),
            patch("hachi.gateway.routes.files._files_max_bytes", return_value=64),
            patch("starlette.datastructures.UploadFile.read", _forbid_read),
            patch(
                "starlette.datastructures.UploadFile.size",
                property(lambda _self: None, lambda _self, _val: None),
                create=True,
            ),
            TestClient(app) as client,
        ):
            resp = client.post(
                "/files",
                files={"file": ("unknown_size.bin", b"Y" * 512, "application/octet-stream")},
                headers={"Authorization": "Bearer stream-tok"},
            )
            assert resp.status_code == 413
