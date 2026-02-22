# create_table

Creates a new database table definition in `scdpdbtabledefinition`.

## Parameters

| Parameter | Type | Required | Description |
|---|---|---|---|
| `userId` | string | yes | User ID from `validate_user` — written to `createdby` and `updatedby` |
| `metakeeperId` | string | yes | Metakeeper ID from `validate_user` |
| `tableName` | string | yes | Physical table name (e.g. `customer_order`) |
| `tableLogicalName` | string | yes | Logical/display name for the table |
| `categoryName` | string | yes | Category to group the table under |

## Returns

- `OK: tableId=<uuid>` on success
- `ERROR: ...` if a duplicate name/logical name exists or on database error

## Rules

- **Prerequisite**: `validate_user` must be called first to obtain `userId` and `metakeeperId`.
- The `tableName` is automatically transformed according to the `NAMING_CONVENTION` env var (`UPPER_SNAKE` by default).
- The `tableName` must be alphanumeric (letters, digits, and underscores) and must not start with a number.
- Uniqueness is enforced: no two active tables (within the same `sys_tenantcode`) may share the same `dbtablename` or `dbtablelogicalname`.
- The `cid` column is always set to the fixed value `'DbTableDefinition'` (not a UUID).
- Audit fields `createdby` and `updatedby` are set to `userId`, not `metakeeperId`.
- After creating the table, columns must be added with `add_column`, and at least one PK column (stereotype `'pk'`) is required before calling `finalize_table`.

## Example

```
create_table(
    userId="harold.s",
    metakeeperId="abc-123-def",
    tableName="customer_order",
    tableLogicalName="顧客注文",
    categoryName="order_management"
)
→ OK: tableId=aaaa-bbbb-cccc-dddd
```
