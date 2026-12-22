#!/usr/bin/env bash
#
# Hachi one-liner installer (macOS / Linux)
#
#   curl -fsSL https://raw.githubusercontent.com/OpenGigantic/hachi/main/install.sh | bash
#
# Bootstraps uv (which manages Python 3.11+), installs Hachi (via PyPI when
# published or from source as an automatic fallback), puts `hachi` on PATH, and
# launches the interactive inline guided setup (`hachi quickstart`).
#
# Environment overrides:
#   HACHI_REPO        Source git repo URL (default: https://github.com/OpenGigantic/hachi)
#   HACHI_REF         Git branch/tag to pin for source installs (e.g. v0.1.0)
#   HACHI_VERSION     PyPI version to pin (e.g. 0.1.0)
#   HACHI_HOME        Source checkout directory (default: ~/.hachi-src)
#   HACHI_FROM_SOURCE Set to 1 to force a source install instead of PyPI
#   HACHI_NO_SETUP    Set to 1 to skip launching the interactive setup wizard
set -euo pipefail

REPO_URL="${HACHI_REPO:-https://github.com/OpenGigantic/hachi}"
# Pin what you install. Empty means "the default branch", so re-running this
# installer later silently upgrades to whatever main is at that moment. Set
# HACHI_REF=v0.1.0 for a reproducible install.
HACHI_REF="${HACHI_REF:-}"
HACHI_VERSION="${HACHI_VERSION:-}"
HACHI_FROM_SOURCE="${HACHI_FROM_SOURCE:-0}"
HACHI_NO_SETUP="${HACHI_NO_SETUP:-0}"
INSTALL_DIR="${HACHI_HOME:-$HOME/.hachi-src}"
BIN_DIR="$HOME/.local/bin"

# PATH exactly as this shell inherited it, captured before any step below
# exports into it. Step 4 must decide on THIS, not on the PATH our own install
# may have extended: a PyPI `uv tool install` prepends $BIN_DIR to PATH for the
# rest of the script, which made step 4 conclude "already on PATH" and skip the
# shell-profile write on machines where new shells still had no `hachi`.
PATH_AT_START="$PATH"

# Never let git block on a credential prompt. Under `curl … | bash` this
# script's stdin IS the pipe, so an interactive git prompt consumes the rest of
# the script and the install hangs forever with no output. Fail fast instead.
export GIT_TERMINAL_PROMPT=0

# Animate only on a real terminal. Logs and CI get plain lines instead.
LIVE=0
if [ -t 1 ] && [ "${TERM:-dumb}" != "dumb" ]; then
  LIVE=1
  C_RESET=$'\033[0m'
  C_ACCENT=$'\033[38;5;167m'
  C_REST=$'\033[38;5;238m'
  C_GREEN=$'\033[32m'
  C_YELLOW=$'\033[33m'
  C_RED=$'\033[31m'
  C_BOLD=$'\033[1m'
  C_DIM=$'\033[2m'
else
  C_RESET='' C_ACCENT='' C_REST='' C_GREEN='' C_YELLOW='' C_RED='' C_BOLD='' C_DIM=''
fi

ok()   { printf '  %s✓%s %s\n' "$C_GREEN" "$C_RESET" "$1"; }
info() { printf '  %s\n' "$1"; }
warn() { printf '  %s!%s %s\n' "$C_YELLOW" "$C_RESET" "$1"; }
err()  { printf '  %sError:%s %s\n' "$C_RED" "$C_RESET" "$1" >&2; }

