"""Structural guards for the installer scripts and the root launcher shims.

These are not behavior tests: a real end-to-end install needs the repository to
be reachable and public. They lock the specific properties whose absence caused
real, reproduced defects (see docs/bug-bank.md BB-93) so they cannot silently
regress:

* `git` inheriting a pipe's stdin under `curl … | bash`, which consumes the rest
  of the script and hangs forever on a credential prompt.
* `git` prompting for credentials at all (hangs with no TTY).
* the PowerShell installer assuming `uv` is on PATH straight after installing it
  (upstream only edits the registry, so `uv sync` aborts).
* the guided setup being launched when no human is present.
* the POSIX launcher shim hard-coding the Windows venv layout.
"""

from __future__ import annotations

import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
INSTALL_SH = REPO_ROOT / "install.sh"
INSTALL_PS1 = REPO_ROOT / "install.ps1"
PS1_PATH_STEP = "# 4. Ensure the directory that holds `hachi`"
SHIM = REPO_ROOT / "hachi"


# ── bash discovery (portable across Git Bash / cmd / PowerShell / WSL hosts) ──


def _find_bash() -> str | None:
    """Return a bash that can natively run install.sh, or None (tests skip).

    On Windows, ``shutil.which("bash")`` from cmd/PowerShell frequently returns
    ``C:\\Windows\\System32\\bash.exe`` : the WSL launcher, which cannot read
    Windows paths or inherit our environment. Skip that one, prefer Git for
    Windows' bash, and verify the candidate actually works before using it.
    """
    candidates: list[str] = []
    found = shutil.which("bash")
    if found:
        candidates.append(found)

    if sys.platform == "win32":
        git = shutil.which("git")
        if git:  # <git root>/cmd/git.exe -> <git root>/bin/bash.exe
            candidates.append(str(Path(git).resolve().parent.parent / "bin" / "bash.exe"))
        for var in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
            base = os.environ.get(var)
            if base:
                candidates.append(str(Path(base) / "Git" / "bin" / "bash.exe"))

    for candidate in candidates:
        low = candidate.lower().replace("/", "\\")
        if "\\windows\\system32\\" in low or "\\windowsapps\\" in low:
            continue  # WSL launcher, not a native bash
        if not Path(candidate).exists():
            continue
        try:
            probe = subprocess.run(
                [candidate, "-c", "echo ok"],
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
        except (OSError, subprocess.SubprocessError):
            continue
        if probe.returncode == 0 and probe.stdout.strip() == "ok":
            return candidate
    return None


BASH = _find_bash()
needs_bash = pytest.mark.skipif(BASH is None, reason="no usable (non-WSL) bash available")


# ── install.sh ───────────────────────────────────────────────────────────────


def test_shell_installer_never_lets_git_prompt_for_credentials() -> None:
    """A credential prompt under `curl | bash` hangs forever with no output."""
    text = INSTALL_SH.read_text(encoding="utf-8")
    assert "GIT_TERMINAL_PROMPT=0" in text
    assert "export GIT_TERMINAL_PROMPT=0" in text


def test_shell_installer_redirects_git_stdin() -> None:
    """`git clone`/`pull` must not inherit the script's stdin.

    Under `curl -fsSL … | bash`, stdin is the pipe carrying the rest of this
    script. A git invocation that reads it consumes the remaining lines, so
    everything after the clone silently never executes.
    """
    text = INSTALL_SH.read_text(encoding="utf-8")
    # Match only real invocations, not error/comment text that mentions them.
    git_lines = [
        ln.strip()
        for ln in text.splitlines()
        if (" git clone " in ln or " git -C " in ln) and not ln.strip().startswith(("#", "err "))
    ]
    assert len(git_lines) == 2, f"expected one clone and one pull, found {git_lines}"
    for line in git_lines:
        assert "run_step " in line, f"git must go through run_step: {line}"

    run_step = text[text.index("run_step() {") : text.index('INSTALLED_VERSION=""')]
    commands = [ln.strip() for ln in run_step.splitlines() if ln.strip().startswith('"$@"')]
    assert len(commands) == 2, "run_step runs the command once live and once plain"
    for line in commands:
        assert line.startswith('"$@" </dev/null'), f"stdin must be /dev/null: {line}"


def test_shell_installer_checks_git_before_installing_uv() -> None:
    """Don't bootstrap a Python toolchain and only then discover git is missing."""
    text = INSTALL_SH.read_text(encoding="utf-8")
    git_check = text.index("command -v git")
    uv_install = text.index("astral.sh/uv/install.sh")
    assert git_check < uv_install


def test_shell_installer_verifies_uv_is_on_path_after_install() -> None:
    text = INSTALL_SH.read_text(encoding="utf-8")
    install_at = text.index("astral.sh/uv/install.sh")
    tail = text[install_at:]
    # An explicit re-check after the PATH export, with a real error message.
    assert "command -v uv" in tail
    assert "not on PATH" in tail


def test_shell_installer_supports_a_pinned_ref() -> None:
    text = INSTALL_SH.read_text(encoding="utf-8")
    assert "HACHI_REF" in text
    assert "--branch" in text


def test_shell_installer_supports_pypi_and_source_fallback_and_no_setup() -> None:
    text = INSTALL_SH.read_text(encoding="utf-8")
    assert "uv tool install" in text
    assert "hachi-og" in text
    assert "HACHI_FROM_SOURCE" in text
    assert "HACHI_NO_SETUP" in text
    assert "HACHI_VERSION" in text


@needs_bash
def test_shell_installer_has_valid_bash_syntax() -> None:
    res = subprocess.run(
        [BASH, "-n", INSTALL_SH.as_posix()],
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0, f"install.sh syntax error: {res.stderr}"


# ── install.sh behavior: PATH wiring ───────────────────────────────────────

_UV_STUB = """#!/usr/bin/env bash
# Minimal stand-in for `uv`: enough for install.sh's PyPI path to succeed and
# drop a `hachi` executable on disk, without touching the network.
if [ "${1:-}" = "tool" ] && [ "${2:-}" = "install" ]; then
  mkdir -p "$HOME/.local/bin"
  printf '#!/usr/bin/env bash\\nexit 0\\n' > "$HOME/.local/bin/hachi"
  chmod +x "$HOME/.local/bin/hachi"
  echo "Installed 1 executable: hachi"
  exit 0
fi
if [ "${1:-}" = "--version" ]; then echo "uv 0.0.0-stub"; exit 0; fi
if [ "${1:-}" = "sync" ]; then exit 0; fi
exit 0
"""


def _installer_path(stub_dir: Path) -> str:
    """Return a PATH with the stub uv first and only the tools install.sh needs.

    The test passes no other host state, so a developer's own uv, hachi, or
    HACHI_* settings can't change what the installer does.
    """
    if sys.platform != "win32":
        return f"{stub_dir}:/usr/bin:/bin:/usr/sbin:/sbin"
    # Git Bash maps /usr/bin to its own folder, but git itself lives elsewhere.
    dirs = [str(stub_dir), str(Path(BASH or "").parent)]
    usr_bin = Path(BASH or "").parent.parent / "usr" / "bin"
    if usr_bin.is_dir():
        dirs.append(str(usr_bin))
    git = shutil.which("git")
    if git:
        dirs.append(str(Path(git).parent))
    return os.pathsep.join(dirs)


@needs_bash
def test_shell_installer_does_not_mistake_its_own_path_export_for_user_config(
    tmp_path: Path,
) -> None:
    """A PyPI install must still tell the user (or wire up) PATH.

    ``install_from_pypi`` prepends ``$BIN_DIR`` to ``PATH`` for the rest of the
    script. Step 4 then tested that same ``$PATH``, concluded "already on PATH",
    and skipped the shell-profile write, so on a fresh machine `hachi` was
    reported as configured while every *new* terminal still lacked it.
    """
    stub_dir = tmp_path / "stub"
    stub_dir.mkdir()
    uv = stub_dir / "uv"
    # write_bytes, not write_text: on Windows text mode would translate "\n" to
    # "\r\n" and bash would choke on the stub's shebang line.
    uv.write_bytes(_UV_STUB.encode("utf-8"))
    uv.chmod(0o755)

    home = tmp_path / "home"
    home.mkdir()
    env = {
        "HOME": home.as_posix(),
        "PATH": _installer_path(stub_dir),
        "SHELL": "/bin/zsh",
        "TERM": "dumb",
    }
    if sys.platform == "win32":
        # A Windows process needs these to start; nothing else from the host leaks in.
        env.update({k: os.environ[k] for k in ("SYSTEMROOT", "TEMP", "TMP") if k in os.environ})

    result = subprocess.run(
        [BASH, INSTALL_SH.as_posix()],
        env=env,
        stdin=subprocess.DEVNULL,  # no TTY: step 4 must report, not prompt
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=180,
        start_new_session=(sys.platform != "win32"),  # POSIX-only; ignored on Windows
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert "Installed 1 executable: hachi" in result.stdout, "the stub PyPI install should succeed"
    assert "is already on PATH" not in result.stdout, (
        "step 4 read the PATH the installer itself extended; new shells would still "
        f"not find hachi.\n--- output ---\n{result.stdout}"
    )
    assert "is not on PATH yet" in result.stdout, (
        "the user was never told ~/.local/bin still needs adding to their profile"
    )


# ── install.ps1 ──────────────────────────────────────────────────────────────


def test_powershell_installer_refreshes_process_path_after_uv_install() -> None:
    """Upstream's uv installer only edits the registry PATH.

    Without re-reading it into $env:Path, `Get-Command uv` still fails and the
    subsequent `uv sync` aborts under $ErrorActionPreference = "Stop".
    """
    text = INSTALL_PS1.read_text(encoding="utf-8")
    assert 'GetEnvironmentVariable("Path", "Machine")' in text
    assert 'GetEnvironmentVariable("Path", "User")' in text
    assert "$env:Path =" in text


def test_powershell_installer_disables_git_credential_prompt() -> None:
    text = INSTALL_PS1.read_text(encoding="utf-8")
    assert "GIT_TERMINAL_PROMPT" in text


def test_powershell_installer_checks_git_before_installing_uv() -> None:
    text = INSTALL_PS1.read_text(encoding="utf-8")
    assert text.index("Get-Command git") < text.index("astral.sh/uv/install.ps1")


def test_powershell_installer_has_no_non_ascii() -> None:
    """PowerShell 5.1 decodes a BOM-less script as ANSI → box drawing becomes mojibake."""
    raw = INSTALL_PS1.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf") or all(b < 0x80 for b in raw), (
        "install.ps1 must be ASCII-only (or UTF-8 with BOM) for PS 5.1"
    )


# ── root launcher shim ───────────────────────────────────────────────────────


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX permission bits do not exist on Windows")
def test_posix_launcher_is_executable() -> None:
    mode = SHIM.stat().st_mode
    assert mode & stat.S_IXUSR, "the repo-root `hachi` launcher must be executable"


def test_posix_launcher_resolves_both_venv_layouts() -> None:
    """It previously hard-coded .venv/Scripts (Windows) from a bash script."""
    text = SHIM.read_text(encoding="utf-8")
    assert ".venv/bin/hachi" in text
    assert ".venv/Scripts" in text
    # It must not exec the Windows layout unconditionally.
    exec_lines = [ln.strip() for ln in text.splitlines() if ln.strip().startswith("exec ")]
    assert exec_lines
    assert not any('exec "$(dirname "$0")/.venv/Scripts' in ln for ln in exec_lines)


def test_powershell_installer_checks_uv_sync_exit_code() -> None:
    """PS 5.1 does not treat a native non-zero exit as terminating.

    Without an explicit $LASTEXITCODE check a failed `uv sync` fell through and
    the installer printed the success banner anyway.
    """
    text = INSTALL_PS1.read_text(encoding="utf-8")
    sync = text.index('$syncCode = Invoke-Native "uv" @("sync")')
    tail = "\n".join(text[sync:].splitlines()[:4])
    assert "if ($syncCode -ne 0)" in tail, "uv sync exit code must be checked in install.ps1"
    assert "dependency install failed" in tail.lower()


def test_powershell_installer_blanks_askpass_helper() -> None:
    """GIT_TERMINAL_PROMPT=0 does not stop Git Credential Manager's GUI prompt."""
    text = INSTALL_PS1.read_text(encoding="utf-8")
    assert "GIT_ASKPASS" in text


def test_powershell_installer_preserves_the_live_path() -> None:
    """Assigning machine;user discards session-injected directories (conda, scoop)."""
    text = INSTALL_PS1.read_text(encoding="utf-8")
    assert '$env:Path = "$env:Path;' in text, "must prepend, not replace, the live PATH"
    assert "ExpandEnvironmentVariables" in text


def test_powershell_installer_finds_the_pypi_launcher_without_a_path_lookup() -> None:
    """A successful PyPI install must not trigger a repository clone.

    `uv tool install` writes `hachi.exe` into $BinDir but does not refresh the
    running process's PATH. Looking the command up with Get-Command hachi
    failed on a clean machine, so the installer reported PyPI as unavailable
    and cloned the whole repository as a fallback.
    """
    text = INSTALL_PS1.read_text(encoding="utf-8")
    assert text.index("astral.sh/uv/install.ps1") < text.index("uv tool dir --bin"), (
        "uv must exist before asking it for its tool bin directory"
    )
    pypi = text[text.index("if ($pypiCode -eq 0)") : text.index('if ($InstalledVia -ne "pypi")')]
    assert '"$BinDir\\hachi.exe"' in pypi, "check the launcher file, not a stale PATH"
    assert "Get-Command hachi -ErrorAction SilentlyContinue" not in pypi


def test_powershell_installer_writes_the_source_shim_into_the_wired_bin_dir() -> None:
    """Both install paths must put `hachi` in the directory step 4 persists."""
    text = INSTALL_PS1.read_text(encoding="utf-8")
    clone = text.index('"Getting the source"')
    step4 = text.index(PS1_PATH_STEP)
    source = text[clone:step4]
    assert 'Join-Path $BinDir "hachi.cmd"' in source
    assert "uv run --project" in source, "the shim must run the source checkout"


def test_powershell_installer_wires_the_launcher_directory_into_user_path() -> None:
    """`hachi` must work in new shells, not only the installer's session."""
    text = INSTALL_PS1.read_text(encoding="utf-8")
    step4 = text[text.index(PS1_PATH_STEP) :]
    assert 'SetEnvironmentVariable("Path", $newUserPath, "User")' in step4
    assert "$BinDir" in step4
    assert "Open a new terminal" in step4


def test_powershell_installer_keeps_expanded_path_and_does_not_throw_on_null_registry_path() -> (
    None
):
    """Fresh Windows accounts can have a null User PATH in the registry.

    ``[System.Environment]::ExpandEnvironmentVariables($null)`` throws
    ``ArgumentNullException``. Guard both registry lookups before expanding,
    and normalize existing User PATH entries (expanding ``%VAR%`` and
    canonicalizing slashes) when checking whether ``$BinDir`` is present.
    """
    text = INSTALL_PS1.read_text(encoding="utf-8")
    assert "ExpandEnvironmentVariables($machinePath)" not in text
    assert "ExpandEnvironmentVariables($userPath)" not in text
    norm_block = text[text.index("function Normalize-PathEntry") : text.index("# 1. Preconditions")]
    assert "ExpandEnvironmentVariables" in norm_block
    assert "GetFullPath" in norm_block
    step4 = text[text.index(PS1_PATH_STEP) :]
    assert "Normalize-PathEntry" in step4
    assert "$ProcessPathAtStart" in step4


def test_powershell_installer_does_not_abort_when_native_commands_write_to_stderr() -> None:
    """PowerShell 5.1 turns native stderr into a terminating error under Stop.

    git, uv, and ``& $HachiExe quickstart`` all write progress or notices to
    stderr even when they succeed. git and uv go through ``Invoke-Native``, which
    must run them under ``$ErrorActionPreference = "Continue"`` or in a separate
    process, and every caller must check the exit code it returns.
    """
    text = INSTALL_PS1.read_text(encoding="utf-8")
    lines = [ln.strip() for ln in text.splitlines()]

    def _pref_at(target: str) -> str:
        pref = "Stop"
        for line in lines:
            if line.startswith("$ErrorActionPreference ="):
                rhs = line.split("=", 1)[1].strip().strip('"')
                pref = "Stop" if rhs == "$prevPref" else rhs
            if target in line and not line.startswith("#"):
                return pref
        raise AssertionError(f"did not find {target!r} in install.ps1")

    for cmd in ("& $exe @arguments", "uv tool dir --bin", "& $HachiExe quickstart"):
        assert _pref_at(cmd) == "Continue", (
            f"{cmd!r} runs with $ErrorActionPreference=Stop; PS 5.1 aborts on native stderr"
        )

    direct = [ln for ln in lines if ln.startswith(("git ", "uv "))]
    assert direct == [], f"run these through Invoke-Native: {direct}"
    for code in ("$pypiCode", "$gitCode", "$syncCode"):
        assert f"{code} = Invoke-Native" in text
        assert f"if ({code} -" in text, f"{code} is never checked"


def test_powershell_installer_preserves_caller_working_directory_and_session() -> None:
    """Under ``irm ... | iex`` the script runs in the caller's PowerShell session.

    ``Set-Location`` strands the user's shell in ``.hachi-src`` and bare
    ``exit 1`` closes their terminal window before they can read the error.
    """
    text = INSTALL_PS1.read_text(encoding="utf-8")
    code_lines = [
        ln.strip() for ln in text.splitlines() if ln.strip() and not ln.strip().startswith("#")
    ]
    assert not any(ln.startswith("Set-Location ") for ln in code_lines), (
        "use Push-Location / Pop-Location so the caller's directory is restored"
    )
    assert any(ln.startswith("Push-Location ") for ln in code_lines)
    assert any(ln == "Pop-Location" for ln in code_lines)
    assert not any(ln == "exit 1" for ln in code_lines), (
        "bare `exit 1` closes the user's PowerShell window under `irm ... | iex`"
    )


def test_powershell_installer_handles_multiline_uv_tool_dir_output() -> None:
    """``([string]$array)`` joins lines with spaces and corrupts the path."""
    text = INSTALL_PS1.read_text(encoding="utf-8")
    assert "([string]$ToolBinLine)" not in text
    assert "Select-Object -Last 1" in text


def test_powershell_installer_reports_when_reopen_is_needed_for_hachi() -> None:
    """Tell the user clearly whether ``hachi`` is ready or needs a new shell.

    Running ``irm ... | iex`` executes in a pipeline scope or with a freshly
    updated User PATH, and PowerShell caches command lookups; the closing
    banner should also broadcast WM_SETTINGCHANGE or tell the user when to
    reopen PowerShell, and must use ``uv tool update-shell`` or persist PATH.
    """
    text = INSTALL_PS1.read_text(encoding="utf-8")
    step4 = text[text.index(PS1_PATH_STEP) :]
    # Broadcast or explicit guidance plus PATH update in current session.
    assert "$env:Path =" in step4
    assert '"tool", "install", "--upgrade", "--force"' in text, (
        "pass --force so a stale source-install hachi.cmd shim in $BinDir does not "
        "make `uv tool install` fail and fall back to cloning the repository"
    )


def test_powershell_installer_warns_when_quickstart_exits_early() -> None:
    """Match install.sh: an early quickstart exit should not abort the banner."""
    text = INSTALL_PS1.read_text(encoding="utf-8")
    setup_block = text[text.index("& $HachiExe quickstart") :]
    assert "$LASTEXITCODE" in setup_block
    assert "hachi quickstart" in setup_block


def test_powershell_installer_installs_global_shim_and_supports_pypi() -> None:
    text = INSTALL_PS1.read_text(encoding="utf-8")
    assert '"tool", "install"' in text
    assert "hachi-og" in text
    assert "hachi.cmd" in text
    assert 'SetEnvironmentVariable("Path"' in text
    assert "HACHI_NO_SETUP" in text


@pytest.mark.skipif(
    sys.platform == "win32",
    reason="the shim is a bash script; Windows cannot execute it (WinError 193)",
)
def test_posix_launcher_actually_runs() -> None:
    """Execute the shim, rather than merely re-asserting the mode bit.

    Checking only os.access(..., X_OK) would repeat what the preceding test
    asserts and never execute anything.

    Windows is excluded deliberately: `hachi` is a bash script, and the filesystem
    has no POSIX execute bit. The Windows launcher is `hachi.bat`, covered
    separately. Without this guard the assertion fails with WinError 193.
    """
    result = subprocess.run(
        [str(SHIM), "--version"],
        capture_output=True,
        text=True,
        timeout=120,
        cwd=str(REPO_ROOT),
        check=False,
    )
    assert result.returncode == 0, f"shim failed: {result.stdout} {result.stderr}"
    assert "hachi" in (result.stdout + result.stderr).lower()


# ── download progress ────────────────────────────────────────────────────────

_PYTHON = "Downloading cpython-3.14.5-windows-x86_64-none (download) (20.0MiB)\n"
_PYTHON_DONE = " Downloaded cpython-3.14.5-windows-x86_64-none (download)\n"
_PACKAGES = (
    "Resolved 54 packages in 127ms\n"
    "Downloading pillow (6.0MiB)\nDownloading anthropic (3.0MiB)\nDownloading rich (1024.0KiB)\n"
)

PROGRESS_CASES = [
    pytest.param("", ("step", -1, "0.0", "0.0"), id="nothing-yet"),
    pytest.param(_PYTHON, ("python", -1, "0.0", "20.0"), id="python-shows-its-size"),
    pytest.param(
        _PYTHON + _PYTHON_DONE + _PACKAGES,
        ("packages", 0, "0.0", "10.0"),
        id="python-does-not-count-toward-packages",
    ),
    pytest.param(
        _PACKAGES + " Downloaded pillow\n", ("packages", 60, "6.0", "10.0"), id="weighted-by-size"
    ),
    pytest.param(
        _PACKAGES + " Downloaded pillow\n Downloaded anthropic\n Downloaded rich\n",
        ("packages", 99, "10.0", "10.0"),
        id="not-100-while-small-packages-remain",
    ),
    pytest.param(
        _PACKAGES + "Prepared 54 packages in 4.13s\n", ("step", -1, "0.0", "0.0"), id="installing"
    ),
    pytest.param(
        "Receiving objects:   7% (1/14)\rReceiving objects:  42% (6/14)\r",
        ("step", 42, "0.0", "0.0"),
        id="git-latest-percent",
    ),
]


@needs_bash
@pytest.mark.parametrize(("log", "expected"), PROGRESS_CASES)
def test_shell_installer_reports_real_download_progress(
    log: str, expected: tuple[str, int, str, str]
) -> None:
    text = INSTALL_SH.read_text(encoding="utf-8")
    start = text.index("install_progress() {")
    function = text[start : text.index("\n}\n", start) + 3]

    result = subprocess.run(
        [BASH, "-c", f"{function}\ninstall_progress"],
        input=log.encode(),
        capture_output=True,
        timeout=30,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    phase, percent, finished, total = result.stdout.decode().split()
    want_phase, want_percent, want_finished, want_total = expected
    assert (phase, int(percent)) == (want_phase, want_percent)
    assert (float(finished), float(total)) == (float(want_finished), float(want_total))


@pytest.mark.skipif(sys.platform != "win32", reason="needs Windows PowerShell")
def test_powershell_installer_reports_real_download_progress(tmp_path: Path) -> None:
    """Both installers must read the same output the same way."""
    text = INSTALL_PS1.read_text(encoding="utf-8")
    start = text.index("function Get-InstallProgress")
    script = [text[start : text.index("\n}\n", start) + 3]]
    for i, case in enumerate(PROGRESS_CASES):
        log = tmp_path / f"{i}.log"
        log.write_bytes(str(case.values[0]).encode())
        script.append(
            f"$s = Get-InstallProgress ([System.IO.File]::ReadAllText('{log}')) 'step'\n"
            'Write-Output "$($s.Label)|$($s.Percent)|$($s.Detail)"'
        )
    path = tmp_path / "progress.ps1"
    path.write_text("\n".join(script), encoding="ascii")

    result = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(path)],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )

    labels = {"step": "step", "python": "Downloading Python", "packages": "Downloading Hachi"}
    expected = []
    for case in PROGRESS_CASES:
        phase, percent, finished, total = case.values[1]
        details = {"python": f"{total} MB", "packages": f"{finished} / {total} MB"}
        detail = details.get(phase, "")
        expected.append(f"{labels[phase]}|{percent}|{detail}")
    assert result.stdout.splitlines() == expected, result.stderr


@needs_bash
def test_shell_installer_shows_the_output_and_fails_when_a_step_fails(tmp_path: Path) -> None:
    """A quiet install must still say why it failed, and must not claim success."""
    stub_dir = tmp_path / "stub"
    stub_dir.mkdir()
    for name, body in {
        "uv": 'echo "error: no space left on device" >&2; exit 2',
        "git": 'echo "fatal: unable to access" >&2; exit 128',
    }.items():
        stub = stub_dir / name
        stub.write_bytes(f"#!/usr/bin/env bash\n{body}\n".encode())
        stub.chmod(0o755)
    home = tmp_path / "home"
    home.mkdir()
    env = {"HOME": home.as_posix(), "PATH": _installer_path(stub_dir), "TERM": "dumb"}
    if sys.platform == "win32":
        env.update({k: os.environ[k] for k in ("SYSTEMROOT", "TEMP", "TMP") if k in os.environ})

    result = subprocess.run(
        [BASH, INSTALL_SH.as_posix()],
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
        check=False,
    )

    output = result.stdout + result.stderr
    assert result.returncode != 0
    assert "no space left on device" in output
    assert "unable to access" in output
    assert "Installed Hachi" not in output
