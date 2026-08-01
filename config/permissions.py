"""
config/permissions.py
Windows permission checking and elevation helpers.
"""

import sys
import ctypes
import logging
from typing import Optional

from rich.console import Console

log = logging.getLogger(__name__)
_DEFAULT_CONSOLE = Console()


def is_admin() -> bool:
    """Check if the current process has Windows Administrator rights."""
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception as exc:
        log.debug("IsUserAnAdmin check failed: %s", exc)
        return False


def relaunch_as_admin() -> None:
    """Relaunch the current application with Administrator privileges via UAC prompt."""
    if is_admin():
        return

    log.info("Relaunching process as Administrator via UAC")
    
    # Re-run current script / executable with 'runas' verb
    args = " ".join([f'"{a}"' for a in sys.argv[1:]])
    executable = sys.executable
    
    try:
        ret = ctypes.windll.shell32.ShellExecuteW(
            None,
            "runas",
            executable,
            f'"{sys.argv[0]}" {args}',
            None,
            1,  # SW_SHOWNORMAL
        )
        if ret > 32:  # HINSTANCE > 32 indicates success
            sys.exit(0)
        else:
            log.warning("UAC prompt was declined (ShellExecute return code %d)", ret)
    except Exception as exc:
        log.error("Failed to relaunch as admin: %s", exc)


def check_permissions(request_elevation: bool = False, console: Optional[Console] = None) -> bool:
    """
    Check process permission status and print informative user note.
    If request_elevation is True and not admin, attempts UAC elevation relaunch.
    """
    con = console or _DEFAULT_CONSOLE
    admin = is_admin()

    if admin:
        con.print("  [bold green]● Mode:[/bold green] Administrator (Full system capture)")
        return True

    if request_elevation:
        con.print("  [bold yellow]● Mode:[/bold yellow] Requesting Administrator elevation...")
        relaunch_as_admin()
        # If user denied UAC, execution continues here in standard mode
        con.print("  [bold yellow]● UAC Declined:[/bold yellow] Continuing in Standard User Mode")

    con.print("  [bold cyan]● Mode:[/bold cyan] Standard User")
    con.print("  [dim]  Note: Standard mode captures browsers, PDFs, editors, and standard apps.[/dim]")
    con.print("  [dim]  Run with --admin or as Administrator if capturing elevated admin windows.[/dim]\n")
    return False
