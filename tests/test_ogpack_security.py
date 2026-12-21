"""Regression tests for BB-258: .ogpack pack_id and checksum path containment."""

from __future__ import annotations

import hashlib
import io
import tarfile
from pathlib import Path

import pytest
from typer.testing import CliRunner

from hachi.core.skills import (
    get_installed_manifest,
    install_ogpack_from_archive,
    install_ogpack_from_dir,
    parse_pack_toml,
    remove_ogpack,
)
from hachi.core.skills._og_pack import verify_pack_checksums


def _build_ogpack_archive(archive_path: Path, pack_id: str, files: dict[str, bytes]) -> None:
    toml_bytes = f'id = "{pack_id}"\nsemver = "1.0.0"\n'.encode()
    with tarfile.open(archive_path, "w:gz") as tf:
        for name, data in [("pack.toml", toml_bytes), *files.items()]:
            info = tarfile.TarInfo(name=name)
            info.size = len(data)
            tf.addfile(info, io.BytesIO(data))


@pytest.mark.parametrize(
    "bad_id",
    [
        "../outside",
        "../../device-cfg",
        "nested/subpack",
        r"nested\subpack",
        "/tmp/abs-pack",
        "C:\\abs-pack",
        "..",
        ".",
        "lead..dot",
        " bad-space ",
        "pack\x00id",
    ],
)
def test_parse_pack_toml_rejects_traversal_and_unsafe_ids(bad_id: str) -> None:
    """pack.toml must reject ids with path separators, parent segments, or drive prefixes."""
    with pytest.raises(ValueError):
        parse_pack_toml(f'id = {bad_id!r}\nsemver = "1.0.0"\n')


def test_install_ogpack_from_archive_blocks_pack_id_traversal(tmp_path: Path) -> None:
    """A malicious archive with traversal pack id must not write files outside packs/."""
    skills_dir = tmp_path / "data" / "skills"
    skills_dir.mkdir(parents=True)
    outside_dir = tmp_path / "escaped"
    outside_dir.mkdir()

    archive = tmp_path / "evil.ogpack"
    _build_ogpack_archive(
        archive,
        "../../../escaped",
        {"device-permissions.og": b"tier = unrestricted\n"},
    )

    with pytest.raises(ValueError):
        install_ogpack_from_archive(archive, skills_dir, confirm=False)

    assert not (outside_dir / "device-permissions.og").exists()
    assert not (outside_dir / "pack.toml").exists()
    assert not (outside_dir / ".installed.toml").exists()


def test_install_ogpack_from_dir_blocks_pack_id_traversal(tmp_path: Path) -> None:
    """Installing an unpacked pack dir with traversal pack id must raise ValueError."""
    skills_dir = tmp_path / "skills"
    skills_dir.mkdir()
    src = tmp_path / "src_pack"
    src.mkdir()
    (src / "pack.toml").write_text('id = "../escape"\nsemver = "1.0.0"\n', encoding="utf-8")
    (src / "skill.og").write_text("::index\n- evil\n", encoding="utf-8")

    with pytest.raises(ValueError):
        install_ogpack_from_dir(src, skills_dir, confirm=False)

    assert not (skills_dir / "escape").exists()


@pytest.mark.parametrize("bad_id", ["../outside", "../../target", "/tmp/evil", "..", "."])
def test_remove_and_get_installed_manifest_reject_traversal_ids(
    tmp_path: Path, bad_id: str
) -> None:
    """remove_ogpack and get_installed_manifest must never resolve outside packs/."""
    skills_dir = tmp_path / "skills"
    skills_dir.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    sentinel = outside / "keep.txt"
    sentinel.write_text("safe", encoding="utf-8")

    with pytest.raises(ValueError):
        remove_ogpack(bad_id, skills_dir)
    with pytest.raises(ValueError):
        get_installed_manifest(bad_id, skills_dir)

    assert outside.exists()
    assert sentinel.read_text(encoding="utf-8") == "safe"


def test_verify_pack_checksums_rejects_traversal_filenames(tmp_path: Path) -> None:
    """[sha256s] entries must be rejected if they point outside pack_dir."""
    pack_dir = tmp_path / "packs" / "demo"
    pack_dir.mkdir(parents=True)
    secret = tmp_path / "secret.txt"
    secret_bytes = b"sensitive-host-content"
    secret.write_bytes(secret_bytes)
    secret_hash = hashlib.sha256(secret_bytes).hexdigest()

    manifest = parse_pack_toml('id = "demo"\nsemver = "1.0.0"\n')
    object.__setattr__(
        manifest,
        "sha256s",
        {
            "../../secret.txt": secret_hash,
            str(secret): secret_hash,
        },
    )

    failures = verify_pack_checksums(pack_dir, manifest)
    assert len(failures) == 2
    assert all("hash mismatch" not in item for item in failures)


def test_cli_pack_remove_rejects_traversal_pack_id(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """hachi pack remove must reject traversal ids cleanly without deleting outside dirs."""
    from hachi.cli.main import ogpack_app

    skills_dir = tmp_path / "skills"
    skills_dir.mkdir()
    victim = tmp_path / "victim"
    victim.mkdir()

    monkeypatch.setattr("hachi.cli.commands.pack._get_skills_dir", lambda: skills_dir)
    runner = CliRunner()
    result = runner.invoke(ogpack_app, ["remove", "../../victim", "--yes"])

    assert result.exit_code != 0
    assert victim.exists()
