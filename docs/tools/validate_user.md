# validate_user

Validates that a user exists in the MCD workspace and returns their metakeeperId.

## Parameters

| Parameter | Type | Required | Description |
|---|---|---|---|
| `userId` | string | yes | The user ID to validate |
| `branchName` | string | yes | The branch name the user is working on |

## Returns

- `OK: metakeeperId=<value>` on success
- `ERROR: ...` if no matching workspace found or on database error

## Rules

- This tool must be called **first** in every session before any other table creation tool.
- The returned `metakeeperId` and the `userId` must be passed to subsequent tools (`create_table`, `add_column`, `save_term_translation`, `update_column`).
- Queries the `scdpworkspace` table filtered by `tenantcode` and `sys_tenantcode` from `TENANT_CD` env var.
- Only returns workspaces with `deleteflag = 0`.

## Example

```
validate_user(userId="harold.s", branchName="develop")
→ OK: metakeeperId=abc-123-def
```
