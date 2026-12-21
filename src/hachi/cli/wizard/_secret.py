"""A prompt for a secret that shows a dot for each character it receives."""

from __future__ import annotations

import sys

from rich.console import Console
from rich.text import Text

from hachi.cli.wizard import _menu

_MAX_DOTS = 32
_BACKSPACE = ("\x08", "\x7f")
_CLEAR = "\x15"


def read_secret(console: Console, label: str) -> str:
    """Read a secret from an interactive terminal, and return it without outer spaces.

    A paste shows up as dots and a character count, so the user can tell that it
    arrived, and how much of it. The secret itself is never written.

    Args:
        console: Where to print the label.
        label: What to ask for, in Rich markup.

    Returns:
        What the user entered, or "" when they pressed Enter alone.

    Raises:
        KeyboardInterrupt: If the user pressed Ctrl+C.
    """
    entered = ""
    fd = _menu._stdin_fd()
    # The line is redrawn in place, so it must never wrap.
    room = console.width - Text.from_markup(label).cell_len - len("      1000 characters")
    with _menu._menu_mode(fd) as echo_is_off:
        if sys.platform != "win32" and not echo_is_off:
            return console.input(f"  {label}  ", password=True).strip()
        while True:
            dots = "•" * min(len(entered), _MAX_DOTS, max(room, 0))
            unit = "character" if len(entered) == 1 else "characters"
            count = f"  [dim]{len(entered)} {unit}[/dim]" if entered else ""
            sys.stdout.write("\r\033[K")
            sys.stdout.flush()
            console.print(f"  {label}  {dots}{count}", end="", highlight=False)
            key = _menu._read_key(fd)
            if key == "enter":
                console.print()
                return entered.strip()
            if key == "ctrl_c":
                console.print()
                raise KeyboardInterrupt
            if key in _BACKSPACE:
                entered = entered[:-1]
            elif key == _CLEAR:
                entered = ""
            elif len(key) == 1 and key.isprintable():
                entered += key
