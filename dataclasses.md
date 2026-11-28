# `dataclasses`: boilerplate-free data models

**Purpose:** declare classes that mostly hold data. `__init__`, `__repr__` and `__eq__` are generated automatically.

## Key API
| Name | What it does |
|---|---|
| `@dataclass` | Class decorator that builds the methods |
| `field(default_factory=...)` | Safe default for mutable or computed values |
| `asdict(obj)` | Convert a dataclass to a plain dict (JSON-ready) |

## Used in this project
```python
@dataclass
class Record:
    id: int
    text: str
    category: str = "General"
    added: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))
    source: str = "manual"

@dataclass
class Store:
    records: list[Record] = field(default_factory=list)
    ignore_case: bool = False
    ignore_space: bool = False
    next_id: int = 1
```
`asdict(r)` turns each `Record` into a dict for `json.dumps`.

## Gotchas
- Never write `records: list = []`. Use `field(default_factory=list)` so each instance gets its own list.
- Fields with defaults must come after fields without.
- Type hints are not enforced at runtime. The app's validators do that job.
