# Pararam Nexus MCP

A Model Context Protocol (MCP) server for interacting with [pararam.io](https://pararam.io) - a modern communication and collaboration platform.

## About pararam.io

Pararam.io is a communication platform that provides:

- **Messaging**: Create groups and private chats
- **Team Organization**: Organize people into teams
- **Communication**: Group and private calls (audio and video)
- **Cross-platform**: Available on mobile (iOS, Android, Huawei) and web

This MCP server uses the `pararamio-aio` library to provide asynchronous access to pararam.io features through the Model Context Protocol.

## Features

- Asynchronous API client for pararam.io
- Browser OAuth with persisted sessions and automatic token refresh
- Optional password sign-in with two-factor authentication (TOTP)
- Comprehensive chat and message management
- File attachment handling (upload and download)
- URL-based message retrieval
- Conversation thread building

## Available Tools

### Message Operations
- **search_messages**: Search for messages across all chats with advanced search syntax (Boolean operators, wildcards, filters)
- **get_chat_messages**: Get recent messages from a specific chat
- **send_message**: Send a message to a chat with optional reply and quote text
- **get_message_from_url**: Extract and retrieve a message from pararam.io URL

### Chat Operations
- **search_chats**: Search for chats by name or description
- **build_conversation_thread**: Build a conversation tree from a root message

### File Operations
- **upload_file_to_chat**: Upload files to a chat (from path or base64 content)
- **get_post_attachments**: List all attachments in a post
- **download_post_attachment**: Download attachments (to disk or as ImageContent)
  - 1 MiB download limit by default. Override with `PARARAM_MAX_ATTACHMENT_SIZE_MB` (for example, `50` for QA logs).
  - Supported formats for direct display: images (JPEG, PNG, GIF, WEBP), documents (PDF, DOCX, DOC, TXT, RTF, ODT, HTML, EPUB), spreadsheets (XLSX, XLS, CSV), data (JSON, XML)
  - Returns ImageContent for supported types (displays natively in Claude Desktop/Code)
  - For unsupported types, requires output_path to save to disk
  - Saves to disk when output path is provided

### User Operations
- **search_users**: Search for users by name or unique name
- **get_user_info**: Get detailed information about a specific user
- **get_user_team_status**: Get user's status in teams (member, admin, guest)

## Tool Details

### send_message

Send a message to a chat with optional reply and quote functionality.

**Parameters:**
- `chat_id` (required): ID of the chat to send message to
- `text` (required): Message text to send
- `reply_to_message_id` (optional): Post number to reply to
- `quote_text` (optional): Text to quote from the replied message (only used with `reply_to_message_id`)

**Message formatting:**
Pararam supports Markdown-like text, but does not support Markdown headings (`#`, `##`, `###`).
Use `**bold**` section titles instead. Use colors as `[#RRGGBB](text)`;
colored bullet example: `[#2E7D32](●)`. Keep tables simple because colors may not render inside
table cells. Use `@all`, `@online`, `@admin`, and `@groups` only when the user explicitly asks
for broad notification, and ask for explicit confirmation before sending such mentions.
See [docs/PARARAM_FORMATTING.md](docs/PARARAM_FORMATTING.md) for the full syntax.

**Examples:**
```python
# Simple message
send_message(chat_id="123", text="Hello!")

# Reply to a message
send_message(
    chat_id="123",
    text="I agree!",
    reply_to_message_id="456"
)

# Reply with quoted text
send_message(
    chat_id="123",
    text="That's a great idea!",
    reply_to_message_id="456",
    quote_text="We should implement this feature next week"
)
```

## Installation

### Quick Install with uvx (Recommended)

Sign in once in your browser, then start the published MCP server.

```bash
uvx pararam-nexus-mcp login
uvx pararam-nexus-mcp
```

For unreleased development snapshots, you can run directly from GitHub:

```bash
uvx --from git+https://github.com/GaijinEntertainment/pararam-nexus-mcp pararam-nexus-mcp login
uvx --from git+https://github.com/GaijinEntertainment/pararam-nexus-mcp pararam-nexus-mcp
```

For local development, clone the repository and install dependencies:

```bash
git clone https://github.com/GaijinEntertainment/pararam-nexus-mcp.git ~/.mcp/pararam-nexus-mcp
cd ~/.mcp/pararam-nexus-mcp
uv sync
uv run pararam-nexus-mcp login
```

### Docker Installation

On macOS or Linux, sign in on the Docker host. If you already signed in, reuse
the directory containing your `oauth.sqlite3` database.

```bash
# macOS
pararam_oauth_dir="$HOME/Library/Application Support/pararam-nexus-mcp"
# On Linux use this path instead
# pararam_oauth_dir="${XDG_DATA_HOME:-$HOME/.local/share}/pararam-nexus-mcp"

# First sign-in only
PARARAM_OAUTH_FILE="$pararam_oauth_dir/oauth.sqlite3" uvx pararam-nexus-mcp login
```

Start the container with your user ID and a writable mount of the OAuth directory.
The server saves refreshed tokens there.

```bash
docker run -i --rm --user "$(id -u):$(id -g)" \
  --mount "type=bind,source=$pararam_oauth_dir,target=/oauth" \
  -e PARARAM_OAUTH_FILE=/oauth/oauth.sqlite3 \
  ivolnistov/pararam-nexus-mcp:latest
```

The image is also available as `ghcr.io/gaijinentertainment/pararam-nexus-mcp:latest`.

### Development Installation

For local development:

```bash
git clone https://github.com/GaijinEntertainment/pararam-nexus-mcp.git
cd pararam-nexus-mcp
uv sync --dev
```

## Configuration

The server supports OAuth and password-based sign-in.

### OAuth mode (default)

Run `pararam-nexus-mcp login` and authorize access in the browser. The tool saves
the OAuth session in your OS's per-user data directory and updates the saved
tokens as they rotate.

```sh
uvx pararam-nexus-mcp login
uvx pararam-nexus-mcp
```

For a separate session database, set `PARARAM_OAUTH_FILE` to the same absolute
path for `login` and the MCP server. The server needs write access to the
database and its directory to store refreshed tokens.

### Full mode — login + password (+ optional 2FA)

The server saves the session cookies between runs.

```env
PARARAM_AUTH_MODE=full
PARARAM_LOGIN=your_login
PARARAM_PASSWORD=your_password
PARARAM_2FA_KEY=your_2fa_key  # optional
```

## MCP Client Configuration

### Claude Code (CLI)

Sign in with `uvx pararam-nexus-mcp login`, then add the server:

```bash
claude mcp add pararam-nexus -- uvx pararam-nexus-mcp
```

### Claude Desktop

1. Run `uvx pararam-nexus-mcp login`.
2. Open Claude Desktop preferences and navigate to the MCP section.
3. Click Edit to open `claude_desktop_config.json`.
4. Add the server configuration.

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

### Cursor IDE

Run `uvx pararam-nexus-mcp login` and add the server to `.cursor/mcp.json`.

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

### Other MCP-Compatible Clients

For any client that supports stdio, including the harnesses in Paseo, run
`uvx pararam-nexus-mcp login` once. Configure `uvx` as the command and
`pararam-nexus-mcp` as its argument. Use the same user account for sign-in and
for running the MCP server so it can find the saved grant.

For containers, configure the [Docker launch command](#docker-installation) as
the stdio command. In JSON, pass `docker` as `command` and its arguments as an array.
Replace the shell substitutions with your numeric UID and GID and the absolute
host path to the OAuth directory.

**Environment variables:**
- `PARARAM_AUTH_MODE`: `oauth` (default) or `full` for password sign-in
- `PARARAM_OAUTH_FILE` (optional): Override the per-user OAuth database path
- `PARARAM_LOGIN` (full mode): Your pararam.io login
- `PARARAM_PASSWORD` (full mode): Your pararam.io password
- `PARARAM_2FA_KEY` (optional): Your 2FA secret key for TOTP authentication in full mode
- `PARARAM_ENABLED_TOOLS` (optional): Comma-separated tool names to expose

To expose selected tools, set `PARARAM_ENABLED_TOOLS=search_messages,get_chat_messages`
in the MCP client's environment. With the variable unset, the server exposes all
tools. An empty value exposes zero tools. Unknown names cause a startup configuration error.

## Usage

Start the server after the one-time browser sign-in described above.

### If installed with uvx:

```bash
uvx pararam-nexus-mcp
```

### If cloned locally:

```bash
cd ~/.mcp/pararam-nexus-mcp
uv run pararam-nexus-mcp
```

### For development:

```bash
uv run pararam-nexus-mcp
```

## Development

Install pre-commit hooks:

```bash
uv run pre-commit install
```

Run linting and formatting:

```bash
uv run ruff check --fix src/
uv run ruff format src/
```

Run type checking:

```bash
uv run mypy src/pararam_nexus_mcp
```

Run tests:

```bash
uv run pytest
```

## Dependencies

- **FastMCP**: Model Context Protocol server framework
- **pararamio-aio**: Async Python client for pararam.io API
- **httpx**: Modern HTTP client
- **Pydantic**: Data validation using Python type annotations

## License

MIT
