"""Verify that MCP processes share the latest persisted Pararam grant."""

import os
import sqlite3
import stat
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from unittest.mock import DEFAULT, MagicMock, patch
from urllib.parse import parse_qs

import pytest
from pararamio_aio import (
    OAuthSession,
    OAuthTokens,
    PararamioAuthenticationError,
    PararamioRequestError,
    TokenRefreshError,
)

from pararam_nexus_mcp import oauth
from pararam_nexus_mcp.oauth import StoredOAuthSession, load_oauth_tokens, save_oauth_tokens


def test_private_oauth_file_can_be_saved_without_chmod(tmp_path: Path) -> None:
    path = tmp_path / 'oauth.sqlite3'
    path.touch(mode=0o600)
    tokens = OAuthTokens('ut-placeholder', 'refresh-placeholder', 0)

    with patch.object(Path, 'chmod', side_effect=OSError('chmod unsupported')) as chmod:
        save_oauth_tokens(path, tokens)

    assert load_oauth_tokens(path) == tokens
    chmod.assert_not_called()


def test_load_oauth_tokens_secures_existing_database(tmp_path: Path) -> None:
    path = tmp_path / 'oauth.sqlite3'
    tokens = OAuthTokens('ut-placeholder', 'refresh-placeholder', 0)
    save_oauth_tokens(path, tokens)
    if os.name == 'posix':
        path.chmod(0o644)

    assert load_oauth_tokens(path) == tokens
    if os.name == 'posix':
        assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_load_oauth_tokens_reports_unwritable_database(tmp_path: Path) -> None:
    path = tmp_path / 'oauth.sqlite3'
    tokens = OAuthTokens('ut-placeholder', 'refresh-placeholder', 0)
    save_oauth_tokens(path, tokens)
    with (
        patch.object(oauth.os, 'access', return_value=False),
        pytest.raises(PararamioRequestError, match='OAuth storage must be writable'),
    ):
        load_oauth_tokens(path)
    assert load_oauth_tokens(path) == tokens


@pytest.fixture
def token_endpoint(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    """Provide one successful rotating token response."""
    connection = MagicMock()
    response = connection.getresponse.return_value.__enter__.return_value
    response.status = 200
    response.read.return_value = b'{"access_token":"ut-new","refresh_token":"next","expires_in":3600}'
    monkeypatch.setattr(sys.modules[OAuthSession.__module__], 'HTTPSConnection', MagicMock(return_value=connection))
    return connection


def test_oauth_refresh_rotates_the_shared_grant(tmp_path: Path, token_endpoint: MagicMock) -> None:
    """A second open MCP session reads the new token and skips another refresh."""
    path = tmp_path / 'oauth.sqlite3'
    save_oauth_tokens(path, OAuthTokens('ut-old', 'old', 0))
    first = StoredOAuthSession(path)
    second = StoredOAuthSession(path)

    url = 'https://api.pararam.io/user/me'
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = pool.map(lambda session: session.authorization_header(url), (first, second))
        assert list(results) == ['Bearer ut-new', 'Bearer ut-new']

    tokens = StoredOAuthSession(path).tokens
    assert (tokens.access_token, tokens.refresh_token) == ('ut-new', 'next')
    token_endpoint.request.assert_called_once()
    method, route, body, _ = token_endpoint.request.call_args.args
    assert (method, route) == ('POST', '/auth/oauth2/token')
    assert parse_qs(body) == {'grant_type': ['refresh_token'], 'refresh_token': ['old']}


def test_oauth_session_preserves_sdk_refresh_cooldown(tmp_path: Path, token_endpoint: MagicMock) -> None:
    path = tmp_path / 'oauth.sqlite3'
    save_oauth_tokens(path, OAuthTokens('ut-old', 'old', 0))
    session = StoredOAuthSession(path)
    response = token_endpoint.getresponse.return_value.__enter__.return_value
    response.status = 429
    response.getheader.return_value = '60'

    for _ in range(2):
        with pytest.raises(PararamioAuthenticationError, match='HTTP 429') as exc:
            session.authorization_header('https://api.pararam.io/user/me')
        assert exc.value.retry_after is not None

    token_endpoint.request.assert_called_once()


@pytest.mark.skipif(os.name != 'posix', reason='Requires POSIX file permissions')
def test_running_oauth_session_checks_database_permissions(tmp_path: Path, token_endpoint: MagicMock) -> None:
    path = tmp_path / 'oauth.sqlite3'
    save_oauth_tokens(path, OAuthTokens('ut-placeholder', 'refresh-placeholder', 0))
    session = StoredOAuthSession(path)
    path.chmod(0o644)

    with pytest.raises(PararamioRequestError, match='owner-only access'):
        session.authorization_header('https://api.pararam.io/user/me')

    token_endpoint.request.assert_not_called()


def test_oauth_rejected_refresh_preserves_status_and_explains_login(tmp_path: Path, token_endpoint: MagicMock) -> None:
    path = tmp_path / 'oauth.sqlite3'
    save_oauth_tokens(path, OAuthTokens('ut-placeholder', 'refresh-placeholder', 0))
    session = StoredOAuthSession(path)
    response = token_endpoint.getresponse.return_value.__enter__.return_value
    response.status = 400

    with pytest.raises(TokenRefreshError, match=r'HTTP 400.*pararam-nexus-mcp login') as exc:
        session.authorization_header('https://api.pararam.io/user/me')

    assert exc.value.cookies_valid is None


def test_oauth_session_reports_database_contention(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / 'oauth.sqlite3'
    save_oauth_tokens(path, OAuthTokens('ut-placeholder', 'refresh-placeholder', 0))
    session = StoredOAuthSession(path)

    def connect_without_wait(database: Path) -> sqlite3.Connection:
        return sqlite3.connect(database, timeout=0)

    monkeypatch.setattr(oauth, '_connect', connect_without_wait)
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.execute('BEGIN IMMEDIATE')
        with pytest.raises(PararamioRequestError, match=r'session is busy\. Retry shortly'):
            session.authorization_header('https://api.pararam.io/user/me')


def test_oauth_session_retries_saving_the_rotated_grant(tmp_path: Path, token_endpoint: MagicMock) -> None:
    path = tmp_path / 'oauth.sqlite3'
    save_oauth_tokens(path, OAuthTokens('ut-old', 'old', 0))
    session = StoredOAuthSession(path)
    peer = StoredOAuthSession(path)
    url = 'https://api.pararam.io/user/me'

    with patch.object(oauth, '_write_tokens', wraps=oauth._write_tokens) as write_tokens:
        write_tokens.side_effect = [sqlite3.OperationalError('storage unavailable'), DEFAULT]
        with pytest.raises(PararamioAuthenticationError, match='pararam-nexus-mcp login'):
            session.authorization_header(url)
        assert session.authorization_header(url) == 'Bearer ut-new'

    assert peer.authorization_header(url) == 'Bearer ut-new'
    assert load_oauth_tokens(path).refresh_token == 'next'
    token_endpoint.request.assert_called_once()
