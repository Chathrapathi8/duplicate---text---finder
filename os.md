# `os`: operating-system interface

**Purpose:** access environment variables and OS-level information.

## Key API
| Name | What it does |
|---|---|
| `os.environ.get(name)` | Read an environment variable (returns `None` if unset) |
| `os.path` | Legacy path helpers (this project uses `pathlib` instead) |
| `os.makedirs(path, exist_ok=True)` | Create directories (project uses `Path.mkdir`) |

## Used in this project
```python
USE_COLOR = sys.stdout.isatty() and os.environ.get("NO_COLOR") is None
```
ANSI colours are turned off if output is piped to a file, or if the user sets the community-standard `NO_COLOR` variable. This keeps logs and screenshots free of escape codes.

## Gotchas
- `os.environ["X"]` raises `KeyError` if missing. Use `.get()`.
- Prefer `pathlib` for new path code; `os.path` is mostly for older code.
- Environment variables are always strings.
