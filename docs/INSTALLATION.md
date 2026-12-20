# Installation Guide

Complete guide for installing and configuring Pararam Nexus MCP.

## Prerequisites

- Python 3.14 or higher
- [uv](https://github.com/astral-sh/uv) package manager
- A pararam.io account with API access

## Installation Steps

### 1. Install UV Package Manager

If you don't have `uv` installed:

```bash
# macOS/Linux
curl -LsSf https://astral.sh/uv/install.sh | sh

# Windows
powershell -c "irm https://astral.sh/uv/install.ps1 | iex"
```

### 2. Start the server

Configure your MCP client with `uvx` as the command and `pararam-nexus-mcp` as
its argument. You can run the same command in a terminal to verify startup.

```bash
uvx pararam-nexus-mcp
```

Press Ctrl-C to stop the server if you started it in a terminal.

### 3. Sign in with OAuth

Ask your agent to call `oauth_login` and approve access in the browser on the
machine running the MCP server. You can start using Pararam tools as soon as
the call succeeds.

If the server cannot open a browser, or you excluded `oauth_login` from your
tool list, sign in from a terminal on the browser host.

```bash
uvx pararam-nexus-mcp login
```

The server saves the grant in your per-user data directory. When using terminal
sign-in with a custom database, set `PARARAM_OAUTH_FILE` to the same absolute
path for both commands. The database and its directory must be writable for
token refresh.

For container-based clients, follow the [Docker OAuth setup](../README.md#docker-installation).

## Configuring Claude Desktop

To use Pararam Nexus MCP with Claude Desktop, you need to add it to your MCP configuration.

### 1. Locate Claude Desktop Config

The configuration file is located at:

- **macOS**: `~/Library/Application Support/Claude/claude_desktop_config.json`
- **Windows**: `%APPDATA%\Claude\claude_desktop_config.json`
- **Linux**: `~/.config/Claude/claude_desktop_config.json`

### 2. Add MCP Server Configuration

Edit the configuration file and add the Pararam Nexus MCP server:

```json
{
  "mcpServers": {
    "pararam-nexus": {
      "command": "uvx",
      "args": ["pararam-nexus-mcp"]
    }
  }
}
```

To limit the tools available in Claude Desktop, add the
[`env` setting for a restricted tool set](#restricting-the-tool-set).

### 3. Restart Claude Desktop

Close and reopen Claude Desktop for the changes to take effect.

### 4. Verify Integration

In Claude Desktop, [sign in to Pararam](#3-sign-in-with-oauth), then try asking:

> "Search for messages containing 'bug' in pararam"

Claude should be able to access the MCP tools and execute the search.

## Configuration Options

### Environment Variables

All configuration is done through environment variables:

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `PARARAM_AUTH_MODE` | No | `oauth` | Select `oauth` or `full` (password) |
| `PARARAM_OAUTH_FILE` | No | `oauth.sqlite3` in the per-user data directory | Absolute path for the browser sign-in grant |
| `PARARAM_LOGIN` | Full mode | - | Your pararam.io email/username |
| `PARARAM_PASSWORD` | Full mode | - | Your pararam.io password |
| `PARARAM_2FA_KEY` | No | - | TOTP secret key for 2FA in full mode |
| `PARARAM_ENABLED_TOOLS` | No | All tools | Comma-separated tool names such as `search_messages,get_chat_messages` |
| `DEBUG` | No | Unset | A non-empty value such as `true` enables debug logging |

Existing password configurations need `PARARAM_AUTH_MODE=full`. To migrate a
service-token configuration to OAuth, remove the old `PARARAM_AUTH_MODE=limited`
and `PARARAM_USER_TOKEN` settings, then [sign in with OAuth](#3-sign-in-with-oauth).

### Restricting the Tool Set

Add `PARARAM_ENABLED_TOOLS` to the environment of the `pararam-nexus` server.
In Claude Desktop or Cursor, use the `env` object in the server entry.

```json
{
  "mcpServers": {
    "pararam-nexus": {
      "command": "uvx",
      "args": ["pararam-nexus-mcp"],
      "env": {
        "PARARAM_ENABLED_TOOLS": "search_messages,get_chat_messages"
      }
    }
  }
}
```

Restart the MCP server. It exposes `search_messages` and
`get_chat_messages`. For Docker, pass
`-e PARARAM_ENABLED_TOOLS=search_messages,get_chat_messages` before the image
name in the [`docker run` command](../README.md#docker-installation).

The variable accepts a comma-separated list of tool names and works in both
authentication modes. Omit it to expose all tools or set it to `""` to expose
zero tools. An unknown name causes a startup configuration error.
In OAuth mode, include `oauth_login` to let the agent start browser sign-in.
Use [terminal sign-in](#3-sign-in-with-oauth) with the example above.

### OAuth Session Storage

Browser sign-in writes `oauth.sqlite3` to the per-user data directory. Launch
the MCP client as the same user. Set `PARARAM_OAUTH_FILE` in both environments
if the client should use a different absolute database path.

```text
Linux:   ~/.local/share/pararam-nexus-mcp/oauth.sqlite3
macOS:   ~/Library/Application Support/pararam-nexus-mcp/oauth.sqlite3
Windows: %LOCALAPPDATA%\pararam-nexus-mcp\oauth.sqlite3
```

### Password Sign-In (Full Mode)

If you use password sign-in, set these variables in the MCP client's environment.

```env
PARARAM_AUTH_MODE=full
PARARAM_LOGIN=your_email@example.com
PARARAM_PASSWORD=your_password
# PARARAM_2FA_KEY=your_totp_secret_key
```

For two-factor authentication, use the TOTP secret from your Pararam security
settings as `PARARAM_2FA_KEY`.

In full mode, the MCP server automatically manages authentication sessions using a cookie file
stored in the per-user data directory:

```
Linux:   ~/.local/share/pararam-nexus-mcp/cookies.json
macOS:   ~/Library/Application Support/pararam-nexus-mcp/cookies.json
Windows: %LOCALAPPDATA%\pararam-nexus-mcp\cookies.json
```

The directory is created with `0700` and the file with `0600` permissions. Override the location
with `PARARAM_COOKIE_FILE` (absolute path). This file is created and maintained automatically — you
don't need to manage it.

**Security Note:** This file contains sensitive session data. Keep it secure and don't commit it to version control.

## Development Setup

See the [Development Guide](DEVELOPMENT.md#development-setup) to run from
source. It also covers [tests](DEVELOPMENT.md#testing) and [debugging](DEVELOPMENT.md#debugging).

## Troubleshooting

### OAuth Sign-In Fails

1. If `oauth_login` cannot open a browser, run `uvx pararam-nexus-mcp login`
   as the same user who runs the MCP client, on a machine with a browser.
2. With a custom `PARARAM_OAUTH_FILE`, use the same path for sign-in and for the
   client. Ensure the database and its directory are writable.
3. If the grant expires or is rejected, sign in again. For a corrupt database,
   set `PARARAM_OAUTH_FILE` to a new path in both environments and sign in.

### Module Not Found Errors

**Problem:** Import errors when running the server

**Solutions:**
1. For normal usage, run the package with `uvx pararam-nexus-mcp`
2. For local development, ensure dependencies are installed: `uv sync`
3. For local development commands, use `uv run`
4. Check Python version: `python --version` (must be 3.14+)

### Claude Desktop Can't Find MCP Server

**Problem:** MCP tools don't appear in Claude Desktop

**Solutions:**
1. Verify `claude_desktop_config.json` uses `"command": "uvx"` and `"args": ["pararam-nexus-mcp"]`
2. Check Claude Desktop logs for errors:
   - macOS: `~/Library/Logs/Claude/mcp*.log`
   - Windows: `%APPDATA%\Claude\logs\mcp*.log`
3. Restart Claude Desktop after config changes

### Connection Errors

**Problem:** Network or connection errors

**Solutions:**
1. Check your internet connection
2. Verify pararam.io is accessible
3. Check if you're behind a proxy (may need proxy configuration)
4. Try with debug mode enabled to see detailed error messages

### Password Sign-In Fails

1. Confirm the client sets `PARARAM_AUTH_MODE=full` and the password credentials.
2. If the account uses 2FA, verify its `PARARAM_2FA_KEY`.
3. If the saved password session is stale, remove the per-user `cookies.json` or
   the file at `PARARAM_COOKIE_FILE` and restart the MCP client.

## Uninstallation

To completely remove Pararam Nexus MCP:

### 1. Remove from Claude Desktop

Edit `claude_desktop_config.json` and remove the `pararam-nexus` entry.

### 2. Delete Project Files

```bash
rm -rf /path/to/pararam-nexus-mcp
```

### 3. Remove saved sessions

Remove `cookies.json` or `oauth.sqlite3` from the Pararam Nexus MCP per-user
data directory shown above. If you configured `PARARAM_COOKIE_FILE` or
`PARARAM_OAUTH_FILE`, remove the file at that path.

## Next Steps

- Read the [Tools Documentation](TOOLS.md) to learn about available tools
- Check the [Development Guide](DEVELOPMENT.md) for contribution guidelines
- Review the [API Reference](API.md) for technical details
