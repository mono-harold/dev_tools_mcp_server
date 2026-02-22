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
- **mcd_mcp_db.py** — Core logic. Defines the FastMCP server instance, API authentication, HTTP requests, and the REST-based `get_db_table_definition` tool.
- **mcd_mcp_table_create.py** — PostgreSQL-based tools for creating, querying, updating, and deleting table/column metadata via asyncpg.
- **run-mcp.sh** — Shell wrapper for launching from Claude Desktop via WSL. Redirects stderr to `/tmp/mcp-debug.log`.

### Key Patterns

- **FastMCP tools**: New tools are async functions decorated with `@mcp.tool()`. REST tools live in `mcd_mcp_db.py`, PostgreSQL tools in `mcd_mcp_table_create.py`. They must return strings.
- **Session management**: Module-level `_session_cookie` holds the JSESSIONID. REST tools auto-login on first call and re-authenticate once on failure.
- **All HTTP is async**: Uses `httpx.AsyncClient()` with 30-second timeouts.
- **All DB is async**: Uses `asyncpg` with a lazy-initialized connection pool.
- **MCD API endpoints** use `.json` suffixes (e.g., `Login.json`, `DbTableDefinitionSearchRESTFacade.json`) and query parameters for filtering.

## MCP Tools Reference

Full documentation for each tool is in `docs/tools/`. **Read the relevant doc before using or modifying a tool.**

### Tool Rules (mandatory)

1. **Always call `validate_user` first** — every session must start by validating the user and obtaining `userId` + `metakeeperId`.
2. **`userId` goes into audit fields** — all tools that write data (`create_table`, `add_column`, `save_term_translation`, `update_column`) must receive `userId` for `createdby`/`updatedby`.
3. **PK columns are required** — every table must have at least one column with `stereotype='pk'`. `finalize_table` enforces this.
4. **Confirm before deleting** — always call `preview_cancel_table` and show the physical name, logical name, and branch to the user. Wait for explicit confirmation before calling `cancel_table_creation`.
5. **Resolve unknown IDs before operating** — if `tableId` is unknown, use `get_table_info`. If `columnId` is unknown, ask the user for the column name and use `get_column_info`.
6. **Naming convention is automatic** — physical names (`tableName`, `columnName`, `physicalkeyword`) are transformed by the `NAMING_CONVENTION` env var. Do not manually case-convert.
7. **Column types are restricted** — `columnType` is validated against the `ALLOWED_COLUMN_TYPES` env var.

### Tools (12 total)

| Tool | Module | Doc | Purpose |
|---|---|---|---|
| `get_db_table_definition` | `mcd_mcp_db` | [doc](docs/tools/get_db_table_definition.md) | Query table definitions via REST API |
| `validate_user` | `mcd_mcp_table_create` | [doc](docs/tools/validate_user.md) | Validate user + branch, get metakeeperId |
| `create_table` | `mcd_mcp_table_create` | [doc](docs/tools/create_table.md) | Create a new table definition |
| `translate_column_name` | `mcd_mcp_table_create` | [doc](docs/tools/translate_column_name.md) | Look up physical name from term dictionary |
| `save_term_translation` | `mcd_mcp_table_create` | [doc](docs/tools/save_term_translation.md) | Save a new logical-to-physical translation |
| `add_column` | `mcd_mcp_table_create` | [doc](docs/tools/add_column.md) | Add a column to a table |
| `get_table_info` | `mcd_mcp_table_create` | [doc](docs/tools/get_table_info.md) | Look up table by name (working + committed) |
| `get_column_info` | `mcd_mcp_table_create` | [doc](docs/tools/get_column_info.md) | List columns for a table |
| `update_column` | `mcd_mcp_table_create` | [doc](docs/tools/update_column.md) | Update column properties |
| `finalize_table` | `mcd_mcp_table_create` | [doc](docs/tools/finalize_table.md) | Verify PK exists before completing |
| `preview_cancel_table` | `mcd_mcp_table_create` | [doc](docs/tools/preview_cancel_table.md) | Preview deletion details for confirmation |
| `cancel_table_creation` | `mcd_mcp_table_create` | [doc](docs/tools/cancel_table_creation.md) | Delete table and columns (irreversible) |

## Environment Setup

Copy `.env.sample` to `.env` and fill in credentials. Required variables:
- `MCD_PAAS_API_BASE` — API base URL
- `LOGIN_COMPANY_CD`, `LOGIN_USER_ID`, `LOGIN_PASSWORD`, `LOGIN_BRANCH_NAME` — Auth credentials
- `PG_HOST`, `PG_PORT`, `PG_DATABASE`, `PG_USER`, `PG_PASSWORD` — PostgreSQL connection
- `TENANT_CD` — Tenant code (maps to both `tenantcode` and `sys_tenantcode`)
- `NAMING_CONVENTION` — Physical name casing: `UPPER_SNAKE` (default), `lower_snake`, or `none`
- `ALLOWED_COLUMN_TYPES` — Comma-separated list of valid column types

## Claude Desktop Integration

The server runs via WSL from Claude Desktop. Config at `%APPDATA%\Claude\claude_desktop_config.json` must use the correct WSL distribution name (check with `wsl -l -v`) and set `"WSL_UTF8": "1"` in `env` to prevent encoding corruption on the Windows/WSL stdout pipe.

Logs for debugging connection issues: `%APPDATA%\Claude\logs\mcp.log` and `mcp-server-mcd-mcp-db.log`.
