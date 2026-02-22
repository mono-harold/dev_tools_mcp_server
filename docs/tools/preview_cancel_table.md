# preview_cancel_table

Previews the details of a table that is about to be deleted. This tool must always be called before `cancel_table_creation`.

## Parameters

| Parameter | Type | Required | Description |
|---|---|---|---|
| `tableId` | string | yes | Table ID from `create_table` or `get_table_info` |

## Returns

- Confirmation details: physical name, logical name, category, branch, column count, and tableId
- `ERROR: ...` if table not found or on database error

## Rules

- **This tool must ALWAYS be called before `cancel_table_creation`.**
- After calling this tool, Claude **must present the returned information to the user** showing:
  - Physical name
  - Logical name
  - Branch
- Claude must then **wait for explicit user confirmation** before proceeding with `cancel_table_creation`.
- Never skip this step — deletions are irreversible.

## Example

```
preview_cancel_table(tableId="aaaa-bbbb-cccc-dddd")
→ CONFIRM DELETION — Show this to the user before calling cancel_table_creation:
    Physical name: CUSTOMER_ORDER
    Logical name: 顧客注文
    Category: order_management
    Branch: develop
    Columns to delete: 3
    tableId: aaaa-bbbb-cccc-dddd
```
