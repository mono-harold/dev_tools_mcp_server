# finalize_table

Finalizes table creation by verifying that at least one primary key column exists.

## Parameters

| Parameter | Type | Required | Description |
|---|---|---|---|
| `tableId` | string | yes | Table ID from `create_table` |

## Returns

- `OK: Table '<name>' finalized with N column(s). PK columns: ...` on success
- `ERROR: ...` if table not found, no PK columns exist, or on database error

## Rules

- This tool must be called **after all columns have been added** and before considering the table creation complete.
- The table **must have at least one column with `stereotype='pk'`**. If not, this tool returns an error and the user must add PK columns before retrying.
- This is a validation-only tool — it does not modify any data.

## Example

```
finalize_table(tableId="aaaa-bbbb-cccc-dddd")
→ OK: Table 'CUSTOMER_ORDER' finalized with 3 column(s). PK columns: 注文番号 (ORDER_NUMBER)
```
