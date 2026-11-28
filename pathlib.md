# `pathlib`: object-oriented file paths

**Purpose:** build and use file paths in a cross-platform way (Windows, macOS, Linux).

## Key API
| Name | What it does |
|---|---|
| `Path(__file__).resolve().parent` | Folder containing the script |
| `base / "data" / "x.json"` | Join path parts with `/` |
| `.exists()`, `.mkdir(exist_ok=True)` | Check and create |
| `.read_text()`, `.write_text()` | Quick file I/O |
| `.open()` | Same as built-in `open()` |
| `.replace(target)` | Atomic rename (used for safe saves) |
| `.expanduser()` | Expand `~` to the home directory |

## Used in this project
```python
BASE_DIR  = Path(__file__).resolve().parent
DATA_FILE = BASE_DIR / "data" / "records.json"
REPORT_DIR = BASE_DIR / "reports"

DATA_DIR.mkdir(exist_ok=True)
tmp = DATA_FILE.with_suffix(".tmp")
tmp.write_text(json_text, encoding="utf-8")
tmp.replace(DATA_FILE)                       # atomic save

path = Path(user_input.strip('"\'')).expanduser()   # user-supplied CSV/TXT path
```
Anchoring paths to the script's folder means the app finds its data no matter which directory you launch it from.

## Gotchas
- Always pass `encoding="utf-8"` to `read_text`/`write_text`, because the default varies by OS.
- `mkdir(exist_ok=True)` avoids errors when the folder exists. Add `parents=True` for nested folders.
- `Path` objects are not strings. Wrap in `str()` for APIs that need text.
