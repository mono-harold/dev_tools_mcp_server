# cancel_table_creation

Deletes a table and all its columns permanently.

## Parameters

| Parameter | Type | Required | Description |
|---|---|---|---|
| `tableId` | string | yes | Table ID to delete (from `create_table` or `get_table_info`) |

## Returns

- `OK: Deleted N table(s) and N column(s)` on success
- `ERROR: ...` on database error

## Rules

- **NEVER call this tool without first calling `preview_cancel_table` and getting explicit user confirmation.**
- The deletion flow is:
  1. `get_table_info` (if `tableId` is unknown) — find the table
  2. `preview_cancel_table(tableId)` — show physical name, logical name, and branch to the user
  3. **User explicitly confirms** — only then proceed
  4. `cancel_table_creation(tableId)` — perform the deletion
- This performs a hard `DELETE` (not a soft delete) — it removes rows from both `scdpdbtablecolumndefinition` and `scdpdbtabledefinition` within a single transaction.
- This action is **irreversible**.

## Example

```
cancel_table_creation(tableId="aaaa-bbbb-cccc-dddd")
→ OK: Deleted 1 table(s) and 3 column(s)
```
