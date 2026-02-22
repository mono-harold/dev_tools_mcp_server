# get_column_info

Lists all columns for a given table, displaying each column's ID and properties.

## Parameters

| Parameter | Type | Required | Description |
|---|---|---|---|
| `tableId` | string | yes | Table ID from `create_table` or `get_table_info` |

## Returns

- `OK: Table '<name>' (<logicalName>) — N column(s)` followed by details for each column: `columnId`, `logicalName`, `physicalName`, `type`, `length`, `nullable`, `sortKey`, `stereotype`
- `ERROR: ...` if table not found or on database error

## Rules

- Use this tool when the `columnId` is not known and the user provides a column logical or physical name — match it from the returned list.
- If the `tableId` is not known either, first call `get_table_info` to look it up by table name.
- Columns are sorted by `sortKey` then `dbcolumnname`.

## Example

```
get_column_info(tableId="aaaa-bbbb-cccc-dddd")
→ OK: Table 'CUSTOMER_ORDER' (顧客注文) — 3 column(s)

columnId: 1111-2222-3333-4444
  logicalName: 注文番号
  physicalName: ORDER_NUMBER
  type: VARCHAR  length: 36
  nullable: 0  sortKey: 1  stereotype: pk
---
columnId: 5555-6666-7777-8888
  logicalName: 注文日
  physicalName: ORDER_DATE
  type: DATE  length:
  nullable: 0  sortKey: 2  stereotype:
```
