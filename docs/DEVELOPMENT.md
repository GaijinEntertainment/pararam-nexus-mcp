# Development Guide

Guide for developers who want to contribute to or extend Pararam Nexus MCP.

## Table of Contents

- [Development Setup](#development-setup)
- [Project Structure](#project-structure)
- [Adding New Tools](#adding-new-tools)
- [Testing](#testing)
- [Code Quality](#code-quality)
- [Debugging](#debugging)
- [Contributing](#contributing)

## Development Setup

### Prerequisites

- Python 3.14 or higher
- [uv](https://github.com/astral-sh/uv) package manager
- Node.js (for MCP Inspector)

### Initial Setup

1. **Clone and install dependencies:**

```bash
git clone https://github.com/GaijinEntertainment/pararam-nexus-mcp.git
cd pararam-nexus-mcp
uv sync --dev
```

2. **Set up pre-commit hooks:**

```bash
uv run pre-commit install
```

This will automatically run linters and formatters on every commit.

3. **Configure environment:**

In default OAuth mode, call `oauth_login` from an MCP client or run
`uv run pararam-nexus-mcp login`. To use password authentication, copy
`.env.example` to `.env` and set the following values.

```env
PARARAM_AUTH_MODE=full
PARARAM_LOGIN=your_email@example.com
PARARAM_PASSWORD=your_password
PARARAM_2FA_KEY=your_2fa_key  # Optional
# DEBUG=true  # Enable debug logging when launching through ./inspector.sh
```

### Run the Development Server

Start the server from the checkout.

```bash
uv run pararam-nexus-mcp
```

If you configured settings in `.env`, pass `--env-file .env` to `uv run`.

To try an unreleased snapshot directly from GitHub, sign in and start the
server with `uvx`.

```bash
pararam_snapshot='git+https://github.com/GaijinEntertainment/pararam-nexus-mcp#subdirectory=packages/pararam-nexus-mcp'
uvx --from "$pararam_snapshot" pararam-nexus-mcp login
uvx --from "$pararam_snapshot" pararam-nexus-mcp
```

### MCP Inspector

MCP Inspector is a development tool for testing and debugging MCP servers interactively.

**Start the inspector:**

```bash
./inspector.sh
```

This will:
1. Start the MCP server with variables from `.env`
2. Connect MCP Inspector to the server
3. Open MCP Inspector in your browser
4. Allow you to test tools interactively

**Manual start:**

```bash
npx @modelcontextprotocol/inspector uv run pararam-nexus-mcp
```

To forward `.env` values such as `DEBUG`, run the manual command with the env file.

```bash
npx @modelcontextprotocol/inspector uv run --env-file .env pararam-nexus-mcp
```

## Project Structure

```
pararam-nexus-mcp/
├── packages/
│   ├── pararam-nexus-mcp/
│   │   ├── src/pararam_nexus_mcp/
│   │   │   ├── server.py         # FastMCP entry point
│   │   │   ├── client.py         # Pararam client wrapper
│   │   │   ├── config.py         # Server configuration
│   │   │   └── tools/            # Posts, chats, and users
│   │   └── tests/
│   └── pararam-nexus-channel/
│       └── src/pararam_nexus_channel/server.py
├── docs/
├── pyproject.toml               # Workspace configuration
├── uv.lock
└── inspector.sh
```

### Key Files

Paths in this section are relative to `packages/pararam-nexus-mcp/`.

**`src/pararam_nexus_mcp/server.py`**
- Main entry point
- Initializes FastMCP server
- Registers all tools
- Handles server lifecycle

**`src/pararam_nexus_mcp/client.py`**
- Wraps `pararamio-aio` client
- Handles authentication
- Uses a saved OAuth grant or password-session cookies
- Provides singleton access

**`src/pararam_nexus_mcp/config.py`**
- Loads environment variables
- Validates configuration
- Provides centralized config access

**`src/pararam_nexus_mcp/tools/posts.py`**
- Message operations (search, get, send)
- File operations (upload, download)

**`src/pararam_nexus_mcp/tools/chats.py`**
- Chat operations (search, get, create)

**`src/pararam_nexus_mcp/tools/users.py`**
- User operations (search, info, team status)

## Adding New Tools

### 1. Create Tool Function

Tools are created using the `@mcp.tool()` decorator:

```python
from fastmcp import FastMCP

def register_my_tools(mcp: FastMCP[None]) -> None:
    """Register my tools with the MCP server."""

    @mcp.tool()
    async def my_new_tool(
        param1: str,
        param2: int = 10,
    ) -> str:
        """
        Brief description of what the tool does.

        Args:
            param1: Description of param1
            param2: Description of param2 (default: 10)

        Returns:
            JSON string with result data
        """
        try:
            client = await get_client()

            # Your implementation here
            result = await client.client.some_operation(param1, param2)

            return json.dumps({
                'success': True,
                'data': result,
            }, indent=2)

        except PararamioAuthenticationError as e:
            logger.error('Authentication failed: %s', e)
            return f'Authentication error: {e!s}'
        except PararamioHTTPRequestError as e:
            logger.error('HTTP request failed: %s', e)
            return f'Request error: {e!s}'
        except (PararamioValidationError, PararamioRequestError) as e:
            logger.error('API error: %s', e)
            return f'API error: {e!s}'
        except httpx.HTTPError as e:
            logger.error('Network error: %s', e)
            return f'Network error: {e!s}'
```

### 2. Best Practices

**Type Annotations:**
- Always use type hints for parameters and return types
- Use `str | None` for optional parameters
- Return `str` for JSON responses, `Image` for images

**Error Handling:**
- Catch specific exceptions from `pararamio_aio._core`
- Never use bare `except Exception:` without a comment explaining why
- Always log errors before returning
- Return user-friendly error messages

**Documentation:**
- Write clear docstrings with Args and Returns sections
- Document default values
- Explain the format of returned data

**Return Format:**
- Return JSON strings using `json.dumps(data, indent=2)`
- Use consistent structure: `{'success': bool, 'data': ...}` or direct data
- For images, return `Image` objects
- For errors, return plain text strings starting with error type

### 3. Register Tool

Add the import and registration call to `packages/pararam-nexus-mcp/src/pararam_nexus_mcp/server.py`.

```python
from pararam_nexus_mcp.tools.my_tools import register_my_tools

# In main():
register_post_tools(mcp)
register_chat_tools(mcp)
register_user_tools(mcp)
register_my_tools(mcp)  # Add this
```

Update the log message to include your new tools:

```python
logger.info(
    'Registered tools: ..., my_new_tool'
)
```

### 4. Document Tool

Add your tool to `docs/TOOLS.md` following the existing format.

## Testing

### Running Tests

```bash
# Run all tests
uv run pytest

# Run with coverage
uv run pytest --cov=pararam_nexus_mcp --cov-report=html

# Run specific test file
uv run pytest packages/pararam-nexus-mcp/tests/test_server.py

# Run specific test
uv run pytest packages/pararam-nexus-mcp/tests/test_server.py::test_version
```

### Writing Tests

Create tests for the MCP server in `packages/pararam-nexus-mcp/tests/`. Add
tests for the channel in `packages/pararam-nexus-channel/tests/`.

```python
import pytest
from pararam_nexus_mcp.client import get_client

@pytest.mark.asyncio
async def test_my_tool():
    """Test my new tool."""
    client = await get_client()

    # Test implementation
    result = await my_function()

    assert result is not None
    assert 'expected_key' in result
```

### Test Coverage

View coverage report:

```bash
uv run pytest --cov=pararam_nexus_mcp --cov-report=html
open htmlcov/index.html
```

Aim for >80% coverage for new code.

## Code Quality

### Linting and Formatting

The project uses `ruff` for linting and formatting:

```bash
# Check code style
uv run ruff check packages/

# Auto-fix issues
uv run ruff check --fix packages/

# Format code
uv run ruff format packages/
```

### Type Checking

The project uses `mypy` for static type checking:

```bash
# Check types
uv run mypy packages/pararam-nexus-mcp/src/pararam_nexus_mcp

# Check specific file
uv run mypy packages/pararam-nexus-mcp/src/pararam_nexus_mcp/tools/posts.py
```

**Type checking rules:**
- All function parameters must have type annotations
- All function return types must be annotated
- Use `str | None` for optional types
- Avoid using `Any` unless necessary

### Code Style Rules

**From `.claude/CLAUDE.md` (enforced by pre-commit):**

1. **Never use Russian** in code, comments, or documentation
2. **Exception handling**: Never use bare `except Exception:` without a comment
3. **Imports**: Always place imports at the top of the file
4. **Commit messages**: Don't add "co-authored with Claude" to commits

**Additional rules:**
- Line length: 120 characters maximum
- Use f-strings for string formatting
- Prefer `async`/`await` over callbacks
- Use descriptive variable names
- Add docstrings to all public functions

### Pre-commit Hooks

Pre-commit hooks run automatically on every commit:

```bash
# Install hooks
uv run pre-commit install

# Run manually on all files
uv run pre-commit run --all-files

# Skip hooks for a single commit (not recommended)
git commit --no-verify
```

Hooks include:
- Ruff linting
- Ruff formatting
- Mypy type checking
- Trailing whitespace removal
- YAML validation

## Debugging

### Debug Mode

Set `DEBUG=true` when starting the server to enable detailed logging.

```bash
# Via environment
DEBUG=true uv run pararam-nexus-mcp
```

If you keep `DEBUG=true` in `.env`, load the file when starting the server.

```bash
uv run --env-file .env pararam-nexus-mcp
```

In debug mode you'll see:
- Full HTTP requests and responses
- Authentication flow details
- Complete error tracebacks
- Detailed API interactions

### Logging

Use Python's logging module:

```python
import logging

logger = logging.getLogger(__name__)

logger.debug('Detailed debug info')
logger.info('General information')
logger.warning('Warning message')
logger.error('Error occurred: %s', error)
```

### Debug a `send_message` Call

Start [MCP Inspector](#mcp-inspector), connect to the server, and select
`send_message` from the tool list. To test a reply with a quote, use the
following arguments with IDs from a test chat. Running the tool posts a message
to that chat.

```json
{
  "chat_id": "123",
  "text": "That's a great idea!",
  "reply_to_message_id": "456",
  "quote_text": "We should implement this feature next week"
}
```

Omit `quote_text` for a plain reply. For a new message, supply only `chat_id`
and `text`. Check the tool response and server logs in Inspector.

### Common Issues

**Import errors:**
- Always use `uv run` to execute commands
- Verify dependencies: `uv sync`

**Authentication issues:**
- Follow the [OAuth sign-in troubleshooting steps](INSTALLATION.md#oauth-sign-in-fails)
  or the [password sign-in steps](INSTALLATION.md#password-sign-in-fails) for the mode you use
- Enable debug mode to see auth details

**Type errors:**
- Run `uv run mypy packages/pararam-nexus-mcp/src/pararam_nexus_mcp`
- Add missing type annotations
- Check for `None` handling

## Contributing

### Git Workflow

1. **Fork the repository**

2. **Create a feature branch:**

```bash
git checkout -b feature/my-new-feature
```

3. **Make your changes:**
   - Write code following the style guide
   - Add tests for new functionality
   - Update documentation

4. **Run quality checks:**

```bash
# Linting
uv run ruff check packages/

# Formatting
uv run ruff format packages/

# Type checking
uv run mypy packages/pararam-nexus-mcp/src/pararam_nexus_mcp

# Tests
uv run pytest
```

5. **Commit your changes:**

```bash
git add .
git commit -m "Add feature: description"
```

Pre-commit hooks will run automatically.

6. **Push to your fork:**

```bash
git push origin feature/my-new-feature
```

7. **Create a Pull Request**

### Commit Message Guidelines

Follow conventional commits format:

```
feat: add new search tool
fix: correct authentication flow
docs: update installation guide
test: add tests for user tools
refactor: improve error handling
chore: update dependencies
```

### Pull Request Guidelines

**PR Description should include:**
- What changes were made
- Why the changes were necessary
- How to test the changes
- Any breaking changes

**Before submitting:**
- All tests pass
- Code coverage doesn't decrease
- Documentation is updated
- Commit messages are clear

### Review Process

1. Automated checks must pass (linting, tests, type checking)
2. Code review by maintainer
3. Address review feedback
4. Merge when approved

## Additional Resources

- [FastMCP Documentation](https://github.com/jlowin/fastmcp)
- [Model Context Protocol](https://modelcontextprotocol.io/)
- [MCP Inspector](https://github.com/modelcontextprotocol/inspector)
