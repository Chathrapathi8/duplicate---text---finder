# `collections`: specialised container types

**Purpose:** containers that make counting and grouping simple and fast.

## Key API
| Name | What it does |
|---|---|
| `Counter(iterable)` | Dict that counts occurrences; missing keys count as 0 |
| `defaultdict(list)` | Dict that auto-creates an empty list for new keys |

## Used in this project
**`defaultdict`** is the heart of the duplicate engine: bucket every entry under its normalised key, then any bucket with more than one item is a duplicate group. This is O(n).

```python
buckets = defaultdict(list)
for ident, text in items:
    buckets[make_key(text, ignore_case, ignore_space)].append((ident, text))
groups = [(k, v) for k, v in buckets.items() if len(v) > 1]
```

**`Counter`** builds the per-category totals for the summary table:
```python
cat_total = Counter(r.category for r in recs)
cat_dups  = Counter()
cat_dups[r.category] += 1      # no KeyError for new keys
```

## Gotchas
- Reading a missing key from a `defaultdict` creates it. Use `in` to test without side effects.
- `Counter` values can be zero or negative, so it is not a strict "set of positives".
