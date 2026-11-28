# Duplicate Text Finder: Library Documentation

Every module imported by `duplicate_finder.py` is part of the Python standard library, so the project needs no `pip install`.

| Module | Doc | Role in the project |
|---|---|---|
| `csv` | [csv.md](csv.md) | Bulk import of legacy data, CSV report export |
| `json` | [json.md](json.md) | Saving and loading all records (`data/records.json`) |
| `os` | [os.md](os.md) | Environment checks (e.g. `NO_COLOR`) |
| `re` | [re.md](re.md) | Validating categories, stripping control characters |
| `sys` | [sys.md](sys.md) | Version check, terminal detection, exit codes |
| `collections` | [collections.md](collections.md) | `Counter`, `defaultdict` for grouping duplicates |
| `dataclasses` | [dataclasses.md](dataclasses.md) | `Record` and `Store` data models |
| `datetime` | [datetime.md](datetime.md) | Timestamps on records and reports |
| `pathlib` | [pathlib.md](pathlib.md) | File paths for data, reports, imports |

Official reference: https://docs.python.org/3/library/
