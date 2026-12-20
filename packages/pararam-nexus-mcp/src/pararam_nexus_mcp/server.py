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

from pararam_nexus_mcp.config import config
from pararam_nexus_mcp.formatting import PARARAM_FORMATTING_GUIDE, PARARAM_FORMATTING_REFERENCE
from pararam_nexus_mcp.helpers import error_response, success_response
from pararam_nexus_mcp.models import ToolResponse
from pararam_nexus_mcp.oauth import save_oauth_tokens
from pararam_nexus_mcp.tools.chats import register_chat_tools
from pararam_nexus_mcp.tools.posts import register_post_tools
from pararam_nexus_mcp.tools.users import register_user_tools

logger = logging.getLogger(__name__)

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


async def _prune_tools(server: FastMCP[None], enabled_tools: frozenset[str]) -> None:
    """Keep only the selected tools in the registry."""
    registered = {tool.name for tool in await server.list_tools()}
    unknown = enabled_tools - registered
    if unknown:
        names = ', '.join(sorted(unknown))
        raise ValueError(f'PARARAM_ENABLED_TOOLS contains unknown tools: {names}')

    for name in registered - enabled_tools:
        server.local_provider.remove_tool(name)


def _register_oauth_tool(server: FastMCP[None]) -> None:
    login_lock = asyncio.Lock()

    @server.tool()
    async def oauth_login() -> ToolResponse[None]:
        """Open the browser on the MCP server host and wait for Pararam consent.

        Call when the user asks to sign in or reconnect. The new grant replaces
        any saved grant and can be used by other tools without restarting.

        Returns:
            The sign-in result. Tokens are stored locally.
        """
        if login_lock.locked():
            return error_response('Pararam OAuth sign-in is in progress', 'Finish the existing browser sign-in.')

        async with login_lock:
            try:
                session = await OAuthSession.login_async()
            except (OSError, PararamioAuthenticationError) as exc:
                return error_response('Pararam OAuth sign-in failed', str(exc))

            try:
                await asyncio.to_thread(save_oauth_tokens, config.pararam_oauth_file, session.tokens)
            except OSError, sqlite3.Error, PararamioRequestError:
                return error_response(
                    'Could not save the Pararam OAuth session',
                    'Check PARARAM_OAUTH_FILE and its permissions, then try again.',
                )

        return success_response('Pararam OAuth session saved. You can now use the other Pararam tools.', None)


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
        config.validate_credentials(allow_missing_oauth=True)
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
        register_user_tools(mcp)
        if mode == 'oauth':
            _register_oauth_tool(mcp)

        if enabled_tools is not None:
            asyncio.run(_prune_tools(mcp, enabled_tools))
            logger.info(
                'Starting %s (%s mode, %d tools): %s',
                config.mcp_server_name,
                mode,
                len(enabled_tools),
                ', '.join(sorted(enabled_tools)),
            )
        else:
            logger.info('Starting %s (%s mode)', config.mcp_server_name, mode)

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
