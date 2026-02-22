# update_column

Updates an existing column definition. Only the fields explicitly provided are changed; omitted fields keep their current values.

## Parameters

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `userId` | string | yes | — | User ID from `validate_user` — written to `updatedby` |
| `tableId` | string | yes | — | Table ID that owns this column |
| `columnId` | string | yes | — | Column ID to update (from `get_column_info` or `add_column`) |
| `columnLogicalName` | string | no | null | New logical name |
| `columnName` | string | no | null | New physical column name |
| `columnType` | string | no | null | New column type (validated against `ALLOWED_COLUMN_TYPES`) |
| `columnLength` | string | no | null | New column length |
| `nullableFlag` | int | no | null | New nullable flag (`0` or `1`) |
| `sortKey` | int | no | null | New sort key |
| `stereotype` | string | no | null | New stereotype (e.g. `'pk'`) |

## Returns

- `OK: Updated columnId=<id> (N row(s) affected)` on success
- `ERROR: ...` on validation failure, column not found, or database error

## Automatic Audit Fields

The following fields are updated automatically on every call — do not set them manually:

- `updatedate` — current date (`YYYYMMDD`)
- `updatetime` — current time (`HHMMSSmmm`)
- `updatedby` — set to the `userId` parameter
- `updatecount` — incremented by 1

## Rules

- **Prerequisite**: `tableId` and `columnId` must be known. If not:
  - `tableId` unknown → call `get_table_info` first with the table logical or physical name.
  - `columnId` unknown → ask the user for the column logical or physical name, then call `get_column_info` to list columns and find the `columnId`.
- The `columnName` (if provided) is transformed according to the `NAMING_CONVENTION` env var.
- The `columnName` must be alphanumeric (letters, digits, and underscores) and must not start with a number.
- The `columnType` (if provided) is validated against `ALLOWED_COLUMN_TYPES` and normalized to uppercase.
- At least one field must be provided to update (excluding audit fields).

## Example

```
update_column(
    userId="harold.s",
    tableId="aaaa-bbbb-cccc-dddd",
    columnId="1111-2222-3333-4444",
    columnType="VARCHAR",
    columnLength="100"
)
→ OK: Updated columnId=1111-2222-3333-4444 (1 row(s) affected)
```
