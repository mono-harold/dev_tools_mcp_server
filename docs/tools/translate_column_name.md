# translate_column_name

Looks up the physical column name for a logical name in the `scdptermdictionary`.

## Parameters

| Parameter | Type | Required | Description |
|---|---|---|---|
| `logicalName` | string | yes | The logical (e.g. Japanese) column name to translate |

## Returns

- `OK: physicalName=<value>` if a translation exists
- `NOT_FOUND` if no translation exists — Claude should suggest an English name and use `save_term_translation` to persist it
- `ERROR: ...` on database error

## Rules

- Call this tool for each column's logical name **before** calling `add_column`.
- If the result is `NOT_FOUND`, suggest a physical name to the user, get approval, then call `save_term_translation` to save it before proceeding with `add_column`.
- Searches within the current `TENANT_CD` only.

## Example

```
translate_column_name(logicalName="注文番号")
→ OK: physicalName=ORDER_NUMBER
```
