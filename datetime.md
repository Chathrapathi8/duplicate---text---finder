# `datetime`: dates and times

**Purpose:** timestamps for records, reports and log files.

## Key API
| Name | What it does |
|---|---|
| `datetime.now()` | Current local date and time |
| `.isoformat(timespec="seconds")` | `2026-11-26T14:05:09` (sortable, unambiguous) |
| `.strftime(fmt)` | Custom text format, e.g. `"%Y%m%d-%H%M%S"` |

## Used in this project
```python
added = datetime.now().isoformat(timespec="seconds")       # when a record was created
stamp = datetime.now().strftime("%Y%m%d-%H%M%S")           # unique report filenames
backup = f"records.corrupt-{datetime.now():%Y%m%d-%H%M%S}.json"
```
The `added[:10]` slice in the entry table shows just the date.

## Gotchas
- `now()` is local and timezone-naive. For multi-timezone data use `datetime.now(timezone.utc)`.
- ISO strings sort correctly as text, which is why they are stored in JSON.
- `strftime` codes are case sensitive (`%m` is month, `%M` is minutes).
