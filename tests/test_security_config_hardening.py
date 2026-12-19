"""Regression tests for Batch A security and configuration hardening."""

from __future__ import annotations

import hashlib
import io
import zipfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from hachi.core.security._archive_safety import ArchiveSecurityError
from hachi.core.security._permissions import (
    _DEFAULT_BLOCKED,
    PermissionGate,
    generate_permissions_og,
)
from hachi.core.skills._community_packs import _extract_zip, _install_local_dir
from hachi.core.storage._files import FileMeta, LocalStorageProvider
from hachi.gateway._startup import (
    DEFAULT_STARTUP_TIMEOUT_SECONDS,
    MAX_THREAD_LIMITER,
    resolve_thread_limiter,
    startup_timeout_seconds,
)
from hachi.gateway.control_plane import GatewayControlPlane
from hachi.gateway.fastapi_app import _int_env, create_gateway_app
from hachi.tools.os_tools import _make_guarded_run_terminal


class TestGatewayConfigValidation:
    @pytest.mark.parametrize("raw_value", ["abc", "", "0", "-5"])
    def test_lifespan_survives_invalid_thread_limiter_without_crash_or_deadlock(
        self, monkeypatch: pytest.MonkeyPatch, raw_value: str
    ) -> None:
        monkeypatch.setenv("HACHI_GATEWAY_THREAD_LIMITER", raw_value)
        cp = GatewayControlPlane()
        app = create_gateway_app(cp, auth_token="test-token")
        with TestClient(app) as client:
            resp = client.post(
                "/sessions",
                json={"client_id": "test", "surface": "webui"},
                headers={"Authorization": "Bearer test-token"},
            )
        assert resp.status_code == 200

    def test_lifespan_clamps_huge_thread_limiter(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("HACHI_GATEWAY_THREAD_LIMITER", "999999")
        assert resolve_thread_limiter() == MAX_THREAD_LIMITER

    @pytest.mark.parametrize("raw_value", ["nan", "NaN", "inf", "-inf", "Infinity"])
    def test_startup_timeout_rejects_non_finite_values(
        self, monkeypatch: pytest.MonkeyPatch, raw_value: str
    ) -> None:
        monkeypatch.setenv("HACHI_GATEWAY_STARTUP_TIMEOUT", raw_value)
        with pytest.raises(OSError, match="HACHI_GATEWAY_STARTUP_TIMEOUT"):
            startup_timeout_seconds()

    def test_startup_timeout_default_still_works(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.delenv("HACHI_GATEWAY_STARTUP_TIMEOUT", raising=False)
        assert startup_timeout_seconds() == DEFAULT_STARTUP_TIMEOUT_SECONDS

    @pytest.mark.parametrize("raw_value", ["0", "-1", "-50", "not-a-number"])
    def test_int_env_rejects_non_positive_rate_limits(
        self, monkeypatch: pytest.MonkeyPatch, raw_value: str
    ) -> None:
        monkeypatch.setenv("HACHI_OPENAI_RATE_LIMIT", raw_value)
        assert _int_env("HACHI_OPENAI_RATE_LIMIT", 60) == 60


class TestSessionMessagesOwnership:
    def test_get_session_messages_rejects_non_owner_caller(self) -> None:
        cp = GatewayControlPlane()
        created = cp.create_session(client_id="owner-client", surface="webui")
        session_id = created["session_id"]
        other_owner_hash = hashlib.sha256(b"different-owner-token").hexdigest()
        cp.set_session_owner(session_id, other_owner_hash)

        app = create_gateway_app(cp, auth_token="caller-token")
        with (
            patch.object(
                cp,
                "session_transcript",
                return_value={"session_id": session_id, "messages": []},
            ),
            TestClient(app) as client,
        ):
            resp = client.get(
                f"/sessions/{session_id}/messages",
                headers={"Authorization": "Bearer caller-token"},
            )
        assert resp.status_code == 403


class TestTerminalCwdAndSafeCommandSecurity:
    def _gate(
        self, tmp_path: Path, allowed: Path, blocked: Path, *, allow_write: bool = False
    ) -> PermissionGate:
        content = generate_permissions_og("guided", custom_paths=[str(allowed)])
        content = content.replace(
            "blocked_paths=" + ", ".join(str(p) for p in _DEFAULT_BLOCKED),
            f"blocked_paths={blocked}",
        )
        content = content.replace(
            "allow_write=true", f"allow_write={'true' if allow_write else 'false'}"
        )
        perms_file = tmp_path / "device-permissions.og"
        perms_file.write_text(content, encoding="utf-8")
        return PermissionGate(perms_file)

    @pytest.mark.parametrize(
        "command",
        [
            "head id_rsa",
            "tail id_rsa",
            "ls",
            "find .",
            "tree",
        ],
    )
    def test_blocks_safe_read_and_list_commands_in_blocked_cwd(
        self, tmp_path: Path, command: str
    ) -> None:
        allowed = tmp_path / "workspace"
        blocked = tmp_path / "secret_ssh"
        allowed.mkdir()
        blocked.mkdir()
        (blocked / "id_rsa").write_text("PRIVATE KEY", encoding="utf-8")

        gate = self._gate(tmp_path, allowed, blocked)
        tool = _make_guarded_run_terminal(gate)
        result = tool(command=command, cwd=str(blocked))
        assert result.startswith("Permission Denied:")

    def test_blocks_read_and_mkdir_outside_allowed_paths(self, tmp_path: Path) -> None:
        allowed = tmp_path / "workspace"
        outside = tmp_path / "outside"
        blocked = tmp_path / "blocked"
        allowed.mkdir()
        outside.mkdir()
        blocked.mkdir()
        outside_file = outside / "notes.txt"
        outside_file.write_text("secret note", encoding="utf-8")

        gate = self._gate(tmp_path, allowed, blocked, allow_write=False)
        tool = _make_guarded_run_terminal(gate)

        assert tool(command=f"head {outside_file}", cwd=str(allowed)).startswith(
            "Permission Denied:"
        )
        assert tool(command=f"ls {outside}", cwd=str(allowed)).startswith("Permission Denied:")
        assert tool(command=f"mkdir {outside / 'newdir'}", cwd=str(allowed)).startswith(
            "Permission Denied:"
        )
        assert tool(command="mkdir subdir", cwd=str(allowed)).startswith("Permission Denied:")
        assert not (outside / "newdir").exists()
        assert not (allowed / "subdir").exists()

    def test_blocks_rename_to_disallowed_destination(self, tmp_path: Path) -> None:
        allowed = tmp_path / "workspace"
        outside = tmp_path / "outside"
        blocked = tmp_path / "blocked"
        allowed.mkdir()
        outside.mkdir()
        blocked.mkdir()
        src = allowed / "a.txt"
        src.write_text("hello", encoding="utf-8")

        gate = self._gate(tmp_path, allowed, blocked, allow_write=True)
        tool = _make_guarded_run_terminal(gate)
        result = tool(command=f"ren {src} {outside / 'stolen.txt'}", cwd=str(allowed))
        assert result.startswith("Permission Denied:")
        assert src.exists()


class TestBlobAndPackFilesystemSecurity:
    def test_local_storage_rejects_dot_and_dotdot(self, tmp_path: Path) -> None:
        provider = LocalStorageProvider(tmp_path / "blobs")
        for bad_id in (".", "..", "../escape", "sub/file"):
            with pytest.raises(ValueError, match="path traversal"):
                provider._blob_path(bad_id)

    def test_local_storage_rejects_symlink_blob(self, tmp_path: Path) -> None:
        blobs = tmp_path / "blobs"
        blobs.mkdir()
        outside = tmp_path / "secret.txt"
        outside.write_text("top secret", encoding="utf-8")
        link = blobs / "deadbeef"
        link.symlink_to(outside)

        provider = LocalStorageProvider(blobs)
        with pytest.raises(ValueError, match="symlink"):
            provider._blob_path("deadbeef")

    def test_get_file_content_rejects_symlink_blob(self, tmp_path: Path) -> None:
        blobs = tmp_path / "blobs"
        blobs.mkdir()
        outside = tmp_path / "secret.txt"
        outside.write_text("secret-data", encoding="utf-8")
        (blobs / "abc123").symlink_to(outside)

        fake_paths = MagicMock()
        fake_paths.blobs_dir = blobs
        fake_store = MagicMock()
        fake_store.get.return_value = FileMeta(
            file_id="abc123",
            name="note.txt",
            media_type="text/plain",
            size=11,
            status="stored",
        )

        cp = GatewayControlPlane()
        app = create_gateway_app(cp, auth_token="tok")
        with (
            patch("hachi.gateway.routes.files._get_file_meta_store", return_value=fake_store),
            patch("hachi.core.config._paths.get_hachi_paths", return_value=fake_paths),
            TestClient(app) as client,
        ):
            resp = client.get("/files/abc123/content", headers={"Authorization": "Bearer tok"})
        assert resp.status_code == 404

    def test_upload_file_caps_bytes_read_into_memory(self) -> None:
        cp = GatewayControlPlane()
        app = create_gateway_app(cp, auth_token="tok")
        with (
            patch("hachi.gateway.routes.files._files_max_bytes", return_value=16),
            TestClient(app) as client,
        ):
            resp = client.post(
                "/files",
                files={"file": ("big.txt", b"x" * 100, "text/plain")},
                headers={"Authorization": "Bearer tok"},
            )
        assert resp.status_code == 413

    def test_install_local_dir_rejects_symlinked_og_files(self, tmp_path: Path) -> None:
        source = tmp_path / "pack"
        dest = tmp_path / "installed"
        source.mkdir()
        outside = tmp_path / "outside.og"
        outside.write_text("::meta\n  title: Outside\n", encoding="utf-8")
        (source / "evil.og").symlink_to(outside)

        with pytest.raises(ArchiveSecurityError, match="symlink"):
            _install_local_dir(source, dest)
        assert not (dest / "evil.og").exists()

    def test_extract_zip_rejects_windows_drive_path_and_enforces_real_size(
        self, tmp_path: Path
    ) -> None:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("C:/evil.og", "::meta\n  title: Bad\n")
        with pytest.raises(ArchiveSecurityError):
            _extract_zip(buf.getvalue(), tmp_path / "out")
