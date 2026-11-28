# `sys`: interpreter and runtime information

**Purpose:** inspect and control the Python runtime.

## Key API
| Name | What it does |
|---|---|
| `sys.version_info` | Tuple-like Python version, e.g. `(3, 12, 1)` |
| `sys.stdout.isatty()` | True when output goes to a real terminal |
| `sys.exit(code)` | Terminate with an exit status (0 = success) |
| `sys.argv` | Command-line arguments |

## Used in this project
```python
if sys.version_info < (3, 10):          # fail early with a clear message
    print("Python 3.10+ is required."); return 1

USE_COLOR = sys.stdout.isatty() and ...  # colour only on terminals

if __name__ == "__main__":
    sys.exit(main())                     # pass main()'s return code to the shell
```

## Gotchas
- Compare `version_info` as a tuple (`< (3, 10)`), never as a string.
- `sys.exit()` raises `SystemExit`, which can be caught. It does not kill the process instantly.
- `isatty()` is false inside many IDE consoles, so colours may appear off there.
