#!/bin/bash
# Script to run Pararam Nexus MCP server with MCP Inspector

# Get the directory where this script is located
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

echo "🚀 Starting Pararam Nexus MCP server with Inspector..."

cd "$SCRIPT_DIR" || exit 1
exec npx -y @modelcontextprotocol/inspector uv run pararam-nexus-mcp
