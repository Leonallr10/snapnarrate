"""
config/auth.py
Secure credential management for SnapNarrate using Windows Credential Manager (keyring)
and rich interactive prompts.
"""

import os
import logging
from typing import Optional

import keyring
from rich.console import Console
from rich.prompt import Prompt

log = logging.getLogger(__name__)

_SERVICE_NAME = "SnapNarrate"
_KEY_NAME = "GEMINI_API_KEY"
_DEFAULT_CONSOLE = Console()


def get_stored_api_key() -> Optional[str]:
    """Retrieve API key from Windows Credential Manager without prompting."""
    try:
        key = keyring.get_password(_SERVICE_NAME, _KEY_NAME)
        if key and key.strip():
            return key.strip()
    except Exception as exc:
        log.warning("Could not read key from keyring: %s", exc)
    return None


def save_api_key(api_key: str) -> bool:
    """Save API key to Windows Credential Manager."""
    try:
        keyring.set_password(_SERVICE_NAME, _KEY_NAME, api_key.strip())
        log.info("API key saved securely to Credential Manager")
        return True
    except Exception as exc:
        log.error("Failed to save key to keyring: %s", exc)
        return False


def reset_api_key(console: Optional[Console] = None) -> None:
    """Delete stored API key from Windows Credential Manager."""
    con = console or _DEFAULT_CONSOLE
    try:
        keyring.delete_password(_SERVICE_NAME, _KEY_NAME)
        con.print("[yellow]Stored API key removed from Windows Credential Manager.[/yellow]")
        log.info("API key deleted from keyring")
    except Exception as exc:
        con.print(f"[dim]No saved API key was found in Credential Manager ({exc}).[/dim]")


def get_or_prompt_api_key(reset: bool = False, console: Optional[Console] = None) -> str:
    """
    Get the Gemini API key.
    
    Order of precedence:
      1. If reset=True, delete existing keyring entry and prompt.
      2. Environment variable GEMINI_API_KEY (if valid & not placeholder).
      3. Windows Credential Manager (keyring).
      4. Interactive prompt via rich.prompt.Prompt.ask().
    """
    con = console or _DEFAULT_CONSOLE

    if reset:
        reset_api_key(con)

    # 1. Check environment variable first
    env_key = os.getenv(_KEY_NAME, "").strip()
    if env_key and env_key != "your_gemini_api_key_here":
        log.info("Using API key from environment variable")
        return env_key

    # 2. Check Credential Manager (if not resetting)
    if not reset:
        stored_key = get_stored_api_key()
        if stored_key:
            log.info("Using API key from Windows Credential Manager")
            # Set into os.environ so all pipeline components see it automatically
            os.environ[_KEY_NAME] = stored_key
            return stored_key

    # 3. Interactive prompt required
    con.print()
    con.print("[bold yellow]🔑 Gemini API Key Setup[/bold yellow]")
    con.print(
        "[dim]Get a free API key at [link=https://aistudio.google.com/]https://aistudio.google.com/[/link][/dim]"
    )
    
    while True:
        key_input = Prompt.ask("[bold cyan]Enter your Gemini API Key[/bold cyan]", password=True)
        key_input = key_input.strip()
        
        if not key_input:
            con.print("[red]API Key cannot be empty. Please try again.[/red]")
            continue
            
        if len(key_input) < 10:
            con.print("[red]Invalid API Key length. Please enter a valid Gemini key.[/red]")
            continue
            
        break

    save_api_key(key_input)
    os.environ[_KEY_NAME] = key_input
    con.print("[green]✔ API key saved securely to Windows Credential Manager.[/green]\n")
    return key_input
