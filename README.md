# Pararam Nexus MCP

A Model Context Protocol (MCP) server for interacting with [pararam.io](https://pararam.io) - a modern communication and collaboration platform.

## Installation

### Quick Install with uvx (Recommended)

Configure your [MCP client](#mcp-client-configuration) to start the server with
this command.

```bash
uvx pararam-nexus-mcp
```

Ask the agent to sign in to Pararam using `oauth_login`, then approve access in
your browser.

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

## Configuration

The server supports OAuth and password-based sign-in.

### OAuth mode (default)

The `oauth_login` tool opens a browser on the machine running the MCP server
and waits for you to approve access. Once the tool reports success, you can
use the other Pararam tools in the same session. Use `oauth_login` again if
Pararam asks you to sign in again.

For servers without access to your browser, such as a typical Docker setup,
or when `oauth_login` is outside your tool allow-list, sign in from a terminal
on the machine with the browser.

```sh
uvx pararam-nexus-mcp login
```

The server saves the OAuth session in your OS's per-user data directory and
updates the saved tokens as they rotate.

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

Add the server to Claude Code.

```bash
claude mcp add pararam-nexus -- uvx pararam-nexus-mcp
```

### Claude Desktop

1. Open Claude Desktop preferences and navigate to the MCP section.
2. Click Edit to open `claude_desktop_config.json`.
3. Add the server configuration.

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

Add the server to `.cursor/mcp.json`.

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

For any client that supports stdio, including the harnesses in Paseo, configure
`uvx` as the command and `pararam-nexus-mcp` as its argument.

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

### Expose Only Selected Tools

Use `PARARAM_ENABLED_TOOLS` to start the server with only message search and
chat history.

```bash
PARARAM_ENABLED_TOOLS=search_messages,get_chat_messages uvx pararam-nexus-mcp
```

For a client that starts the server, set the variable in the server entry's
environment and restart the MCP server. See the
[client and Docker examples](docs/INSTALLATION.md#restricting-the-tool-set).

This setting works with OAuth and password sign-in. Omit it to expose all tools.
An empty value exposes zero tools. Unknown names cause a startup configuration error.
In OAuth mode, include `oauth_login` in the list if you want to sign in from
your MCP client. You can also use [terminal sign-in](#oauth-mode-default).

## Usage

After [signing in](#oauth-mode-default), ask your MCP client to search your
Pararam chats or messages.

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

The tools below cover common operations. Check your MCP client's tool list
to see which tools your server exposes.

### Authentication

- **oauth_login**: Open the browser and sign in to Pararam in OAuth mode.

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

## Development

See the [Development Guide](docs/DEVELOPMENT.md) for running from source,
testing changes, and debugging tools with MCP Inspector.

## Dependencies

- **FastMCP**: Model Context Protocol server framework
- **pararamio-aio**: Async Python client for pararam.io API
- **httpx**: Modern HTTP client
- **Pydantic**: Data validation using Python type annotations

## License

MIT
