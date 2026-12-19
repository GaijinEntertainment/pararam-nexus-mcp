#!/bin/bash
# Script to run Pararam Nexus MCP server with MCP Inspector

# Get the directory where this script is located
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

echo "🚀 Starting Pararam Nexus MCP server with Inspector..."

cd "$SCRIPT_DIR" || exit 1
UV_ENV_ARGS=()
if [ -f .env ]; then
    UV_ENV_ARGS=(--env-file .env)
fi
exec npx -y @modelcontextprotocol/inspector uv run "${UV_ENV_ARGS[@]}" pararam-nexus-mcp
