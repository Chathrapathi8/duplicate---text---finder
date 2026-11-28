# `csv`: reading and writing comma-separated files

**Purpose:** parse and produce CSV correctly (quotes, commas inside fields, newlines).

## Key API
| Name | What it does |
|---|---|
| `csv.DictReader(fh)` | Reads rows as dicts keyed by the header row |
| `csv.reader(fh)` | Reads rows as plain lists |
| `csv.writer(fh)` | Writes rows from lists |
| `csv.Error` | Exception raised on malformed CSV |

## Used in this project
1. **Bulk import** (`action_import_csv`): `DictReader` reads the `text` and optional `category` columns. Each row is validated and failures are logged by row number.
2. **Export** (`action_export`): `csv.writer` writes `duplicates-<timestamp>.csv` with columns `group, id, text, category, keep_or_remove`.

```python
with path.open(newline="", encoding="utf-8-sig") as fh:
    reader = csv.DictReader(fh)
    for rownum, row in enumerate(reader, start=2):   # row 1 is the header
        text = row.get("text")
```

## Gotchas
- Always open with `newline=""` so embedded newlines and Windows line endings are handled.
- `encoding="utf-8-sig"` strips the BOM that Excel adds, which otherwise corrupts the first header name.
- `DictReader` gives `None` for missing cells, so validate before using values.
- Catch `csv.Error` as well as `OSError`.
