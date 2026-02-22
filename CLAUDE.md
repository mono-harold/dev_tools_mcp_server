# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

MCP (Model Context Protocol) server that bridges Claude AI with the MCD PaaS (Monoplus Cloud Manufacturing Database) API. Provides tools for Claude to query database table definitions via authenticated REST calls.

## Commands

```bash
# Install dependencies
uv sync

# Run the MCP server (stdio transport)
./run-mcp.sh

# Run directly
uv run python main.py

# Check server debug logs (stderr redirected here by run-mcp.sh)
cat /tmp/mcp-debug.log
```

No test suite exists yet. Python version: 3.12+.

## Architecture

- **main.py** — Entry point. Configures logging to stderr and starts the FastMCP server on stdio transport.
- **mcd_mcp_db.py** — Core logic. Defines the FastMCP server instance, API authentication, HTTP requests, and all `@mcp.tool()` functions.
- **run-mcp.sh** — Shell wrapper for launching from Claude Desktop via WSL. Redirects stderr to `/tmp/mcp-debug.log`.

### Key Patterns

- **FastMCP tools**: New tools are async functions decorated with `@mcp.tool()` in `mcd_mcp_db.py`. They must return strings.
- **Session management**: Module-level `_session_cookie` holds the JSESSIONID. Tools auto-login on first call and re-authenticate once on failure.
- **All HTTP is async**: Uses `httpx.AsyncClient()` with 30-second timeouts.
- **MCD API endpoints** use `.json` suffixes (e.g., `Login.json`, `DbTableDefinitionSearchRESTFacade.json`) and query parameters for filtering.

## Environment Setup

Copy `.env.sample` to `.env` and fill in credentials. Required variables:
- `MCD_PAAS_API_BASE` — API base URL
- `LOGIN_COMPANY_CD`, `LOGIN_USER_ID`, `LOGIN_PASSWORD`, `LOGIN_BRANCH_NAME` — Auth credentials

## Claude Desktop Integration

The server runs via WSL from Claude Desktop. Config at `%APPDATA%\Claude\claude_desktop_config.json` must use the correct WSL distribution name (check with `wsl -l -v`) and set `"WSL_UTF8": "1"` in `env` to prevent encoding corruption on the Windows/WSL stdout pipe.

Logs for debugging connection issues: `%APPDATA%\Claude\logs\mcp.log` and `mcp-server-mcd-mcp-db.log`.
