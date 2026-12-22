# Hachi one-liner installer (Windows / PowerShell)
#
#   irm https://raw.githubusercontent.com/OpenGigantic/hachi/main/install.ps1 | iex
#
# Bootstraps uv (which manages Python 3.11+), installs Hachi (via PyPI when
# published or from source as an automatic fallback), puts `hachi` on User PATH,
# and launches the interactive inline guided setup (`hachi quickstart`).
#
# Environment overrides:
#   HACHI_REPO        Source git repo URL (default: https://github.com/OpenGigantic/hachi)
#   HACHI_REF         Git branch/tag to pin for source installs (e.g. v0.1.0)
#   HACHI_VERSION     PyPI version to pin (e.g. 0.1.0)
#   HACHI_HOME        Source checkout directory (default: %USERPROFILE%\.hachi-src)
#   HACHI_FROM_SOURCE Set to 1 to force a source install instead of PyPI
#   HACHI_NO_SETUP    Set to 1 to skip launching the interactive setup wizard
#Requires -Version 5
$OriginalErrorActionPreference = $ErrorActionPreference
$OriginalGitTerminalPrompt = $env:GIT_TERMINAL_PROMPT
$OriginalGitAskpass = $env:GIT_ASKPASS
$ErrorActionPreference = "Stop"

$RepoUrl = if ($env:HACHI_REPO) { $env:HACHI_REPO } else { "https://github.com/OpenGigantic/hachi" }
# Pin what you install. Empty means the default branch, so re-running later
# silently upgrades. Set HACHI_REF=v0.1.0 for a reproducible install.
$HachiRef = $env:HACHI_REF
$HachiVersion = $env:HACHI_VERSION
$FromSource = ($env:HACHI_FROM_SOURCE -eq "1")
$NoSetup = ($env:HACHI_NO_SETUP -eq "1")
$InstallDir = if ($env:HACHI_HOME) { $env:HACHI_HOME } else { "$env:USERPROFILE\.hachi-src" }
# Capture the caller's PATH before Step 2 (uv's own installer edits the
# registry User PATH, which would otherwise make Step 4 think every open
# terminal already had $BinDir on PATH).
$ProcessPathAtStart = $env:Path

