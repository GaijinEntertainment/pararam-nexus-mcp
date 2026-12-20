"""Store the Pararam OAuth grant and coordinate refresh across MCP processes."""

import os
import sqlite3
import stat
from contextlib import closing
from pathlib import Path
from threading import Lock

from pararamio_aio import (
    OAuthSession,
    OAuthTokens,
    PararamioAuthenticationError,
    PararamioRequestError,
    TokenRefreshError,
)

_STORAGE_BUSY = 'The Pararam OAuth session is busy. Retry shortly.'
_MISSING_GRANT = 'Call oauth_login or run pararam-nexus-mcp login to sign in to Pararam'


def _connect(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(f'{path.resolve().as_uri()}?mode=rw', uri=True, timeout=30)


def _token_file_mode(path: Path) -> int:
    info = path.stat(follow_symlinks=False)
    if not stat.S_ISREG(info.st_mode):
        raise PararamioRequestError('PARARAM_OAUTH_FILE must be a regular file')
    if os.name == 'posix' and info.st_uid != os.geteuid():
        raise PararamioRequestError('PARARAM_OAUTH_FILE must be owned by the current user')
    return stat.S_IMODE(info.st_mode)


def _secure_token_file(path: Path, *, writable: bool = False) -> None:
    mode = _token_file_mode(path)
    if os.name == 'posix' and (mode & 0o077 or (writable and not mode & stat.S_IWUSR)):
        path.chmod(0o600)


def _is_storage_busy(exc: Exception) -> bool:
    code = getattr(exc, 'sqlite_errorcode', 0)
    return (code & 0xFF) in {sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED}


def _read_tokens(connection: sqlite3.Connection) -> OAuthTokens:
    schema = connection.execute("SELECT 1 FROM sqlite_schema WHERE type = 'table' AND name = 'oauth_tokens'")
    if schema.fetchone() is None:
        raise PararamioAuthenticationError(_MISSING_GRANT)
    row = connection.execute('SELECT access_token, refresh_token, expires_at FROM oauth_tokens WHERE id = 1').fetchone()
    if row is not None:
        access_token, refresh_token, expires_at = row
        if (
            isinstance(access_token, str)
            and access_token
            and isinstance(refresh_token, str)
            and refresh_token
            and isinstance(expires_at, (int, float))
        ):
            return OAuthTokens(access_token, refresh_token, expires_at)
    raise PararamioAuthenticationError(_MISSING_GRANT)


def load_oauth_tokens(path: Path) -> OAuthTokens:
    """Load an OAuth grant from storage that can persist refreshes."""
    path = path.resolve()
    try:
        _token_file_mode(path)
        if not os.access(path, os.W_OK) or not os.access(path.parent, os.W_OK):
            raise PararamioRequestError('OAuth storage must be writable. Check PARARAM_OAUTH_FILE and its permissions.')
        with closing(_connect(path)) as connection:
            tokens = _read_tokens(connection)
        _secure_token_file(path)
    except FileNotFoundError as exc:
        raise PararamioAuthenticationError(_MISSING_GRANT) from exc
    except (OSError, sqlite3.Error) as exc:
        if _is_storage_busy(exc):
            raise PararamioRequestError(_STORAGE_BUSY) from exc
        raise PararamioRequestError(
            'Could not read OAuth storage. Check PARARAM_OAUTH_FILE and its permissions.'
        ) from exc
    return tokens


def _write_tokens(connection: sqlite3.Connection, tokens: OAuthTokens) -> None:
    connection.execute(
        'INSERT OR REPLACE INTO oauth_tokens VALUES (1, ?, ?, ?)',
        (tokens.access_token, tokens.refresh_token, tokens.expires_at),
    )


def save_oauth_tokens(path: Path, tokens: OAuthTokens) -> None:
    """Save a newly authorized grant in the user's private data directory."""
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    path.touch(mode=0o600)
    _secure_token_file(path, writable=True)
    with closing(sqlite3.connect(path, timeout=30)) as connection, connection:
        connection.execute(
            'CREATE TABLE IF NOT EXISTS oauth_tokens ('
            'id INTEGER PRIMARY KEY CHECK (id = 1), '
            'access_token TEXT NOT NULL, refresh_token TEXT NOT NULL, expires_at REAL NOT NULL)'
        )
        _write_tokens(connection, tokens)


class StoredOAuthSession(OAuthSession):
    """Read the latest grant and serialize refresh with a SQLite transaction."""

    def __init__(self, path: Path) -> None:
        self._path = path.resolve()
        tokens = load_oauth_tokens(self._path)
        super().__init__(tokens)
        self._stored_tokens = tokens
        # Protect the cached SDK session until the SQLite commit has completed.
        self._storage_lock = Lock()

    def authorization_header(self, url: str) -> str | None:
        """Build a Bearer header while coordinating any token rotation."""
        with self._storage_lock:
            saving_tokens = False
            try:
                mode = _token_file_mode(self._path)
                if os.name == 'posix' and mode & 0o077:
                    raise PararamioRequestError('Restrict PARARAM_OAUTH_FILE to owner-only access before retrying')
                with closing(_connect(self._path)) as connection, connection:
                    # The refresh token is single-use, so lock from read through persistence.
                    connection.execute('BEGIN IMMEDIATE')
                    stored = _read_tokens(connection)
                    if stored != self._stored_tokens:
                        super().__init__(stored)
                        self._stored_tokens = stored

                    header = super().authorization_header(url)
                    current = self.tokens
                    saving_tokens = current != stored
                    if saving_tokens:
                        _write_tokens(connection, current)
                self._stored_tokens = current
            except TokenRefreshError as exc:
                raise TokenRefreshError(
                    f'{exc!s} Call oauth_login or run pararam-nexus-mcp login again.', cookies_valid=exc.cookies_valid
                ) from exc
            except (OSError, sqlite3.Error) as exc:
                if _is_storage_busy(exc):
                    raise PararamioRequestError(_STORAGE_BUSY) from exc
                if saving_tokens:
                    raise PararamioAuthenticationError(
                        'Could not save refreshed OAuth tokens. Fix storage and retry, '
                        'or run pararam-nexus-mcp login again.'
                    ) from exc
                raise PararamioRequestError(
                    'Could not access OAuth storage. Check PARARAM_OAUTH_FILE and its permissions.'
                ) from exc
        return header
