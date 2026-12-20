"""Tests for server module."""

import asyncio
import sys
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from fastmcp import Client, FastMCP
from pararamio_aio import OAuthSession, OAuthTokens, PararamioAuthenticationError

from pararam_nexus_mcp import __version__, server
from pararam_nexus_mcp.config import Config
from pararam_nexus_mcp.formatting import PARARAM_FORMATTING_GUIDE, PARARAM_FORMATTING_REFERENCE
from pararam_nexus_mcp.oauth import load_oauth_tokens, save_oauth_tokens


def test_version() -> None:
    """Test that version is set."""
    assert isinstance(__version__, str)
    assert len(__version__) > 0


def test_login_reports_its_own_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    def reject_sign_in() -> None:
        raise PararamioAuthenticationError('Pararam sign-in was declined')

    monkeypatch.setattr(sys, 'argv', ['pararam-nexus-mcp', 'login'])
    monkeypatch.setattr(server.OAuthSession, 'login', reject_sign_in)

    with pytest.raises(SystemExit, match='Pararam OAuth sign-in failed: Pararam sign-in was declined'):
        server.main()


async def test_oauth_login_saves_the_grant_and_rejects_a_concurrent_login(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    oauth_file = tmp_path / 'oauth.sqlite3'
    monkeypatch.setattr(server.config, 'pararam_oauth_file', oauth_file)
    started = asyncio.Event()
    consent = asyncio.Event()
    tokens = OAuthTokens('ut-placeholder', 'refresh-placeholder', 0)

    async def accept_sign_in() -> OAuthSession:
        started.set()
        await consent.wait()
        return OAuthSession(tokens)

    login = AsyncMock(side_effect=accept_sign_in)
    monkeypatch.setattr(OAuthSession, 'login_async', login)

    instance = FastMCP('oauth-login-test')
    server._register_oauth_tool(instance)
    async with Client(instance) as client, asyncio.timeout(5), asyncio.TaskGroup() as tasks:
        first = tasks.create_task(client.call_tool('oauth_login', {}))
        await started.wait()
        second = await client.call_tool('oauth_login', {})
        assert second.data.success is False
        assert 'in progress' in second.data.message
        consent.set()

    assert first.result().data.success is True
    assert first.result().data.payload is None
    assert load_oauth_tokens(oauth_file) == tokens
    login.assert_awaited_once()


async def test_oauth_login_leaves_the_saved_grant_on_denial(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    oauth_file = tmp_path / 'oauth.sqlite3'
    tokens = OAuthTokens('ut-placeholder', 'refresh-placeholder', 0)
    save_oauth_tokens(oauth_file, tokens)
    monkeypatch.setattr(server.config, 'pararam_oauth_file', oauth_file)
    monkeypatch.setattr(
        OAuthSession, 'login_async', AsyncMock(side_effect=PararamioAuthenticationError('Pararam sign-in was declined'))
    )

    instance = FastMCP('oauth-login-denied-test')
    server._register_oauth_tool(instance)
    async with Client(instance) as client:
        result = await client.call_tool('oauth_login', {})

    assert result.data.success is False
    assert result.data.error == 'Pararam sign-in was declined'
    assert load_oauth_tokens(oauth_file) == tokens


@pytest.mark.parametrize(
    ('setting', 'expected'),
    [
        ('get_chat, search_chats, get_chat', {'get_chat', 'search_chats'}),
        ('get_chat, oauth_login', {'get_chat', 'oauth_login'}),
        ('', set()),
    ],
)
async def test_enabled_tools_restricts_mcp_tool_list(setting: str, expected: set[str]) -> None:
    instance = FastMCP('tool-selection-test')
    server.register_chat_tools(instance)
    server._register_oauth_tool(instance)
    config = Config(_env_file=None, pararam_enabled_tools=setting)
    enabled_tools = config.enabled_tools
    assert enabled_tools is not None
    await server._prune_tools(instance, enabled_tools)

    async with Client(instance) as client:
        assert {tool.name for tool in await client.list_tools()} == expected


async def test_enabled_tools_rejects_an_unknown_name() -> None:
    instance = FastMCP('invalid-tool-selection-test')
    server.register_chat_tools(instance)

    with pytest.raises(ValueError, match=r'PARARAM_ENABLED_TOOLS.*unknown_tool'):
        await server._prune_tools(instance, frozenset({'get_chat', 'unknown_tool'}))


def test_pararam_formatting_guide_mentions_supported_markup() -> None:
    """Test that the MCP guidance documents Pararam-specific formatting."""
    assert 'Markdown headings' in PARARAM_FORMATTING_GUIDE
    assert '**bold**' in PARARAM_FORMATTING_GUIDE
    assert '[#2E7D32](●)' in PARARAM_FORMATTING_GUIDE
    assert '@all' in PARARAM_FORMATTING_GUIDE
    assert 'only when the user explicitly asks' in PARARAM_FORMATTING_GUIDE
    assert 'ask the user for explicit confirmation' in PARARAM_FORMATTING_GUIDE
    assert '[ ](task text)' in PARARAM_FORMATTING_REFERENCE
