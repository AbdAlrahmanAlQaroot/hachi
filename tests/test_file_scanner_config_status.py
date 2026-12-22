"""Regression tests for configurable file scanner policy and explicit scan status (BB-336)."""

from __future__ import annotations

import io
import sqlite3
from pathlib import Path
from types import SimpleNamespace
from typing import IO
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from hachi.core.storage import (
    ClamAVCommandScanner,
    FileMetaStore,
    FilePipeline,
    LocalStorageProvider,
    NoOpScanner,
    RejectAllScanner,
    ScannerConfigurationError,
    ScanResult,
    resolve_scanner,
)
from hachi.gateway.control_plane import GatewayControlPlane
from hachi.gateway.fastapi_app import create_gateway_app


class _CleanScanner:
    """Custom scanner simulating a real AV engine returning clean."""

    def scan(self, file_id: str, data: IO[bytes]) -> ScanResult:
        del file_id
        _ = data.read(16)
        data.seek(0)
        return ScanResult(safe=True, threat=None, scanner="TestAV")


class TestScannerConfigAndStatus:
    """FileSettings.scan_hook resolves cleanly and FileMeta records explicit scan_status."""

    def test_noop_scanner_marks_file_meta_unscanned_and_persists_across_reload(
        self, tmp_path: Path
    ) -> None:
        store = FileMetaStore(tmp_path / "files.db")
        storage = LocalStorageProvider(tmp_path / "blobs")
        pipeline = FilePipeline(meta_store=store, storage=storage, scanner=NoOpScanner())

        meta = pipeline.ingest("notes.txt", "text/plain", io.BytesIO(b"hello world"))
        assert meta.status == "stored"
        assert meta.scan_status == "unscanned"

        reloaded = store.get(meta.file_id)
        assert reloaded is not None
        assert reloaded.scan_status == "unscanned"

    def test_real_scanner_marks_file_meta_clean(self, tmp_path: Path) -> None:
        store = FileMetaStore(tmp_path / "files.db")
        storage = LocalStorageProvider(tmp_path / "blobs")
        pipeline = FilePipeline(meta_store=store, storage=storage, scanner=_CleanScanner())

        meta = pipeline.ingest("clean.txt", "text/plain", io.BytesIO(b"clean bytes"))
        assert meta.status == "stored"
        assert meta.scan_status == "clean"
        reloaded = store.get(meta.file_id)
        assert reloaded is not None
        assert reloaded.scan_status == "clean"

    def test_reject_scanner_quarantines_and_marks_scan_status_quarantined(
        self, tmp_path: Path
    ) -> None:
        store = FileMetaStore(tmp_path / "files.db")
        storage = LocalStorageProvider(tmp_path / "blobs")
        pipeline = FilePipeline(
            meta_store=store,
            storage=storage,
            scanner=resolve_scanner("reject"),
        )

        assert isinstance(resolve_scanner("reject"), RejectAllScanner)
        meta = pipeline.ingest("blocked.txt", "text/plain", io.BytesIO(b"blocked"))
        assert meta.status == "quarantined"
        assert meta.scan_status == "quarantined"

    def test_unknown_or_missing_clamav_scan_hook_fails_closed(self) -> None:
        with pytest.raises(ScannerConfigurationError, match="Unknown"):
            resolve_scanner("custom-nonexistent-av")

        with (
            patch("hachi.core.storage._file_scanner.shutil.which", return_value=None),
            pytest.raises(ScannerConfigurationError, match="clamscan"),
        ):
            resolve_scanner("clamav")

    def test_clamav_command_scanner_maps_exit_codes_without_shell(self) -> None:
        scanner = ClamAVCommandScanner(binary="/usr/bin/clamscan")

        with patch(
            "hachi.core.storage._file_scanner.subprocess.run",
            return_value=MagicMock(returncode=0, stdout=b"", stderr=b""),
        ) as run_mock:
            clean = scanner.scan("f1", io.BytesIO(b"clean"))
            assert clean.safe is True
            assert clean.scanner == "ClamAVCommandScanner"
            assert run_mock.call_args.kwargs.get("shell") is not True

        with patch(
            "hachi.core.storage._file_scanner.subprocess.run",
            return_value=MagicMock(
                returncode=1, stdout=b"stream: Eicar-Signature FOUND", stderr=b""
            ),
        ):
            infected = scanner.scan("f2", io.BytesIO(b"eicar"))
            assert infected.safe is False
            assert infected.threat is not None and "Eicar-Signature" in infected.threat

        with (
            patch(
                "hachi.core.storage._file_scanner.subprocess.run",
                return_value=MagicMock(returncode=2, stdout=b"", stderr=b"engine error"),
            ),
            pytest.raises(RuntimeError, match="clamscan failed"),
        ):
            scanner.scan("f3", io.BytesIO(b"err"))

    def test_legacy_files_table_migrates_scan_status_default_unscanned(
        self, tmp_path: Path
    ) -> None:
        db_path = tmp_path / "files.db"
        conn = sqlite3.connect(str(db_path))
        conn.execute(
            """
            CREATE TABLE files (
                file_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                media_type TEXT NOT NULL,
                size INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'received',
                created_at TEXT NOT NULL,
                extracted_text_ref TEXT
            )
            """
        )
        conn.execute(
            "INSERT INTO files VALUES (?, ?, ?, ?, ?, ?, ?)",
            ("a" * 64, "old.txt", "text/plain", 4, "stored", "2026-01-01T00:00:00+00:00", None),
        )
        conn.commit()
        conn.close()

        store = FileMetaStore(db_path)
        migrated = store.get("a" * 64)
        assert migrated is not None
        assert migrated.scan_status == "unscanned"


class TestFilesRouteScannerPolicy:
    """POST /files honors files.scan_hook and returns 503 on misconfigured hooks."""

    def test_upload_honors_configured_scan_hook_and_fails_closed_when_invalid(
        self, tmp_path: Path
    ) -> None:
        blobs = tmp_path / "blobs"
        blobs.mkdir()
        fake_paths = SimpleNamespace(files_db=tmp_path / "files.db", blobs_dir=blobs)
        app = create_gateway_app(GatewayControlPlane(), auth_token="scan-tok")
        headers = {"Authorization": "Bearer scan-tok"}

        with (
            patch("hachi.core.config._paths.get_hachi_paths", return_value=fake_paths),
            patch("hachi.gateway.routes.files._files_scan_hook", return_value="noop"),
            TestClient(app) as client,
        ):
            resp = client.post(
                "/files",
                files={"file": ("hello.txt", b"hello", "text/plain")},
                headers=headers,
            )
            assert resp.status_code == 200
            assert resp.json()["scan_status"] == "unscanned"

        with (
            patch("hachi.core.config._paths.get_hachi_paths", return_value=fake_paths),
            patch("hachi.gateway.routes.files._files_scan_hook", return_value="reject"),
            TestClient(app) as client,
        ):
            resp = client.post(
                "/files",
                files={"file": ("blocked.txt", b"blocked", "text/plain")},
                headers=headers,
            )
            assert resp.status_code == 200
            assert resp.json()["status"] == "quarantined"
            assert resp.json()["scan_status"] == "quarantined"

        with (
            patch("hachi.core.config._paths.get_hachi_paths", return_value=fake_paths),
            patch("hachi.gateway.routes.files._files_scan_hook", return_value="broken-av"),
            TestClient(app) as client,
        ):
            resp = client.post(
                "/files",
                files={"file": ("fail.txt", b"fail", "text/plain")},
                headers=headers,
            )
            assert resp.status_code == 503
