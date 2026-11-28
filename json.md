# `json`: structured data persistence

**Purpose:** convert Python dicts/lists to JSON text and back. This is how the app survives restarts.

## Key API
| Name | What it does |
|---|---|
| `json.dumps(obj, indent=2, ensure_ascii=False)` | Python object to JSON string |
| `json.loads(text)` | JSON string to Python object |
| `json.JSONDecodeError` | Raised when the file is not valid JSON |

## Used in this project
`save_store` builds a payload dict and writes it atomically:

```python
payload = {
    "schema": 1,
    "settings": {"ignore_case": False, "ignore_space": False},
    "next_id": 41,
    "records": [asdict(r) for r in store.records],
}
tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
tmp.replace(DATA_FILE)     # atomic swap, never a half-written file
```

`load_store` handles the three failure modes from the problem brief:
- **Missing file:** `DATA_FILE.exists()` is false, so a fresh template is created.
- **Corrupt JSON:** `JSONDecodeError` is caught, the bad file is renamed to `records.corrupt-*.json`, and a clean store starts.
- **Wrong structure or bad rows:** a schema check, then malformed rows are skipped individually.

## Gotchas
- `ensure_ascii=False` keeps characters like é and ☕ readable in the file.
- JSON has no dataclass support, so convert with `dataclasses.asdict` first.
- Only basic types are serialisable (dict, list, str, int, float, bool, None).