# Read uv or git output on stdin, and print "phase percent finished_mb total_mb".
# uv names each large download with its size, and says when each one finishes, so
# the percentage is finished megabytes out of announced megabytes. Python comes
# first and is a single file, so it shows its size instead of a percentage that
# would sit at 0. The percent is -1 when there is nothing to measure.
install_progress() {
  tr '\r' '\n' | LC_ALL=C awk '
    /Receiving objects:/ { match($0, /[0-9]+%/); git = substr($0, RSTART, RLENGTH - 1); has_git = 1 }
    /^ *(Prepared|Installed) [0-9]+ package/ { finished = 1 }
    $1 == "Downloading" {
      size = $NF; gsub(/[()]/, "", size)
      scale = size ~ /KiB$/ ? 1 / 1024 : size ~ /GiB$/ ? 1024 : 1
      mb[$2] = size * scale
    }
    $1 == "Downloaded" { done[$2] = 1 }
    END {
      if (has_git) { print "step", git, 0, 0; exit }
      if (finished) { print "step", -1, 0, 0; exit }
      for (name in mb) {
        if (name ~ /^cpython-/) { if (!(name in done)) python = mb[name]; continue }
        total += mb[name]
        if (name in done) got += mb[name]
      }
      if (python) { printf "python -1 0 %.1f\n", python; exit }
      if (!total) { print "step", -1, 0, 0; exit }
      # Smaller packages have no size line, so 100% waits for uv to say it is done.
      percent = int(100 * got / total); if (percent > 99) percent = 99
      printf "packages %d %.1f %.1f\n", percent, got, total
    }'
}

STEP_LOG=""
STEP_PID=""
cleanup() {
  # A background command ignores Ctrl+C, so stop it here.
  if [ -n "$STEP_PID" ]; then kill "$STEP_PID" 2>/dev/null || true; fi
  if [ -n "$STEP_LOG" ]; then rm -f "$STEP_LOG"; fi
  if [ "$LIVE" -eq 1 ]; then printf '\033[?25h'; fi
}
trap cleanup EXIT
trap 'printf "\n"; exit 130' INT TERM

draw_progress() {
  local label="$1" percent="$2" shown="$3" detail="$4" frame="$5"
  local spin=('⠋' '⠙' '⠹' '⠸' '⠼' '⠴' '⠦' '⠧' '⠇' '⠏') full='' rest='' i
  printf '\r  %s%s%s %-20s' "$C_ACCENT" "${spin[$((frame % 10))]}" "$C_RESET" "$label"
  if [ "$percent" -ge 0 ]; then
    for ((i = 0; i < 28; i++)); do
      if [ "$i" -lt $((shown * 28 / 100)) ]; then full+='━'; else rest+='━'; fi
    done
    printf '%s%s%s%s%s %3d%%  ' "$C_ACCENT" "$full" "$C_REST" "$rest" "$C_RESET" "$shown"
  fi
  printf '%s%s%s\033[K' "$C_DIM" "$detail" "$C_RESET"
}

# Run a command behind one progress line: run_step <label> <command...>
# Its output goes to a log that is shown only on failure. Stdin is always
# /dev/null: under `curl … | bash` stdin is the rest of this script, and a git or
# uv that inherits it swallows every line that has not run yet.
run_step() {
  local label="$1" phase percent got total detail text last_text='' shown=0 frame=0 code=0
  shift
  if [ "$LIVE" -ne 1 ]; then
    info "$label..."
    "$@" </dev/null 2>&1
    return
  fi

  STEP_LOG="$(mktemp)"
  "$@" </dev/null >"$STEP_LOG" 2>&1 &
  STEP_PID=$!
  printf '\033[?25l'
  while kill -0 "$STEP_PID" 2>/dev/null; do
    read -r phase percent got total <<<"$(install_progress <"$STEP_LOG")"
    case "$phase" in
      python) text="Downloading Python" ;;
      packages) text="Downloading Hachi" ;;
      *) text="$label" ;;
    esac
    if [ "$text" != "$last_text" ]; then
      if [ "$last_text" = "Downloading Hachi" ]; then
        draw_progress "$last_text" 100 100 '' "$frame"
        sleep 0.2
      fi
      shown=0
      last_text="$text"
    fi
    # Ease toward the real value, and never run past it or backward.
    if [ "$percent" -gt "$shown" ]; then shown=$((shown + (percent - shown + 2) / 3)); fi
    case "$phase" in
      python) detail="$total MB" ;;
      packages) detail="$got / $total MB" ;;
      *) detail='' ;;
    esac
    draw_progress "$text" "$percent" "$shown" "$detail" "$frame"
    frame=$((frame + 1))
    sleep 0.08
  done
  wait "$STEP_PID" || code=$?
  STEP_PID=""
  printf '\r\033[K\033[?25h'
  INSTALLED_VERSION="$(sed -n 's/^ *[+~] hachi-og==\([^ ]*\).*/\1/p' "$STEP_LOG" | tail -n 1)"
  if [ "$code" -ne 0 ]; then
    tr '\r' '\n' <"$STEP_LOG" | grep -v '^ *$' | tail -n 12 | sed 's/^/    /' >&2 || true
  fi
  rm -f "$STEP_LOG"
  STEP_LOG=""
  return "$code"
}
INSTALLED_VERSION=""

