"""Tests for server module."""

import sys

import pytest
from fastmcp import Client, FastMCP
from pararamio_aio import PararamioAuthenticationError

from pararam_nexus_mcp import __version__, server
from pararam_nexus_mcp.config import Config
from pararam_nexus_mcp.formatting import PARARAM_FORMATTING_GUIDE, PARARAM_FORMATTING_REFERENCE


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


@pytest.mark.parametrize(
    ('setting', 'expected'),
    [('get_chat, search_chats, get_chat', {'get_chat', 'search_chats'}), ('', set())],
)
async def test_enabled_tools_restricts_mcp_tool_list(setting: str, expected: set[str]) -> None:
    instance = FastMCP('tool-selection-test')
    server.register_chat_tools(instance)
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
