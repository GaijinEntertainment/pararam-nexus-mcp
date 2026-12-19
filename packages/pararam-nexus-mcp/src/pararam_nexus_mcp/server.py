#!/usr/bin/env python3
"""
FastMCP-based Pararam Nexus MCP server implementation.
"""

import argparse
import asyncio
import logging
import os
import sqlite3
import sys

from fastmcp import FastMCP
from pararamio_aio import OAuthSession, PararamioAuthenticationError, PararamioRequestError

from pararam_nexus_mcp.config import Mode, config
from pararam_nexus_mcp.formatting import PARARAM_FORMATTING_GUIDE, PARARAM_FORMATTING_REFERENCE
from pararam_nexus_mcp.oauth import save_oauth_tokens
from pararam_nexus_mcp.tools.chats import register_chat_tools
from pararam_nexus_mcp.tools.posts import register_post_tools
from pararam_nexus_mcp.tools.users import register_user_tools

logger = logging.getLogger(__name__)

# Tool names available in limited (X-UserToken) mode. Everything else is
# stripped after registration. See README "Modes" section for rationale.
LIMITED_MODE_TOOLS: frozenset[str] = frozenset(
    {
        # Chat operations
        'get_chat',
        'create_private_chat',
        'create_group_chat',
        'create_thread_chat',
        # Post operations
        'get_chat_messages',
        'get_message_from_url',
        'get_reply_thread',
        'get_replies_to_post',
        'send_message',
        'edit_post',
        'delete_post',
    }
)

# Initialize FastMCP server
mcp = FastMCP(
    name=config.mcp_server_name,
    instructions=f'{config.mcp_server_instructions}\n\n{PARARAM_FORMATTING_GUIDE}',
)


@mcp.resource(
    'pararam://formatting',
    name='pararam_message_formatting',
    title='Pararam Message Formatting',
    description='Full Pararam message formatting reference for composing send_message and edit_post text.',
    mime_type='text/markdown',
)
def pararam_message_formatting() -> str:
    """Return the full Pararam message formatting reference."""
    return PARARAM_FORMATTING_REFERENCE


async def _prune_tools(server: FastMCP[None], mode: Mode, enabled_tools: frozenset[str] | None) -> list[str]:
    """Restrict the tool registry to tools permitted by the mode and selected by the user."""
    registered = {tool.name for tool in await server.list_tools()}
    allowed = registered & LIMITED_MODE_TOOLS if mode == 'limited' else registered
    if enabled_tools is not None:
        unavailable = enabled_tools - allowed
        if unavailable:
            names = ', '.join(sorted(unavailable))
            raise ValueError(f'PARARAM_ENABLED_TOOLS contains tools unavailable in {mode} mode: {names}')
        allowed = allowed.intersection(enabled_tools)

    for name in registered - allowed:
        server.local_provider.remove_tool(name)
    return sorted(allowed)


def _login() -> None:
    try:
        session = OAuthSession.login()
        save_oauth_tokens(config.pararam_oauth_file, session.tokens)
    except KeyboardInterrupt:
        raise SystemExit(130) from None
    except sqlite3.Error as exc:
        code = getattr(exc, 'sqlite_errorcode', 0) & 0xFF
        if code in {sqlite3.SQLITE_CORRUPT, sqlite3.SQLITE_NOTADB}:
            raise SystemExit(
                'OAuth storage is corrupt. Set PARARAM_OAUTH_FILE to a new path in both environments '
                'and run pararam-nexus-mcp login again.'
            ) from None
        raise SystemExit(f'Pararam OAuth sign-in failed: {exc!s}') from None
    except (OSError, PararamioAuthenticationError, PararamioRequestError) as exc:
        raise SystemExit(f'Pararam OAuth sign-in failed: {exc!s}') from None
    print('OAuth session saved.', file=sys.stderr)


def main() -> None:
    """Main entry point for the Pararam Nexus MCP server."""
    parser = argparse.ArgumentParser(description='Run the Pararam MCP server or sign in with OAuth.')
    parser.add_argument('command', nargs='?', choices=['login'], help='Sign in to Pararam using your browser')
    args = parser.parse_args()
    if args.command == 'login':
        _login()
        return

    try:
        # Validate configuration
        config.validate_credentials()
        mode = config.mode
        enabled_tools = config.enabled_tools

        # Set up logging (do this before the first logger.info call below)
        log_level = logging.DEBUG if os.getenv('DEBUG') else logging.INFO
        logging.basicConfig(
            level=log_level,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        )

        register_post_tools(mcp)
        register_chat_tools(mcp)
        if mode != 'limited':
            register_user_tools(mcp)

        if mode == 'limited' or enabled_tools is not None:
            remaining = asyncio.run(_prune_tools(mcp, mode, enabled_tools))
            logger.info(
                'Starting %s (%s mode, %d tools): %s',
                config.mcp_server_name,
                mode,
                len(remaining),
                ', '.join(remaining),
            )
        else:
            logger.info(
                'Starting %s (%s mode): '
                'Posts: search_messages, get_chat_messages, send_message, '
                'build_conversation_thread, upload_file_to_chat, get_message_from_url, '
                'get_post_attachments, download_post_attachment | '
                'Chats: search_chats | '
                'Users: search_users, get_user_info, get_user_team_status',
                config.mcp_server_name,
                mode,
            )

        # Run the server - this blocks until interrupted
        mcp.run()

        sys.exit(0)
    except KeyboardInterrupt:
        # Clean exit on Ctrl-C without showing traceback
        print('\nShutting down...', file=sys.stderr)
        sys.exit(0)
    except (ValueError, PararamioRequestError) as e:
        # Configuration errors - show user-friendly message
        print(f'\n❌ Configuration Error:\n{e!s}', file=sys.stderr)
        print('\n💡 Tip: Check your .env file and ensure all required credentials are set.', file=sys.stderr)
        sys.exit(1)
    except Exception as e:  # COMMENT: Top-level handler to prevent silent crashes and ensure proper error logging
        if os.getenv('DEBUG'):
            # Show full traceback in debug mode
            raise
        # Show only the error message in production
        print(f'\n❌ Error starting server: {e!s}', file=sys.stderr)
        print('\n💡 Tip: Set DEBUG=true for detailed error information.', file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    main()
