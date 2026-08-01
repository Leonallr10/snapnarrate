"""
SnapNarrate — Main Entry Point
CLI tool and screen-reading narration assistant.
"""

import sys
import signal
import logging
from typing import Optional

import click
from dotenv import load_dotenv
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QTimer
from rich.console import Console
from rich.panel import Panel
from rich.text import Text

from config.auth import get_or_prompt_api_key
from config.permissions import check_permissions
from core.orchestrator import Orchestrator

load_dotenv()
console = Console()


def _print_banner() -> None:
    banner_text = Text()
    banner_text.append("SnapNarrate ", style="bold cyan")
    banner_text.append("v0.1.0\n", style="bold white")
    banner_text.append("Screen-Reading Accessibility Narrator & Visual Overlay", style="dim")

    panel = Panel(
        banner_text,
        title="[bold blue]Accessibility Tool[/bold blue]",
        border_style="blue",
        expand=False,
    )
    console.print(panel)
    console.print()


@click.command(help="SnapNarrate: Screen reader narration tool with real-time text highlight.")
@click.option(
    "--reset-key",
    is_flag=True,
    help="Reset stored Gemini API key and prompt for a new key.",
)
@click.option(
    "--mode",
    type=click.Choice(["Auto", "Text", "Image"], case_sensitive=False),
    default="Auto",
    help="Default narration mode (Auto, Text, or Image).",
)
@click.option(
    "--voice",
    type=str,
    default=None,
    help="edge-tts voice (e.g. en-US-AriaNeural).",
)
@click.option(
    "--admin",
    is_flag=True,
    help="Request Administrator privileges for elevated windows.",
)
@click.option(
    "--debug",
    is_flag=True,
    help="Enable verbose debug logging.",
)
def cli(
    reset_key: bool,
    mode: str,
    voice: Optional[str],
    admin: bool,
    debug: bool,
) -> None:
    """SnapNarrate CLI Entrypoint."""

    log_level = logging.DEBUG if debug else logging.INFO
    logging.basicConfig(
        level=log_level,
        format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
        datefmt="%H:%M:%S",
    )

    _print_banner()

    # 1. Credential Setup (keyring / env / prompt)
    api_key = get_or_prompt_api_key(reset=reset_key, console=console)

    # 2. Permission check
    check_permissions(request_elevation=admin, console=console)

    # 3. Initialize Qt Application
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    # 4. Initialize Orchestrator
    orchestrator = Orchestrator(mode=mode, voice=voice)
    orchestrator.start()

    # Handle Ctrl+C (SIGINT) cleanly
    def _sigint_handler(*_):
        console.print("\n[bold yellow]Shutting down SnapNarrate...[/bold yellow]")
        app.quit()

    signal.signal(signal.SIGINT, _sigint_handler)

    # Pulse timer so Python interpreter catches SIGINT on Windows
    pulse = QTimer()
    pulse.start(200)
    pulse.timeout.connect(lambda: None)

    # Console status notification
    console.print("[bold green]✔ SnapNarrate is active and listening.[/bold green]")
    console.print(
        "  [bold white]Hotkey:[/bold white] Press [bold yellow]Ctrl+Shift+Q[/bold yellow] anywhere to read active window."
    )
    console.print(
        "  [bold white]Stop:[/bold white]   Press [bold yellow]Ctrl+Shift+Q[/bold yellow] while reading to stop speech."
    )
    console.print(
        "  [dim]Tray icon available in taskbar notifications area. Press Ctrl+C to exit.[/dim]\n"
    )

    try:
        sys.exit(app.exec())
    except KeyboardInterrupt:
        console.print("\n[bold yellow]SnapNarrate shut down cleanly.[/bold yellow]")
    finally:
        orchestrator.stop()


if __name__ == "__main__":
    cli()
