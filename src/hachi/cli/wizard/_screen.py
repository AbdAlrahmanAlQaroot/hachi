"""The setup's screen: one step at a time, and a summary of the answers."""

from __future__ import annotations

from types import TracebackType

from rich import box
from rich.console import Console
from rich.padding import Padding
from rich.panel import Panel
from rich.table import Table

ACCENT = "#e0614a"
"""Hachi's red from the logo, lightened to stay readable on a dark terminal."""

_MAX_WIDTH = 76


class _SetupScreen:
    """Draws the setup's steps, and gives the terminal back as it was.

    In full screen, each step replaces the one before it on the terminal's
    alternate screen, so nothing piles up and leaving restores the scrollback.
    Otherwise, such as in a pipe, each step prints below the last one.
    """

    def __init__(self, console: Console, *, full_screen: bool) -> None:
        self._console = console
        self._wants_full_screen = full_screen
        self._active = False
        self._answers: dict[str, tuple[str, str]] = {}

    def __enter__(self) -> _SetupScreen:
        if self._wants_full_screen:
            self._active = self._console.set_alt_screen(True)
        if not self._active:
            self._print_wordmark()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        if self._active:
            self._console.set_alt_screen(False)
            self._active = False

    def answer(self, label: str, value: str, detail: str = "") -> None:
        """Keep a settled answer for the summary, with a quieter detail beside it."""
        self._answers[label] = (value, detail)

    def step(self, title: str, hint: str = "") -> None:
        """Start a step: a clear screen in full screen, or a new section below."""
        self._open()
        self._console.print(f"\n  [bold]{title}[/bold]")
        if hint:
            self._console.print(Padding(f"[dim]{hint}[/dim]", (0, 2)))
        self._console.print()

    def review(self) -> None:
        """Start the last step, which shows the summary."""
        self._open()
        self.print_summary("Your setup")

    def print_summary(self, title: str) -> None:
        """Show the settled answers in a titled box."""
        rows = Table.grid(padding=(0, 3))
        rows.add_column(style="dim", no_wrap=True)
        rows.add_column()
        rows.add_column(style="dim")
        for label, (value, detail) in self._answers.items():
            rows.add_row(label, value, detail)
        panel = Panel(
            rows,
            title=f"[bold]{title}[/bold]",
            title_align="left",
            box=box.ROUNDED,
            border_style="dim",
            padding=(1, 2),
            width=min(self._console.width - 4, _MAX_WIDTH),
        )
        self._console.print()
        self._console.print(Padding(panel, (0, 2)), highlight=False)

    def _open(self) -> None:
        if not self._active:
            return
        self._console.clear()
        self._print_wordmark()

    def _print_wordmark(self) -> None:
        self._console.print(f"\n  [bold {ACCENT}]hachi[/bold {ACCENT}]  [dim]setup[/dim]")