# Animate only on a real console. Logs and CI get plain lines instead.
$Live = [Environment]::UserInteractive -and -not [Console]::IsOutputRedirected
# Windows Terminal and VS Code ship fonts with these glyphs; the older console may not.
$RichGlyphs = $Live -and ($env:WT_SESSION -or $env:TERM_PROGRAM -eq "vscode")
$Esc = [char]27
$Glyph = if ($RichGlyphs) {
    @{ Ok = [string][char]0x2713; Fill = [string][char]0x2501; Rest = [string][char]0x2501
       Spin = @(0x280B, 0x2819, 0x2839, 0x2838, 0x283C, 0x2834, 0x2826, 0x2827, 0x2807, 0x280F | ForEach-Object { [string][char]$_ }) }
}
else {
    @{ Ok = "+"; Fill = "#"; Rest = "-"; Spin = @("|", "/", "-", "\") }
}

function Paint($text, $style) {
    if (-not $RichGlyphs) { return $text }
    $code = switch ($style) {
        "accent" { "38;2;224;97;74" }
        "dim" { "38;2;120;116;128" }
        "rest" { "38;2;62;58;70" }
        "ok" { "32" }
        "bold" { "1" }
    }
    return "$Esc[${code}m$text$Esc[0m"
}
function Ok($message) { Write-Host "  $(Paint $Glyph.Ok 'ok') $message" }
function Info($message) { Write-Host "  $message" }
function Warn($message) { Write-Host "  ! $message" -ForegroundColor Yellow }

# Turn the output of uv or git into a label, a percentage, and a size.
# uv names each large download with its size, and says when each one finishes, so
# the percentage is finished megabytes out of announced megabytes. Python comes
# first and is a single file, so it shows its size instead of a percentage that
# would sit at 0. Percent is -1 when there is nothing to measure.
function Get-InstallProgress($text, $label) {
    $state = @{ Label = $label; Percent = -1; Detail = "" }
    $git = [regex]::Matches($text, 'Receiving objects:\s+(\d+)%')
    if ($git.Count) {
        $state.Percent = [int]$git[$git.Count - 1].Groups[1].Value
        return $state
    }
    if ($text -match '(?m)^\s*(Prepared|Installed) \d+ package') { return $state }

    $sizes = @{}
    foreach ($m in [regex]::Matches($text, '(?m)^\s*Downloading (\S+) .*?\(([\d.]+)([KMG])iB\)')) {
        $scale = switch ($m.Groups[3].Value) { "K" { 1 / 1024 } "M" { 1 } "G" { 1024 } }
        $sizes[$m.Groups[1].Value] = $scale * [double]::Parse(
            $m.Groups[2].Value, [System.Globalization.CultureInfo]::InvariantCulture)
    }
    $done = @{}
    foreach ($m in [regex]::Matches($text, '(?m)^\s*Downloaded (\S+)')) { $done[$m.Groups[1].Value] = $true }

    $culture = [System.Globalization.CultureInfo]::InvariantCulture
    $python = @($sizes.Keys | Where-Object { $_ -like "cpython-*" -and -not $done[$_] })
    if ($python.Count) {
        $state.Label = "Downloading Python"
        $state.Detail = [string]::Format($culture, "{0:0.0} MB", $sizes[$python[0]])
        return $state
    }
    $names = @($sizes.Keys | Where-Object { $_ -notlike "cpython-*" })
    if (-not $names.Count) { return $state }
    $state.Label = "Downloading Hachi"

    $total = 0.0; $finished = 0.0
    foreach ($name in $names) {
        $total += $sizes[$name]
        if ($done[$name]) { $finished += $sizes[$name] }
    }
    # Smaller packages have no size line, so 100% waits for uv to say it is done.
    $state.Percent = [Math]::Min(99, [int][Math]::Floor(100 * $finished / $total))
    $state.Detail = [string]::Format($culture, "{0:0.0} / {1:0.0} MB", $finished, $total)
    return $state
}

function Write-ProgressLine($state, $shown, $frame) {
    $spin = $Glyph.Spin[$frame % $Glyph.Spin.Count]
    $label = $state.Label.PadRight(20)
    $line = "  $(Paint $spin 'accent') $label"
    $used = 4 + $label.Length
    if ($state.Percent -ge 0) {
        $width = 28
        $fill = [int][Math]::Floor($width * $shown / 100)
        $line += (Paint ($Glyph.Fill * $fill) "accent") + (Paint ($Glyph.Rest * ($width - $fill)) "rest")
        $line += " {0,3}%  " -f $shown
        $used += $width + 7
    }
    if ($state.Detail) { $line += Paint $state.Detail "dim"; $used += $state.Detail.Length }
    # Overwrite and pad instead of clearing first, so the line never blinks.
    # Write-Host keeps the glyphs that [Console]::Write loses to the code page.
    Write-Host -NoNewline ("`r$line" + (" " * [Math]::Max(0, 78 - $used)))
}

function Read-SharedText($path) {
    $stream = [System.IO.File]::Open($path, "Open", "Read", "ReadWrite")
    try { return (New-Object System.IO.StreamReader($stream)).ReadToEnd() }
    finally { $stream.Dispose() }
}

# Run a native command behind one progress line. Its output goes to a log that is
# shown only on failure. Returns the exit code, and leaves the log in $script:NativeLog.
function Invoke-Native($exe, $arguments, $label, $workDir = (Get-Location -PSProvider FileSystem).ProviderPath) {
    $script:NativeLog = ""
    if (-not $Live) {
        Info "$label..."
        # PS 5.1 turns native stderr into a terminating error under Stop.
        $prevPref = $ErrorActionPreference
        $ErrorActionPreference = "Continue"
        Push-Location $workDir
        try { & $exe @arguments 2>&1 | ForEach-Object { "$_" } | Out-Host }
        finally {
            Pop-Location
            $ErrorActionPreference = $prevPref
        }
        return $LASTEXITCODE
    }

    $outFile = [System.IO.Path]::GetTempFileName()
    $errFile = [System.IO.Path]::GetTempFileName()
    $quoted = $arguments | ForEach-Object { if ($_ -match '[\s<>&|]') { "`"$_`"" } else { $_ } }
    $process = $null
    try {
        [Console]::CursorVisible = $false
        $process = Start-Process -FilePath (Get-Command $exe -CommandType Application | Select-Object -First 1).Source `
            -ArgumentList $quoted -WorkingDirectory $workDir -NoNewWindow -PassThru `
            -RedirectStandardOutput $outFile -RedirectStandardError $errFile
        # Reading the handle now keeps ExitCode available after the process ends.
        $null = $process.Handle
        $shown = 0; $frame = 0; $phase = ""
        while (-not $process.HasExited) {
            $state = Get-InstallProgress (Read-SharedText $errFile) $label
            if ($state.Label -ne $phase) {
                if ($phase -eq "Downloading Hachi") {
                    Write-ProgressLine @{ Label = $phase; Percent = 100; Detail = "" } 100 $frame
                    Start-Sleep -Milliseconds 200
                }
                $phase = $state.Label
                $shown = 0
            }
            # Ease toward the real value, and never run past it or backward.
            if ($state.Percent -gt $shown) { $shown += [int][Math]::Ceiling(($state.Percent - $shown) / 3) }
            Write-ProgressLine $state $shown $frame
            $frame++
            Start-Sleep -Milliseconds 80
        }
        $process.WaitForExit()
        $script:NativeLog = (Read-SharedText $errFile) + (Read-SharedText $outFile)
        Write-Host -NoNewline ("`r" + (" " * 78) + "`r")
        if ($process.ExitCode -ne 0) {
            ($script:NativeLog -split "\r?\n|\r" | Where-Object { $_ } | Select-Object -Last 12) |
                ForEach-Object { Write-Host "    $_" -ForegroundColor DarkGray }
        }
        return $process.ExitCode
    }
    finally {
        # Ctrl+C lands here with the child still running.
        if ($process -and -not $process.HasExited) { $process.Kill() }
        [Console]::CursorVisible = $true
        Remove-Item -Force -ErrorAction SilentlyContinue $outFile, $errFile
    }
}

# Never let git block on a credential prompt (fails fast instead of hanging).
# GIT_TERMINAL_PROMPT only covers *terminal* prompts - Git Credential Manager
# (Git for Windows' default helper) pops a GUI dialog instead, which still blocks
# a headless install. Blank the askpass helper too.
$env:GIT_TERMINAL_PROMPT = "0"
$env:GIT_ASKPASS = ""

# This file stays ASCII: PowerShell 5.1 decodes a script without a BOM as ANSI, so
# the glyphs above are built from character codes.
Write-Host ""
Write-Host "  $(Paint 'hachi' 'accent')  $(Paint 'installer' 'dim')"
Write-Host ""

function Restore-Session {
    $script:ErrorActionPreference = $OriginalErrorActionPreference
    $env:GIT_TERMINAL_PROMPT = $OriginalGitTerminalPrompt
    $env:GIT_ASKPASS = $OriginalGitAskpass
}

function Fail($message) {
    Write-Host "  Error: $message" -ForegroundColor Red
    Restore-Session
    # Throw instead of calling `exit 1`: under `irm ... | iex`, `exit` closes
    # the user's PowerShell window before they can read the error message.
    throw $message
}

function Expand-SafePath($value) {
    if ([string]::IsNullOrWhiteSpace($value)) { return "" }
    return [System.Environment]::ExpandEnvironmentVariables($value)
}

function Normalize-PathEntry($entry) {
    if ([string]::IsNullOrWhiteSpace($entry)) { return "" }
    $expanded = [System.Environment]::ExpandEnvironmentVariables($entry.Trim())
    try {
        return [System.IO.Path]::GetFullPath($expanded).TrimEnd("\")
    }
    catch {
        return $expanded.TrimEnd("\")
    }
}

# 1. Preconditions first - no point bootstrapping a Python toolchain only to
#    discover git is missing afterwards (required for source fallback).
if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    Fail "git is required but not installed. Install git and re-run."
}

# 2. Ensure uv (it provisions a suitable Python 3.11+ automatically).
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Info "Getting uv, which manages Python for Hachi..."
    $prevProgress = $ProgressPreference
    $ProgressPreference = "SilentlyContinue"
    try { Invoke-RestMethod https://astral.sh/uv/install.ps1 | Invoke-Expression *> $null }
    finally { $ProgressPreference = $prevProgress }

    # The upstream installer only edits the *registry* PATH; it does not refresh
    # this process. Without re-reading the user PATH here, `Get-Command uv`
    # still fails and the `uv sync` below aborts under $ErrorActionPreference=Stop.
    #
    # Prepend rather than replace: assigning machine;user discards directories
    # injected into this session (conda, scoop, wrapper shims), and the registry
    # values can still contain unexpanded %VAR% entries or be null on a fresh user.
    $machinePath = Expand-SafePath ([System.Environment]::GetEnvironmentVariable("Path", "Machine"))
    $userPath = Expand-SafePath ([System.Environment]::GetEnvironmentVariable("Path", "User"))
    $env:Path = "$env:Path;" + $machinePath + ";" + $userPath

    if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
        Write-Host "Close and reopen PowerShell, then re-run this installer." -ForegroundColor Red
        Fail "uv was installed but is not on PATH for this session."
    }
}

# uv writes `hachi.exe` into its tool executable directory. Ask uv where that
# is instead of assuming ~/.local/bin: UV_TOOL_BIN_DIR and XDG overrides move it.
$prevPref = $ErrorActionPreference
$ErrorActionPreference = "Continue"
$ToolBinLines = @(uv tool dir --bin 2>$null | Where-Object { -not [string]::IsNullOrWhiteSpace($_) })
$toolBinCode = $LASTEXITCODE
$ErrorActionPreference = $prevPref
$ToolBinLine = $ToolBinLines | Select-Object -Last 1
$BinDir = if ($toolBinCode -eq 0 -and $ToolBinLine) {
    [System.IO.Path]::GetFullPath($ToolBinLine.Trim())
} else {
    [System.IO.Path]::GetFullPath("$env:USERPROFILE\.local\bin")
}

# 3. Install Hachi - prefer published PyPI wheel via `uv tool install` unless
#    HACHI_FROM_SOURCE=1, HACHI_REF, or HACHI_REPO is set. Fall back to a git
#    source install automatically if PyPI isn't reachable yet.
$InstalledVia = "source"
$HachiExe = $null

$TryPyPI = (-not $FromSource) -and (-not $HachiRef) -and (-not $env:HACHI_REPO)
if ($TryPyPI) {
    $pkgSpec = if ($HachiVersion) { "hachi-og==$HachiVersion" } else { "hachi-og" }
    # Pass --force so a stale source-install hachi.cmd or hachi.exe in $BinDir
    # never causes uv to refuse the install and trigger a git clone fallback.
    $toolArgs = @("tool", "install", "--upgrade", "--force", "--python", ">=3.11", $pkgSpec)
    $pypiCode = Invoke-Native "uv" $toolArgs "Installing Hachi"

    if ($pypiCode -eq 0) {
        # `uv tool install` creates its launcher on disk but does not refresh
        # this process's PATH. Get-Command therefore failed even though PyPI
        # succeeded, and the installer cloned the repository for nothing.
        # Check the file directly instead of searching a stale PATH.
        $HachiExe = Get-Command "$BinDir\hachi.exe" -ErrorAction SilentlyContinue
        if (-not $HachiExe) {
            $HachiExe = Get-Command "$BinDir\hachi.cmd" -ErrorAction SilentlyContinue
        }
        if ($HachiExe) {
            $HachiExe = $HachiExe.Source
            $InstalledVia = "pypi"
            # Remove any leftover source shim so PowerShell/cmd resolves hachi.exe.
            $staleShim = Join-Path $BinDir "hachi.cmd"
            if ($HachiExe -ine $staleShim -and (Test-Path $staleShim)) {
                Remove-Item -Force -ErrorAction SilentlyContinue $staleShim
            }
        }
        else {
            Warn "hachi was installed but no launcher was found in $BinDir."
        }
    }
    if ($InstalledVia -ne "pypi") {
        Warn "Could not install from PyPI. Installing from source instead."
    }
}

if ($InstalledVia -ne "pypi") {
    # Fetch (or update) the source. $env:GIT_TERMINAL_PROMPT=0 and GIT_ASKPASS=""
    # turn a credential prompt into a clean failure rather than an indefinite hang.
    if (Test-Path "$InstallDir\.git") {
        $gitCode = Invoke-Native "git" @("-C", $InstallDir, "pull", "--ff-only", "--progress") "Updating the source"
        if ($gitCode -ne 0) {
            Write-Host "  Remove that directory and re-run, or set HACHI_HOME to a fresh path." -ForegroundColor Red
            Fail "could not update $InstallDir (local changes or rewritten history)."
        }
    }
    else {
        $cloneArgs = @("clone", "--progress", "--depth", "1")
        if ($HachiRef) { $cloneArgs += @("--branch", $HachiRef) }
        $gitCode = Invoke-Native "git" ($cloneArgs + @($RepoUrl, $InstallDir)) "Getting the source"
        if ($gitCode -ne 0) {
            Fail "git clone failed. If the repository is private, this installer cannot fetch it."
        }
    }

    $syncCode = Invoke-Native "uv" @("sync") "Installing Hachi" $InstallDir
    if ($syncCode -ne 0) {
        Fail "dependency install failed. Run 'uv sync' in $InstallDir to see the full error."
    }

    # Drop a global hachi.cmd launcher into the same bin directory used by a
    # PyPI install, so both paths give new shells one discoverable `hachi`.
    New-Item -ItemType Directory -Force -Path $BinDir | Out-Null
    $shimPath = Join-Path $BinDir "hachi.cmd"
    $shimBody = "@echo off`r`nuv run --project `"$InstallDir`" hachi %*`r`n"
    [System.IO.File]::WriteAllText($shimPath, $shimBody, [System.Text.Encoding]::ASCII)
    $HachiExe = $shimPath
}
$installed = [regex]::Match($script:NativeLog, '(?m)^\s*[+~] hachi-og==(\S+)').Groups[1].Value
Ok ("Installed Hachi $installed".TrimEnd() + $(if ($InstalledVia -eq "source") { " from source" }))

# 4. Ensure the directory that holds `hachi` is on the persistent User PATH.
$normalizedBinDir = Normalize-PathEntry $BinDir
$startParts = if ($ProcessPathAtStart) { $ProcessPathAtStart -split ";" | Where-Object { $_ } } else { @() }
$wasOnStartPath = [bool]($startParts | Where-Object { (Normalize-PathEntry $_) -ieq $normalizedBinDir })
$currentUserPath = [System.Environment]::GetEnvironmentVariable("Path", "User")
$userParts = if ($currentUserPath) { $currentUserPath -split ";" | Where-Object { $_ } } else { @() }
$pathUpdated = $false
if (-not ($userParts | Where-Object { (Normalize-PathEntry $_) -ieq $normalizedBinDir })) {
    $trimmedUserPath = if ($currentUserPath) { $currentUserPath.TrimEnd(";") } else { "" }
    $newUserPath = if ($trimmedUserPath) { "$trimmedUserPath;$BinDir" } else { $BinDir }
    [System.Environment]::SetEnvironmentVariable("Path", $newUserPath, "User")
    $pathUpdated = $true
    Ok "Added hachi to your PATH"
}
if (-not ($env:Path -split ";" | Where-Object { (Normalize-PathEntry $_) -ieq $normalizedBinDir })) {
    $env:Path = "$BinDir;$env:Path"
}

# 5. Launch the interactive inline guided setup - only when a human is present.
#    Setup says how it ended and what to type next, also when the person cancels it
#    (exit code 130), so only a crash needs a message here.
$ranSetup = $false
if ($NoSetup) {
    Info "Skipping guided setup (HACHI_NO_SETUP=1). Run 'hachi quickstart' when ready."
}
elseif ([Environment]::UserInteractive -and -not [Console]::IsInputRedirected) {
    $prevPref = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    & $HachiExe quickstart
    $setupCode = $LASTEXITCODE
    $ErrorActionPreference = $prevPref
    $ranSetup = $true
    if ($setupCode -ne 0 -and $setupCode -ne 130) {
        Info "Setup did not finish. Run 'hachi quickstart' whenever you're ready."
    }
}
else {
    Info "Installed (non-interactive session - skipping guided setup)."
}

# Restore caller session settings (`irm ... | iex` runs in the live shell).
Restore-Session

Write-Host ""
if ($pathUpdated -or -not $wasOnStartPath) {
    Info "Open a new terminal before you type $(Paint 'hachi' 'bold'), so it picks up the new PATH."
}
elseif (-not $ranSetup) {
    Info "Type $(Paint 'hachi' 'bold') to start it any time."
}