HAS_TTY=0
if [ -t 1 ] && { : </dev/tty; } 2>/dev/null; then
  HAS_TTY=1
fi

printf '\n  %s%shachi%s  %sinstaller%s\n\n' "$C_BOLD" "$C_ACCENT" "$C_RESET" "$C_DIM" "$C_RESET"

# 1. Check preconditions first, so the installer doesn't set up a Python toolchain
#    and only then find git missing (git is required for the source fallback).
OS_NAME="$(uname -s 2>/dev/null || echo unknown)"

if ! command -v git >/dev/null 2>&1; then
  err "git is required but not installed. Install git and re-run."
  exit 1
fi

# 2. Ensure uv (it provisions a suitable Python 3.11+ automatically).
if ! command -v uv >/dev/null 2>&1; then
  info "Getting uv, which manages Python for Hachi..."
  curl -LsSf https://astral.sh/uv/install.sh </dev/null | sh -s -- --quiet
  # The upstream installer writes to ~/.local/bin but does NOT refresh this
  # shell's PATH, so `uv` would be "not found" on every later line.
  export PATH="$HOME/.local/bin:$PATH"
  if ! command -v uv >/dev/null 2>&1; then
    err "uv was installed but is not on PATH. Add \$HOME/.local/bin to PATH and re-run."
    exit 1
  fi
fi

# 3. Install Hachi. Prefer the published PyPI wheel via `uv tool install` unless
#    the user pinned a git ref, custom repo, or HACHI_FROM_SOURCE=1.
#    Automatically fall back to a git source checkout if the PyPI package isn't
#    reachable yet.
INSTALLED_VIA="source"
HACHI_BIN="$BIN_DIR/hachi"

install_from_pypi() {
  local pkg_spec="hachi-og"
  if [ -n "$HACHI_VERSION" ]; then
    pkg_spec="hachi-og==${HACHI_VERSION}"
  fi
  if run_step "Installing Hachi" uv tool install --upgrade --python ">=3.11" "$pkg_spec"; then
    export PATH="$HOME/.local/bin:$PATH"
    if command -v hachi >/dev/null 2>&1; then
      HACHI_BIN="$(command -v hachi)"
      INSTALLED_VIA="pypi"
      return 0
    fi
  fi
  return 1
}

install_from_source() {
  if [ -d "$INSTALL_DIR/.git" ]; then
    if ! run_step "Updating the source" git -C "$INSTALL_DIR" pull --ff-only --progress; then
      err "Could not update $INSTALL_DIR (local changes, detached HEAD, or a rewritten history)."
      err "Remove that directory and re-run, or set HACHI_HOME to a fresh path."
      exit 1
    fi
  else
    clone_args=(--progress --depth 1)
    if [ -n "$HACHI_REF" ]; then
      clone_args+=(--branch "$HACHI_REF")
    fi
    if ! run_step "Getting the source" git clone "${clone_args[@]}" "$REPO_URL" "$INSTALL_DIR"; then
      err "git clone failed. If the repository is private, this installer cannot fetch it."
      exit 1
    fi
  fi

  # Report a failure explicitly rather than letting `set -e` abort with a bare
  # uv error after claiming progress.
  cd "$INSTALL_DIR"
  if ! run_step "Installing Hachi" uv sync; then
    err "Dependency install failed. Run 'uv sync' in $INSTALL_DIR to see the full error."
    exit 1
  fi

  mkdir -p "$BIN_DIR"
  cat >"$BIN_DIR/hachi" <<EOF
#!/usr/bin/env bash
exec uv run --project "$INSTALL_DIR" hachi "\$@"
EOF
  chmod +x "$BIN_DIR/hachi"
  HACHI_BIN="$BIN_DIR/hachi"
  INSTALLED_VIA="source"
}

if [ "$HACHI_FROM_SOURCE" != "1" ] && [ -z "$HACHI_REF" ] && [ -z "${HACHI_REPO:-}" ]; then
  if ! install_from_pypi; then
    warn "Could not install from PyPI. Installing from source instead."
    install_from_source
  fi
