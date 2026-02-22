# get_db_table_definition

Queries the MCD PaaS REST API for database table definitions. This is the original tool from `mcd_mcp_db.py` that uses HTTP/REST (not direct PostgreSQL).

## Parameters

| Parameter | Type | Required | Description |
|---|---|---|---|
| `categoryName` | string | yes | Category name to filter by (can be empty string) |
| `tableName` | string | yes | Table name to filter by |

## Returns

- Formatted table definition entries including category, logical name, physical name, and audit timestamps
- `"Unable to fetch database table definition."` on failure

## Rules

- This tool uses the MCD PaaS REST API (HTTP), not direct database access.
- Authentication is automatic — the tool logs in on first call and re-authenticates once on failure.
- Requires `MCD_PAAS_API_BASE` and login credentials in `.env`.
- This tool is separate from the PostgreSQL-based tools in `mcd_mcp_table_create.py`.
