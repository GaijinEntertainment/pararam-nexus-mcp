"""Tests for application configuration."""

import os
from pathlib import Path

import platformdirs
import pytest
from pararamio_aio import OAuthTokens, PararamioRequestError
from pydantic import ValidationError

from pararam_nexus_mcp.config import Config, _default_cookie_file
from pararam_nexus_mcp.oauth import save_oauth_tokens


@pytest.mark.parametrize(('value', 'expected'), [(None, 1), ('50', 50)])
def test_attachment_download_limit(monkeypatch: pytest.MonkeyPatch, value: str | None, expected: int) -> None:
    """Keep the original default and accept an explicit override."""
    if value is None:
        monkeypatch.delenv('PARARAM_MAX_ATTACHMENT_SIZE_MB', raising=False)
    else:
        monkeypatch.setenv('PARARAM_MAX_ATTACHMENT_SIZE_MB', value)

    assert Config(_env_file=None).pararam_max_attachment_size_mb == expected


def test_attachment_download_limit_must_be_positive(monkeypatch: pytest.MonkeyPatch) -> None:
    """Reject a limit that would disable all non-empty downloads."""
    monkeypatch.setenv('PARARAM_MAX_ATTACHMENT_SIZE_MB', '0')

    with pytest.raises(ValidationError, match='pararam_max_attachment_size_mb'):
        Config(_env_file=None)


@pytest.mark.parametrize('auth_mode', [None, '', 'oauth'])
def test_oauth_uses_saved_grant_even_with_legacy_credentials(tmp_path: Path, auth_mode: str | None) -> None:
    path = tmp_path / 'oauth.sqlite3'
    config = Config(
        _env_file=None,
        pararam_auth_mode=auth_mode,
        pararam_login='user',
        pararam_user_token='placeholder',
        pararam_oauth_file=path,
    )

    assert config.mode == 'oauth'
    with pytest.raises(ValueError, match='pararam-nexus-mcp login'):
        config.validate_credentials()

    path.touch()
    with pytest.raises(ValueError, match='pararam-nexus-mcp login'):
        config.validate_credentials()

    save_oauth_tokens(path, OAuthTokens('ut-placeholder', 'refresh-placeholder', 0))
    config.validate_credentials()


@pytest.mark.parametrize(
    ('auth_mode', 'login', 'password', 'token'),
    [('full', 'user', 'placeholder', None), ('limited', None, None, 'placeholder')],
)
def test_explicit_legacy_auth_modes(
    monkeypatch: pytest.MonkeyPatch,
    auth_mode: str,
    login: str | None,
    password: str | None,
    token: str | None,
) -> None:
    monkeypatch.setenv('PARARAM_AUTH_MODE', auth_mode)
    config = Config(_env_file=None, pararam_login=login, pararam_password=password, pararam_user_token=token)

    assert config.mode == auth_mode
    config.validate_credentials()


def test_limited_mode_requires_service_token() -> None:
    config = Config(_env_file=None, pararam_auth_mode='limited', pararam_user_token=None)

    with pytest.raises(ValueError, match='PARARAM_USER_TOKEN is required in limited mode'):
        config.validate_credentials()


def test_corrupt_oauth_database_reports_storage_error(tmp_path: Path) -> None:
    path = tmp_path / 'oauth.sqlite3'
    path.write_bytes(b'Not a SQLite database')
    config = Config(_env_file=None, pararam_auth_mode='oauth', pararam_oauth_file=path)

    with pytest.raises(PararamioRequestError, match='Could not read OAuth storage'):
        config.validate_credentials()


@pytest.mark.parametrize('auth_mode', ['password', 'token'])
def test_unsupported_auth_mode_reports_configuration_error(monkeypatch: pytest.MonkeyPatch, auth_mode: str) -> None:
    monkeypatch.setenv('PARARAM_AUTH_MODE', auth_mode)
    config = Config(_env_file=None)

    with pytest.raises(ValueError, match='PARARAM_AUTH_MODE must be oauth, full, or limited'):
        config.validate_credentials()


def test_default_cookie_file_is_in_user_data_dir() -> None:
    """The default cookie path lives under the per-user data directory, not the CWD."""
    default = _default_cookie_file()
    expected_dir = Path(platformdirs.user_data_dir('pararam-nexus-mcp', appauthor=False))
    assert default == expected_dir / 'cookies.json'
    assert default.is_absolute()


def test_prepare_cookie_storage_creates_private_directory(tmp_path: Path) -> None:
    """prepare_cookie_storage creates the parent directory and returns the resolved path."""
    target = tmp_path / 'nested' / 'cookies.json'
    config = Config(pararam_login='user', pararam_password='secret', pararam_cookie_file=target)

    resolved = config.prepare_cookie_storage()

    assert resolved == target
    assert target.parent.is_dir()
    if os.name == 'posix':
        assert (target.parent.stat().st_mode & 0o777) == 0o700


def test_prepare_cookie_storage_tightens_existing_file_permissions(tmp_path: Path) -> None:
    """An existing cookie file is tightened to owner-only read/write."""
    target = tmp_path / 'cookies.json'
    target.write_text('{"cookies": []}', encoding='utf-8')
    target.chmod(0o644)
    config = Config(pararam_login='user', pararam_password='secret', pararam_cookie_file=target)

    config.prepare_cookie_storage()

    if os.name == 'posix':
        assert (target.stat().st_mode & 0o777) == 0o600
