# `re`: regular expressions

**Purpose:** pattern-based validation and cleaning of text input.

## Key API
| Name | What it does |
|---|---|
| `re.compile(pattern)` | Pre-compile a pattern for reuse (faster, tidier) |
| `pattern.match(s)` | Match at the start of the string |
| `pattern.sub(repl, s)` | Replace every match |

## Used in this project
```python
CATEGORY_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 _-]*$")
CONTROL_RE  = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")
```
- **`CATEGORY_RE`**: a category must start with a letter or digit, followed by letters, digits, spaces, `_` or `-`. So `Bad@cat` is rejected.
- **`CONTROL_RE`**: strips invisible control characters from text (keeping tab and newline) before validation, so hidden characters cannot create fake "different" entries.

```python
cleaned = CONTROL_RE.sub("", raw)
if not CATEGORY_RE.match(category): ...
```

## Gotchas
- Use raw strings (`r"..."`) so backslashes are not interpreted by Python first.
- `match` anchors only at the start, so use `^...$` for full-string validation.
- Compile patterns once at module level, not inside loops.