else
  install_from_source
fi
if [ "$INSTALLED_VIA" = "source" ]; then
  ok "Installed Hachi from source"
else
  ok "Installed Hachi${INSTALLED_VERSION:+ $INSTALLED_VERSION}"
fi

# 4. Wire PATH so `hachi` works in new shells without manual guesswork.
PATH_UPDATED=0
PROFILE_FILE=""
if [[ ":$PATH_AT_START:" != *":$BIN_DIR:"* ]]; then
  case "$(basename "${SHELL:-}")" in
    zsh)  PROFILE_FILE="$HOME/.zshrc" ;;
    bash)
      if [ -f "$HOME/.bash_profile" ] && [ "$OS_NAME" = "Darwin" ]; then
        PROFILE_FILE="$HOME/.bash_profile"
      else
        PROFILE_FILE="$HOME/.bashrc"
      fi
      ;;
    fish) PROFILE_FILE="$HOME/.config/fish/config.fish" ;;
    *)    PROFILE_FILE="$HOME/.profile" ;;
  esac

  export PATH="$BIN_DIR:$PATH"
  if [ "$HAS_TTY" -eq 1 ] && [ -n "$PROFILE_FILE" ]; then
    printf '  Add hachi to your PATH in %s? [Y/n] ' "$PROFILE_FILE"
    read -r REPLY </dev/tty || REPLY="n"
    if [[ -z "$REPLY" || "$REPLY" =~ ^[Yy]$ ]]; then
      mkdir -p "$(dirname "$PROFILE_FILE")"
      if [ "$(basename "${SHELL:-}")" = "fish" ]; then
        printf '\n# Added by Hachi installer\nfish_add_path %s\n' "$BIN_DIR" >>"$PROFILE_FILE"
      else
        printf '\n# Added by Hachi installer\nexport PATH="%s:$PATH"\n' "$BIN_DIR" >>"$PROFILE_FILE"
      fi
      PATH_UPDATED=1
      ok "Added hachi to your PATH"
    else
      warn "Skipped profile update. Add $BIN_DIR to PATH manually."
    fi
  else
    warn "$BIN_DIR is not on PATH yet. Add 'export PATH=\"\$HOME/.local/bin:\$PATH\"' to your shell profile."
  fi
fi

# 5. Launch the interactive inline guided setup, only when a person is present.
#    Test stdout, not stdin. Under `curl … | bash` (the only advertised
#    invocation) fd0 is the pipe, so `-t 0` is always false. Reattach the real
#    terminal from /dev/tty instead, and skip setup when there is no terminal
#    (CI, Docker, cron) or HACHI_NO_SETUP=1.
#    Setup says how it ended and what to type next, also when the person cancels it
#    (exit code 130), so only a crash needs a message here.
#    From here on, Ctrl+C belongs to setup and to what it starts. The closing lines
#    below must still print after it.
trap - INT TERM
RAN_SETUP=0
if [ "$HACHI_NO_SETUP" = "1" ]; then
  info "Skipping guided setup (HACHI_NO_SETUP=1). Run 'hachi quickstart' when ready."
elif [ "$HAS_TTY" -eq 1 ]; then
  RAN_SETUP=1
  SETUP_CODE=0
  "$HACHI_BIN" quickstart </dev/tty || SETUP_CODE=$?
  if [ "$SETUP_CODE" -ne 0 ] && [ "$SETUP_CODE" -ne 130 ]; then
    info "Setup did not finish. Run 'hachi quickstart' whenever you're ready."
  fi
else
  info "Installed. No terminal found, so guided setup was skipped. Run 'hachi quickstart' later."
fi

printf '\n'
if [ "$PATH_UPDATED" -eq 1 ]; then
  info "Open a new terminal, or run 'source $PROFILE_FILE', before you type hachi."
elif [[ ":$PATH_AT_START:" != *":$BIN_DIR:"* ]]; then
  info "If 'hachi' isn't found, add this to your shell profile:"
  info '  export PATH="$HOME/.local/bin:$PATH"'
elif [ "$RAN_SETUP" -eq 0 ]; then
  info "Type ${C_BOLD}hachi${C_RESET} to start it any time."
fi
