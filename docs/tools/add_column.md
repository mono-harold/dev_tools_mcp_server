# add_column

Adds a column definition to an existing table in `scdpdbtablecolumndefinition`.

## Parameters

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `userId` | string | yes | — | User ID from `validate_user` — written to `createdby` and `updatedby` |
| `tableId` | string | yes | — | Table ID from `create_table` or `get_table_info` |
| `columnLogicalName` | string | yes | — | Logical/display name for the column |
| `columnName` | string | yes | — | Physical column name |
| `columnType` | string | no | `""` | DB column type. Must be in `ALLOWED_COLUMN_TYPES` if provided |
| `columnLength` | string | no | `""` | Column length (e.g. `"256"`) |
| `nullableFlag` | int | no | `0` | `1` if nullable, `0` if not |
| `sortKey` | int | no | `0` | Sort order key |
| `stereotype` | string | no | `""` | Column stereotype. Use `'pk'` for primary key columns |

## Returns

- `OK: columnId=<uuid>` on success
- `ERROR: ...` on validation failure, duplicate, or database error

## Rules

- **Prerequisite**: The table must already exist (`create_table` or `get_table_info` to obtain `tableId`).
- The `columnName` is automatically transformed according to the `NAMING_CONVENTION` env var.
- The `columnName` must be alphanumeric (letters, digits, and underscores) and must not start with a number.
- The `columnType` is validated against the `ALLOWED_COLUMN_TYPES` env var and normalized to uppercase. An empty string is allowed (skips validation).
- The `cid` column is always set to the fixed value `'DbTableColumnDefinition'` (not a UUID).
- Duplicate column names (physical or logical) within the same table are rejected.
- **Every table must have at least one column with `stereotype='pk'`** before `finalize_table` will succeed.
- Audit fields `createdby` and `updatedby` are set to `userId`.

## Example

```
add_column(
    userId="harold.s",
    tableId="aaaa-bbbb-cccc-dddd",
    columnLogicalName="注文番号",
    columnName="ORDER_NUMBER",
    columnType="VARCHAR",
    columnLength="36",
    nullableFlag=0,
    sortKey=1,
    stereotype="pk"
)
→ OK: columnId=1111-2222-3333-4444
```
