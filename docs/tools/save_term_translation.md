# save_term_translation

Saves a new term translation (logical name to physical name) in the `scdptermdictionary`.

## Parameters

| Parameter | Type | Required | Description |
|---|---|---|---|
| `userId` | string | yes | User ID from `validate_user` — written to `createdby` and `updatedby` |
| `keyword` | string | yes | The logical/Japanese keyword |
| `physicalkeyword` | string | yes | The physical/English translation |

## Returns

- `OK: Saved translation '<keyword>' → '<physicalkeyword>'` on success
- `ERROR: ...` if the keyword already exists or on database error

## Rules

- Only call this tool when `translate_column_name` returns `NOT_FOUND`.
- The `physicalkeyword` is automatically transformed according to the `NAMING_CONVENTION` env var (`UPPER_SNAKE` by default).
- The `physicalkeyword` must be alphanumeric (letters, digits, and underscores) and must not start with a number.
- Duplicate keywords within the same `TENANT_CD` are rejected.
- Audit fields `createdby` and `updatedby` are set to `userId`.

## Example

```
save_term_translation(
    userId="harold.s",
    keyword="注文日",
    physicalkeyword="order_date"
)
→ OK: Saved translation '注文日' → 'ORDER_DATE'
```
