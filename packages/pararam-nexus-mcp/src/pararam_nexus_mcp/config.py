"""Configuration management for Pararam Nexus MCP."""

import contextlib
from pathlib import Path
from typing import Literal

import platformdirs
from pararamio_aio import PararamioAuthenticationError
from pydantic import Field, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

from pararam_nexus_mcp.oauth import load_oauth_tokens

Mode = Literal['full', 'limited', 'oauth']

_APP_NAME = 'pararam-nexus-mcp'


def _default_cookie_file() -> Path:
    """Return the OS-appropriate per-user path for the session cookie file.

    Uses the platform user-data directory (``~/.local/share`` on Linux,
    ``~/Library/Application Support`` on macOS, ``%LOCALAPPDATA%`` on Windows)
    so cookies never land in the current working directory.
    """
    return Path(platformdirs.user_data_dir(_APP_NAME, appauthor=False)) / 'cookies.json'


class Config(BaseSettings):
    """Configuration for Pararam Nexus MCP server.

    Authentication modes are selected at startup:

    - **oauth** (default) — browser sign-in with a saved grant. All tools
      are registered.
    - **full** — set ``PARARAM_AUTH_MODE=full`` for login, password, and
      optional 2FA. All tools are registered.
    - **limited** — set ``PARARAM_AUTH_MODE=limited`` and an X-UserToken
      service token. Only the chat/message/post tools listed in the README
      are registered.
    """

    model_config = SettingsConfigDict(
        env_file='.env',
        env_file_encoding='utf-8',
        case_sensitive=False,
        extra='ignore',
    )

    # Pararam.io credentials — required in full mode, must be empty in limited mode.
    pararam_login: str | None = Field(None, description='Pararam.io login (full mode)')
    pararam_password: str | None = Field(None, description='Pararam.io password (full mode)')
    pararam_2fa_key: str | None = Field(None, description='Pararam.io 2FA key (full mode, optional)')

    pararam_auth_mode: str | None = Field(None, description='Authentication mode: oauth (default), full, or limited')
    pararam_oauth_file: Path = Field(
        default_factory=lambda: _default_cookie_file().with_name('oauth.sqlite3'),
        description='Per-user Pararam OAuth token database',
    )

    pararam_user_token: str | None = Field(
        None,
        description='Pararam.io X-UserToken service token (limited mode)',
    )

    # Cookie storage (full mode only). Defaults to the per-user data directory; override with PARARAM_COOKIE_FILE.
    pararam_cookie_file: Path = Field(
        default_factory=_default_cookie_file,
        description='Path to store authentication cookies (full mode only). Defaults to the per-user data directory.',
    )

    # MCP server settings
    pararam_enabled_tools: str | None = Field(None, description='Comma-separated names of enabled MCP tools')
    pararam_max_attachment_size_mb: int = Field(default=1, ge=1, description='Attachment download limit in MiB')
    mcp_server_name: str = Field(default='pararam-nexus-mcp', description='MCP server name')
    mcp_server_instructions: str = Field(
        default=(
            'Pararam Nexus MCP Server - Provides access to pararam.io messaging platform. '
            'You can search messages, get chat history, send messages with replies and quotes, '
            'manage chats, upload and download files, and search users.'
        ),
        description='MCP server instructions',
    )

    @property
    def mode(self) -> Mode:
        """Use OAuth by default and validate any explicit mode."""
        match self.pararam_auth_mode:
            case None | '' | 'oauth':
                return 'oauth'
            case 'full' | 'limited' as mode:
                return mode
            case _:
                raise ValueError('PARARAM_AUTH_MODE must be oauth, full, or limited')

    @property
    def enabled_tools(self) -> frozenset[str] | None:
        """Return the configured tool allow-list when present."""
        if self.pararam_enabled_tools is None:
            return None
        return frozenset(name for name in map(str.strip, self.pararam_enabled_tools.split(',')) if name)

    def prepare_cookie_storage(self) -> Path:
        """Ensure the cookie directory exists with private permissions.

        Creates the parent directory (mode 0700) and tightens an existing cookie file to
        mode 0600. Returns the resolved cookie file path. If no cookie file is present the
        client simply re-authenticates and writes a fresh one here.
        """
        target = self.pararam_cookie_file
        target.parent.mkdir(parents=True, exist_ok=True)
        # chmod is a no-op on Windows; ignore platforms that reject POSIX modes.
        with contextlib.suppress(OSError):
            target.parent.chmod(0o700)
        if target.is_file():
            with contextlib.suppress(OSError):
                target.chmod(0o600)
        return target

    def validate_credentials(self) -> None:
        """Validate the configuration for the selected authentication mode.

        Raises:
            ValueError: If the selected mode is missing credentials or the
                legacy credentials conflict.
            PararamioRequestError: If OAuth storage cannot be read or written.
        """
        mode = self.mode
        if mode == 'oauth':
            try:
                load_oauth_tokens(self.pararam_oauth_file)
            except PararamioAuthenticationError as exc:
                raise ValueError('Run pararam-nexus-mcp login to sign in to Pararam') from exc
            return

        if self.pararam_user_token and (self.pararam_login or self.pararam_password):
            raise ValueError(
                'PARARAM_USER_TOKEN is mutually exclusive with PARARAM_LOGIN/PARARAM_PASSWORD. Unset one or the other.'
            )

        if mode == 'limited':
            if not self.pararam_user_token:
                raise ValueError('PARARAM_USER_TOKEN is required in limited mode')
            return

        if not self.pararam_login:
            raise ValueError('PARARAM_LOGIN is required in full mode')
        if not self.pararam_password:
            raise ValueError('PARARAM_PASSWORD is required in full mode')


# Global config instance
try:
    config = Config()
except ValidationError:
    # Config will fail if .env is missing or fields are invalid, which is expected during development
    # Will be validated at runtime in server.py
    config = Config(
        pararam_login=None,
        pararam_password=None,
        pararam_2fa_key=None,
        pararam_user_token=None,
    )
