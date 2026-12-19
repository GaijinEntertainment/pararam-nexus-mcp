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

### 2. Sign in with OAuth

Authorize the server in your browser. The server saves the grant in your per-user
data directory.

```bash
uvx pararam-nexus-mcp login
```

For a custom database, set `PARARAM_OAUTH_FILE` to the same absolute path for both
commands. The database and its directory must be writable for token refresh.

### 3. Verify Package Startup

After browser sign-in, verify `uvx` can install and start the server.

```bash
uvx pararam-nexus-mcp
```

Press Ctrl-C to stop the server.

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

Complete the browser sign-in first, then configure the stdio server.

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

### 3. Restart Claude Desktop

Close and reopen Claude Desktop for the changes to take effect.

### 4. Verify Integration

In Claude Desktop, you should now be able to use Pararam Nexus MCP tools. Try asking:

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
| `PARARAM_ENABLED_TOOLS` | No | All tools | Comma-separated tool names such as `get_chat,get_chat_messages` |
| `DEBUG` | No | Unset | A non-empty value such as `true` enables debug logging |

Existing password configurations need `PARARAM_AUTH_MODE=full`. To migrate a
service-token configuration to OAuth, remove the old `PARARAM_AUTH_MODE=limited`
and `PARARAM_USER_TOKEN` settings, then run `uvx pararam-nexus-mcp login`.

In both modes, `PARARAM_ENABLED_TOOLS=get_chat,get_chat_messages` exposes only
those two tools. An empty value exposes zero tools. An unknown name causes a
startup configuration error.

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

If you want to contribute or develop the project:

### 1. Clone the Repository

```bash
git clone <repository-url>
cd pararam-nexus-mcp
uv sync --dev
```

This will:
- Create a virtual environment
- Install all required dependencies
- Install development dependencies (linters, type checkers, test tools)

### 2. Configure Local Environment

For OAuth, run `uv run pararam-nexus-mcp login`. For password sign-in, copy the
example configuration and set `PARARAM_AUTH_MODE=full` along with your credentials.

```bash
cp .env.example .env
```

### 3. Install Pre-commit Hooks

```bash
uv run pre-commit install
```

This will automatically run linters and formatters before each commit.

### 4. Run Tests

```bash
# Run all tests
uv run pytest

# Run with coverage
uv run pytest --cov=src/pararam_nexus_mcp --cov-report=html

# View coverage report
open htmlcov/index.html
```

### 5. Run Linters

```bash
# Check code style
uv run ruff check src/

# Format code
uv run ruff format src/

# Type checking
uv run mypy src/pararam_nexus_mcp
```

### 6. Debug Mode

Enable debug mode for detailed logging:

```bash
# Via environment variable
DEBUG=true uv run pararam-nexus-mcp

# Or in .env file
echo "DEBUG=true" >> .env
uv run --env-file .env pararam-nexus-mcp
```

In debug mode, you'll see:
- Detailed HTTP requests and responses
- Authentication flow details
- Full error tracebacks
- API call details

## Troubleshooting

### OAuth Sign-In Fails

1. Run `uvx pararam-nexus-mcp login` as the same user who runs the MCP client.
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
2. Confirm browser sign-in finished on the same user account as Claude Desktop
3. Check Claude Desktop logs for errors:
   - macOS: `~/Library/Logs/Claude/mcp*.log`
   - Windows: `%APPDATA%\Claude\logs\mcp*.log`
4. Restart Claude Desktop after config changes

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
