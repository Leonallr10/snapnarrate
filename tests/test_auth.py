"""
tests/test_auth.py
Unit tests for secure credential management (keyring & auth helper).
"""

from unittest.mock import patch, MagicMock
import os
import pytest

from config.auth import get_or_prompt_api_key, get_stored_api_key, save_api_key, reset_api_key


def test_env_var_takes_precedence():
    """Environment variable GEMINI_API_KEY should be returned if set and valid."""
    with patch.dict(os.environ, {"GEMINI_API_KEY": "AIzaSyTestEnvKey123456"}):
        key = get_or_prompt_api_key(reset=False)
        assert key == "AIzaSyTestEnvKey123456"


def test_keyring_retrieval_when_env_unset():
    """When env var is empty, key should be retrieved from keyring."""
    with patch.dict(os.environ, {"GEMINI_API_KEY": ""}):
        with patch("config.auth.get_stored_api_key", return_value="AIzaSyKeyringKey789"):
            key = get_or_prompt_api_key(reset=False)
            assert key == "AIzaSyKeyringKey789"


def test_reset_key_deletes_keyring_entry():
    """Passing reset=True should delete stored password in keyring."""
    mock_delete = MagicMock()
    with patch("keyring.delete_password", mock_delete):
        with patch.dict(os.environ, {"GEMINI_API_KEY": ""}):
            with patch("rich.prompt.Prompt.ask", return_value="AIzaSyNewPromptedKey123"):
                key = get_or_prompt_api_key(reset=True)
                mock_delete.assert_called_once_with("SnapNarrate", "GEMINI_API_KEY")
                assert key == "AIzaSyNewPromptedKey123"
