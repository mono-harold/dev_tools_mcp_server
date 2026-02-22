# get_table_info

Looks up a table definition by physical or logical name, searching both working (uncommitted) and committed data.

## Parameters

| Parameter | Type | Required | Description |
|---|---|---|---|
| `userId` | string | yes | User ID — used to filter working (uncommitted) data in the user's workspace |
| `tableName` | string | yes | Physical name (`dbtablename`) or logical name (`dbtablelogicalname`) to search for |

## Returns

- `OK: Found N match(es)` followed by details for each match including `tableId`, `dbtablename`, `dbtablelogicalname`, `categoryname`, `note`, `branchname`, and `datasource`
- `ERROR: ...` if no matches found or on database error

## Data Sources

- **working (not committed)**: Data joined via `scdpworkspace` — this is the user's in-progress work that has not been committed yet.
- **committed**: Data joined via `scdpmetabranch` — this is data that has already been committed to the branch.

## Rules

- Use this tool to find a `tableId` when only the table name is known.
- The same table may appear in both working and committed results with different `tableId` values — always clarify with the user which one to operate on.
- This tool is a prerequisite for `get_column_info`, `update_column`, `preview_cancel_table`, and `cancel_table_creation` when the `tableId` is not already known.

## Example

```
get_table_info(userId="harold.s", tableName="COMMODITY")
→ OK: Found 2 match(es)

tableId: aaaa-1111
  dbtablename: COMMODITY
  dbtablelogicalname: 商品
  branchname: develop
  datasource: working (not committed)
---
tableId: bbbb-2222
  dbtablename: COMMODITY
  dbtablelogicalname: 商品
  branchname: develop
  datasource: committed
```
