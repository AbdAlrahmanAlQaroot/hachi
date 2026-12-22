"""Configurable file malware scanner policy and status helpers (BB-336).

Replaces hardcoded ``NoOpScanner`` wiring with a fail-closed resolver driven by
``FileSettings.scan_hook`` and derives an explicit ``scan_status`` (``unscanned``,
``clean``, or ``quarantined``) so callers never mistake an unscanned upload for
a verified clean file.
"""

from __future__ import annotations

import logging
import shutil
import subprocess
from typing import IO, TYPE_CHECKING, Literal

from hachi.core.errors import HachiError

if TYPE_CHECKING:
    from hachi.core.storage._files import ScanResult, VirusScanHook

_logger = logging.getLogger(__name__)

ScanStatus = Literal["unscanned", "clean", "quarantined"]

_DEFAULT_CLAMAV_TIMEOUT_S = 60.0


class ScannerConfigurationError(HachiError, ValueError):
    """Raised when ``files.scan_hook`` names an unknown or unavailable scanner."""

    def __init__(self, detail: str) -> None:
        """Create a fail-closed scanner configuration error."""
        super().__init__(
            detail,
            code="storage.scanner_not_configured",
            http_status=503,
        )


class RejectAllScanner:
    """Fail-closed scanner policy that quarantines all uploaded files."""

    def scan(self, file_id: str, data: IO[bytes]) -> ScanResult:
        """Quarantine every upload when policy forbids unscanned ingestion."""
        del file_id, data
        from hachi.core.storage._files import ScanResult

        return ScanResult(
            safe=False,
            threat="uploads_blocked_by_policy",
            scanner="RejectAllScanner",
        )


class ClamAVCommandScanner:
    """Invoke local ``clamscan`` via subprocess without a shell."""

    def __init__(
        self,
        binary: str,
        *,
        timeout_s: float = _DEFAULT_CLAMAV_TIMEOUT_S,
    ) -> None:
        """Configure the scanner with a resolved ``clamscan`` executable path."""
        self._binary = binary
        self._timeout_s = timeout_s

    @classmethod
    def from_path(cls) -> ClamAVCommandScanner:
        """Locate ``clamscan`` on ``PATH`` or fail closed."""
        binary = shutil.which("clamscan")
        if not binary:
            raise ScannerConfigurationError(
                "Configured files.scan_hook 'clamav' requires 'clamscan' on PATH"
            )
        return cls(binary=binary)

    def scan(self, file_id: str, data: IO[bytes]) -> ScanResult:
        """Stream *data* to ``clamscan --no-summary -`` and map its exit code."""
        from hachi.core.storage._files import ScanResult

        data.seek(0)
        proc = subprocess.run(  # noqa: S603
            [self._binary, "--no-summary", "-"],
            input=data.read(),
            capture_output=True,
            timeout=self._timeout_s,
            shell=False,
            check=False,
        )
        data.seek(0)
        if proc.returncode == 0:
            return ScanResult(safe=True, threat=None, scanner="ClamAVCommandScanner")
        if proc.returncode == 1:
            stdout = proc.stdout.decode("utf-8", errors="replace").strip()
            threat = stdout or f"malware detected in {file_id}"
            return ScanResult(safe=False, threat=threat, scanner="ClamAVCommandScanner")
        stderr = proc.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"clamscan failed (exit {proc.returncode}): {stderr or 'unknown error'}")


def resolve_scanner(scan_hook: str) -> VirusScanHook:
    """Resolve ``FileSettings.scan_hook`` into a concrete ``VirusScanHook``.

    Supported values:
    - ``"noop"`` (default): accepts uploads and marks ``scan_status="unscanned"``.
    - ``"clamav"``: scans via local ``clamscan`` (fails closed if missing).
    - ``"reject"``: quarantines all uploads by policy.
    """
    from hachi.core.storage._files import NoOpScanner

    hook = scan_hook.strip().lower() or "noop"
    if hook == "noop":
        _logger.debug("FilePipeline: files.scan_hook='noop'; uploads will be marked unscanned")
        return NoOpScanner()
    if hook == "clamav":
        return ClamAVCommandScanner.from_path()
    if hook == "reject":
        return RejectAllScanner()
    raise ScannerConfigurationError(
        f"Unknown files.scan_hook {scan_hook!r}. Supported values: 'noop', 'clamav', 'reject'."
    )


def derive_scan_status(result: ScanResult) -> ScanStatus:
    """Derive explicit ``ScanStatus`` from a scanner's ``ScanResult``."""
    if not result.safe:
        return "quarantined"
    if result.scanner == "NoOpScanner":
        return "unscanned"
    return "clean"
