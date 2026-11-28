#!/usr/bin/env python3
"""
Duplicate Text Finder  -  Python for Good, Project #106
=======================================================
A menu-driven terminal app that compares text entries and flags exact
duplicates in a list or file. Zero dependencies (Python 3.10+ stdlib only).

Run:  python duplicate_finder.py
Data: ./data/records.json   Reports: ./reports/

Features
  Must-have : menu UI, defensive validation, duplicate engine, JSON
              persistence (with corruption recovery), search/filter, summary
  Stretch   : Markdown/TXT/CSV export, threshold warnings, bulk CSV import
              with row-by-row error log, ANSI-formatted UI
"""
from __future__ import annotations

import csv
import json
import os
import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, asdict, field
from datetime import datetime
from pathlib import Path

# --------------------------------------------------------------------------
# Configuration
# --------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
REPORT_DIR = BASE_DIR / "reports"
DATA_FILE = DATA_DIR / "records.json"
ERROR_LOG = DATA_DIR / "import_errors.log"

SCHEMA_VERSION = 1
MAX_TEXT_LEN = 200
MAX_CATEGORY_LEN = 20
PAGE_SIZE = 10
CATEGORY_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 _-]*$")
CONTROL_RE = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")

# Warning thresholds
DUP_RATE_WARN = 0.25      # >25% of entries are redundant copies
GROUP_SIZE_CRITICAL = 3   # one text repeated 3+ times
NEAR_LIMIT = 0.9          # text length within 90% of the max

USE_COLOR = sys.stdout.isatty() and os.environ.get("NO_COLOR") is None


def c(text: str, code: str) -> str:
    return f"\033[{code}m{text}\033[0m" if USE_COLOR else text


def bold(t): return c(t, "1")
def red(t): return c(t, "31")
def green(t): return c(t, "32")
def yellow(t): return c(t, "33")
def cyan(t): return c(t, "36")
def dim(t): return c(t, "2")


# --------------------------------------------------------------------------
# Data model
# --------------------------------------------------------------------------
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
    ignore_case: bool = False      # False = strictly exact matching
    ignore_space: bool = False     # True = trim + collapse whitespace
    next_id: int = 1


# --------------------------------------------------------------------------
# Validation  (pure functions return (value, error) so they are reusable
# by both interactive prompts and bulk import)
# --------------------------------------------------------------------------
def validate_text(raw: str | None) -> tuple[str | None, str | None]:
    if raw is None:
        return None, "missing text"
    cleaned = CONTROL_RE.sub("", raw)
    if not cleaned.strip():
        return None, "text is blank"
    if len(cleaned) > MAX_TEXT_LEN:
        return None, f"text is {len(cleaned)} chars (max {MAX_TEXT_LEN})"
    return cleaned, None


def validate_category(raw: str | None) -> tuple[str | None, str | None]:
    raw = (raw or "").strip()
    if not raw:
        return "General", None
    if len(raw) > MAX_CATEGORY_LEN:
        return None, f"category longer than {MAX_CATEGORY_LEN} chars"
    if not CATEGORY_RE.match(raw):
        return None, "category may only use letters, digits, space, _ and -"
    return raw, None


def ask(prompt: str, validator=None, allow_empty: bool = False, default: str | None = None):
    """Central input wrapper: loops until the value is valid. Never crashes."""
    while True:
        try:
            raw = input(prompt)
        except (EOFError, KeyboardInterrupt):
            print()
            raise
        if raw.strip() == "" and default is not None:
            raw = default
        if raw.strip() == "" and allow_empty:
            return ""
        if validator is None:
            if raw.strip():
                return raw.strip()
            print(red("  ! Input cannot be blank."))
            continue
        value, err = validator(raw)
        if err is None:
            return value
        print(red(f"  ! {err}. Please try again."))


def ask_int(prompt: str, lo: int, hi: int) -> int:
    def v(raw):
        try:
            n = int(raw.strip())
        except ValueError:
            return None, "please enter a whole number"
        if not lo <= n <= hi:
            return None, f"number must be between {lo} and {hi}"
        return n, None
    return ask(prompt, v)


def ask_yes_no(prompt: str, default: bool = False) -> bool:
    suffix = " [Y/n]: " if default else " [y/N]: "
    def v(raw):
        r = raw.strip().lower()
        if r in ("y", "yes"): return True, None
        if r in ("n", "no"): return False, None
        return None, "answer y or n"
    return ask(prompt + suffix, v, default="y" if default else "n")


# --------------------------------------------------------------------------
# Persistence (JSON) with corruption recovery
# --------------------------------------------------------------------------
def save_store(store: Store) -> None:
    DATA_DIR.mkdir(exist_ok=True)
    payload = {
        "schema": SCHEMA_VERSION,
        "settings": {"ignore_case": store.ignore_case, "ignore_space": store.ignore_space},
        "next_id": store.next_id,
        "records": [asdict(r) for r in store.records],
    }
    tmp = DATA_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(DATA_FILE)  # atomic swap: never leaves a half-written file


def load_store() -> Store:
    DATA_DIR.mkdir(exist_ok=True)
    if not DATA_FILE.exists():
        store = Store()
        save_store(store)
        return store
    try:
        payload = json.loads(DATA_FILE.read_text(encoding="utf-8"))
        if not isinstance(payload, dict) or not isinstance(payload.get("records"), list):
            raise ValueError("unexpected structure")
        store = Store(
            ignore_case=bool(payload.get("settings", {}).get("ignore_case", False)),
            ignore_space=bool(payload.get("settings", {}).get("ignore_space", False)),
        )
        for item in payload["records"]:
            text, e1 = validate_text(str(item.get("text", "")))
            cat, e2 = validate_category(str(item.get("category", "")))
            if e1 or e2 or not isinstance(item.get("id"), int):
                continue  # skip malformed individual rows, keep the rest
            store.records.append(Record(item["id"], text, cat,
                                        str(item.get("added", "")), str(item.get("source", "manual"))))
        highest = max((r.id for r in store.records), default=0)
        store.next_id = max(int(payload.get("next_id", 1)), highest + 1)
        return store
    except (json.JSONDecodeError, ValueError, OSError, TypeError) as exc:
        backup = DATA_FILE.with_name(f"records.corrupt-{datetime.now():%Y%m%d-%H%M%S}.json")
        try:
            DATA_FILE.replace(backup)
        except OSError:
            pass
        print(yellow(f"! Data file was unreadable ({exc}). Backed up to {backup.name}; starting fresh."))
        store = Store()
        save_store(store)
        return store


# --------------------------------------------------------------------------
# Core engine: duplicate detection
# --------------------------------------------------------------------------
def make_key(text: str, ignore_case: bool, ignore_space: bool) -> str:
    key = text
    if ignore_space:
        key = " ".join(key.split())
    if ignore_case:
        key = key.casefold()
    return key


def find_duplicate_groups(items: list[tuple[int, str]], ignore_case=False, ignore_space=False):
    """items = [(id_or_line_no, text)]. Returns list of (key, [(id, text), ...])
    for every key that appears more than once, biggest groups first. O(n)."""
    buckets: dict[str, list[tuple[int, str]]] = defaultdict(list)
    for ident, text in items:
        buckets[make_key(text, ignore_case, ignore_space)].append((ident, text))
    groups = [(k, v) for k, v in buckets.items() if len(v) > 1]
    groups.sort(key=lambda g: (-len(g[1]), g[1][0][0]))
    return groups


def store_groups(store: Store):
    return find_duplicate_groups([(r.id, r.text) for r in store.records],
                                 store.ignore_case, store.ignore_space)


def compare_two(a: str, b: str, ignore_case: bool, ignore_space: bool) -> bool:
    return make_key(a, ignore_case, ignore_space) == make_key(b, ignore_case, ignore_space)


def match_mode_label(store: Store) -> str:
    if not store.ignore_case and not store.ignore_space:
        return "exact (case & whitespace sensitive)"
    parts = []
    if store.ignore_case: parts.append("ignore case")
    if store.ignore_space: parts.append("ignore extra whitespace")
    return "relaxed (" + ", ".join(parts) + ")"


# --------------------------------------------------------------------------
# Presentation helpers
# --------------------------------------------------------------------------
def clip(s: str, width: int) -> str:
    s = s.replace("\n", " ")
    return s if len(s) <= width else s[: width - 1] + "…"


def banner() -> None:
    line = "═" * 58
    print(cyan(line))
    print(cyan("║") + bold("        DUPLICATE TEXT FINDER".ljust(56)) + cyan("║"))
    print(cyan("║") + dim("   Compare entries · Flag exact duplicates · Clean up").ljust(56 + (8 if USE_COLOR else 0)) + cyan("║"))
    print(cyan(line))


def table(rows: list[list[str]], headers: list[str], widths: list[int]) -> None:
    sep = "+" + "+".join("-" * (w + 2) for w in widths) + "+"
    def fmt(cells):
        return "| " + " | ".join(clip(str(x), w).ljust(w) for x, w in zip(cells, widths)) + " |"
    print(sep); print(bold(fmt(headers))); print(sep)
    for r in rows:
        print(fmt(r))
    print(sep)


def paginate(rows: list[list[str]], headers: list[str], widths: list[int], title: str) -> None:
    if not rows:
        print(yellow("  No records to show."))
        return
    pages = (len(rows) + PAGE_SIZE - 1) // PAGE_SIZE
    for p in range(pages):
        print(bold(f"\n{title}  (page {p + 1}/{pages}, {len(rows)} total)"))
        table(rows[p * PAGE_SIZE:(p + 1) * PAGE_SIZE], headers, widths)
        if p < pages - 1:
            try:
                if input(dim("  Enter = next page, q = stop: ")).strip().lower() == "q":
                    break
            except (EOFError, KeyboardInterrupt):
                print(); break


def record_rows(store: Store, records: list[Record]) -> list[list[str]]:
    dup_ids = {i for _, g in store_groups(store) for i, _ in g}
    return [[str(r.id), r.text, r.category, r.added[:10], "DUP" if r.id in dup_ids else ""] for r in records]


REC_HEADERS = ["ID", "Text", "Category", "Added", "Flag"]
REC_WIDTHS = [4, 46, 14, 10, 4]


# --------------------------------------------------------------------------
# Summary + warnings
# --------------------------------------------------------------------------
def compute_summary(store: Store) -> dict:
    recs = store.records
    total = len(recs)
    groups = store_groups(store)
    redundant = sum(len(g) - 1 for _, g in groups)
    in_groups = sum(len(g) for _, g in groups)
    lengths = [len(r.text) for r in recs]
    cat_total = Counter(r.category for r in recs)
    cat_dups = Counter()
    for _, g in groups:
        ids = {i for i, _ in g}
        for r in recs:
            if r.id in ids:
                cat_dups[r.category] += 1
    return {
        "generated": datetime.now().isoformat(timespec="seconds"),
        "mode": match_mode_label(store),
        "total": total,
        "unique": total - redundant,
        "groups": len(groups),
        "in_groups": in_groups,
        "redundant": redundant,
        "dup_rate": (redundant / total) if total else 0.0,
        "avg_len": (sum(lengths) / total) if total else 0.0,
        "min_len": min(lengths, default=0),
        "max_len": max(lengths, default=0),
        "largest": max((len(g) for _, g in groups), default=0),
        "top": [(g[0][1], len(g)) for _, g in groups[:5]],
        "categories": [(k, cat_total[k], cat_dups[k]) for k in sorted(cat_total)],
        "warnings": compute_warnings(store, groups, redundant),
    }


def compute_warnings(store: Store, groups, redundant: int) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    total = len(store.records)
    if total and redundant / total > DUP_RATE_WARN:
        out.append(("WARNING", f"High duplicate rate: {redundant / total:.0%} of entries are redundant copies."))
    for _, g in groups:
        if len(g) >= GROUP_SIZE_CRITICAL:
            out.append(("CRITICAL", f"'{clip(g[0][1], 40)}' appears {len(g)} times (IDs {', '.join(str(i) for i, _ in g)})."))
    near = [r.id for r in store.records if len(r.text) >= MAX_TEXT_LEN * NEAR_LIMIT]
    if near:
        out.append(("WARNING", f"{len(near)} entr{'y is' if len(near) == 1 else 'ies are'} near the {MAX_TEXT_LEN}-char limit (IDs {', '.join(map(str, near[:8]))})."))
    ws = [r.id for r in store.records if r.text != r.text.strip() or "  " in r.text]
    if ws and not store.ignore_space:
        out.append(("INFO", f"{len(ws)} entries contain stray whitespace; enable relaxed matching (option 13) to catch near-duplicates."))
    return out


def print_warnings(warnings) -> None:
    if not warnings:
        print(green("  ✔ No threshold warnings."))
        return
    for level, msg in warnings:
        color = red if level == "CRITICAL" else yellow if level == "WARNING" else cyan
        print("  " + color(f"[{level}]") + " " + msg)


def show_summary(store: Store) -> None:
    s = compute_summary(store)
    print(bold("\n=== EXECUTIVE SUMMARY ==="))
    print(f"  Matching mode      : {s['mode']}")
    print(f"  Total entries      : {s['total']}")
    print(f"  Unique entries     : {s['unique']}")
    print(f"  Duplicate groups   : {s['groups']}  (covering {s['in_groups']} entries)")
    print(f"  Redundant copies   : {s['redundant']}  ({s['dup_rate']:.1%} of all entries)")
    print(f"  Largest group      : {s['largest']}")
    print(f"  Text length        : avg {s['avg_len']:.1f}, min {s['min_len']}, max {s['max_len']}")
    status = green("CLEAN") if s["redundant"] == 0 else red("NEEDS REVIEW") if s["dup_rate"] > DUP_RATE_WARN else yellow("MINOR DUPLICATES")
    print(f"  Status             : {status}")
    if s["categories"]:
        print(bold("\n  By category"))
        table([[k, str(t), str(d), "█" * round(10 * d / t) if t else ""] for k, t, d in s["categories"]],
              ["Category", "Total", "In dup groups", "Share"], [16, 6, 13, 10])
    if s["top"]:
        print(bold("  Most repeated texts"))
        table([[t, str(n)] for t, n in s["top"]], ["Text", "Count"], [50, 5])
    print(bold("  Warnings"))
    print_warnings(s["warnings"])


# --------------------------------------------------------------------------
# Actions
# --------------------------------------------------------------------------
def add_record(store: Store, text: str, category: str, source: str = "manual") -> Record:
    rec = Record(store.next_id, text, category, source=source)
    store.next_id += 1
    store.records.append(rec)
    return rec


def action_add(store: Store) -> None:
    print(bold("\n-- Add entry --"))
    text = ask(f"Text (1-{MAX_TEXT_LEN} chars): ", validate_text)
    category = ask("Category [General]: ", validate_category, allow_empty=True, default="General")
    key = make_key(text, store.ignore_case, store.ignore_space)
    existing = [r for r in store.records if make_key(r.text, store.ignore_case, store.ignore_space) == key]
    if existing:
        ids = ", ".join(str(r.id) for r in existing)
        print(yellow(f"  ⚠ Duplicate: this text already exists (ID {ids})."))
        if not ask_yes_no("  Add it anyway?"):
            print("  Skipped."); return
    rec = add_record(store, text, category)
    save_store(store)
    print(green(f"  ✔ Saved as ID {rec.id}."))


def action_list(store: Store) -> None:
    paginate(record_rows(store, store.records), REC_HEADERS, REC_WIDTHS, "All entries")


def print_groups(groups) -> None:
    for n, (_, g) in enumerate(groups, 1):
        print(red(f"\n  Group {n}") + f" - {len(g)} copies of: " + bold(clip(g[0][1], 60)))
        print("    IDs/lines: " + ", ".join(str(i) for i, _ in g))
        variants = {t for _, t in g}
        if len(variants) > 1:
            print(dim(f"    ({len(variants)} spelling variants matched under relaxed mode)"))


def action_find(store: Store) -> None:
    print(bold(f"\n-- Duplicate scan: {len(store.records)} entries, mode = {match_mode_label(store)} --"))
    groups = store_groups(store)
    if not groups:
        print(green("  ✔ No duplicates found.")); return
    print(yellow(f"  Found {len(groups)} duplicate group(s)."))
    print_groups(groups)


def read_text_lines(path: Path) -> list[str]:
    for enc in ("utf-8-sig", "latin-1"):
        try:
            return path.read_text(encoding=enc).splitlines()
        except UnicodeDecodeError:
            continue
    raise ValueError("could not decode file")


def action_scan_file(store: Store) -> None:
    print(bold("\n-- Scan a text file for duplicate lines --"))
    raw = ask("Path to .txt file: ")
    path = Path(raw.strip('"\'')).expanduser()
    try:
        lines = read_text_lines(path)
    except FileNotFoundError:
        print(red("  ! File not found.")); return
    except (OSError, ValueError) as exc:
        print(red(f"  ! Cannot read file: {exc}")); return
    items = [(i, ln) for i, ln in enumerate(lines, 1) if ln.strip()]
    if not items:
        print(yellow("  File has no non-blank lines.")); return
    groups = find_duplicate_groups(items, store.ignore_case, store.ignore_space)
    print(f"  Read {len(items)} non-blank lines (mode: {match_mode_label(store)}).")
    if not groups:
        print(green("  ✔ No duplicate lines.")); return
    redundant = sum(len(g) - 1 for _, g in groups)
    print(yellow(f"  Found {len(groups)} duplicate group(s), {redundant} redundant line(s)."))
    print_groups(groups)
    if ask_yes_no("\n  Import the unique lines into the database?"):
        seen, added = set(), 0
        for _, text in items:
            val, err = validate_text(text)
            k = make_key(text, store.ignore_case, store.ignore_space)
            if err or k in seen:
                continue
            seen.add(k)
            add_record(store, val, "Imported", source=path.name)
            added += 1
        save_store(store)
        print(green(f"  ✔ Imported {added} unique line(s)."))


def action_compare(store: Store) -> None:
    print(bold("\n-- Compare two texts --"))
    a = ask("First text : ", validate_text)
    b = ask("Second text: ", validate_text)
    if compare_two(a, b, False, False):
        print(green("  ✔ EXACT duplicates."))
    elif compare_two(a, b, store.ignore_case, store.ignore_space):
        print(yellow("  ≈ Not exact, but equal under the current relaxed mode."))
    else:
        print(red("  ✘ Different texts."))
        if a.casefold() == b.casefold():
            print(dim("    (They differ only by letter case.)"))
        elif " ".join(a.split()) == " ".join(b.split()):
            print(dim("    (They differ only by whitespace.)"))


def action_search(store: Store) -> None:
    print(bold("\n-- Search / filter --"))
    kw = ask("Keyword (blank = any): ", allow_empty=True, validator=lambda r: (r.strip(), None))
    cat = ask("Category (blank = any): ", allow_empty=True, validator=lambda r: (r.strip(), None))
    only_dups = ask_yes_no("Show only flagged duplicates?")
    rows = store.records
    if kw:
        rows = [r for r in rows if kw.casefold() in r.text.casefold()]
    if cat:
        rows = [r for r in rows if r.category.casefold() == cat.casefold()]
    if only_dups:
        ids = {i for _, g in store_groups(store) for i, _ in g}
        rows = [r for r in rows if r.id in ids]
    paginate(record_rows(store, rows), REC_HEADERS, REC_WIDTHS, "Search results")


def action_delete(store: Store) -> None:
    if not store.records:
        print(yellow("  Nothing to delete.")); return
    rid = ask_int("ID to delete: ", 1, max(r.id for r in store.records))
    match = next((r for r in store.records if r.id == rid), None)
    if not match:
        print(red("  ! No entry with that ID.")); return
    if ask_yes_no(f"  Delete '{clip(match.text, 40)}'?"):
        store.records.remove(match)
        save_store(store)
        print(green("  ✔ Deleted."))


def action_remove_dups(store: Store) -> None:
    groups = store_groups(store)
    if not groups:
        print(green("  ✔ Nothing to remove.")); return
    drop = {i for _, g in groups for i, _ in g[1:]}  # keep first occurrence
    print(yellow(f"  This removes {len(drop)} redundant entr{'y' if len(drop) == 1 else 'ies'} (first copy of each is kept)."))
    if ask_yes_no("  Proceed?"):
        store.records = [r for r in store.records if r.id not in drop]
        save_store(store)
        print(green(f"  ✔ Removed {len(drop)}."))


def action_import_csv(store: Store) -> None:
    print(bold("\n-- Bulk CSV import --"))
    print(dim("  Needs a 'text' column; an optional 'category' column is used if present."))
    path = Path(ask("CSV path: ").strip('"\'')).expanduser()
    try:
        with path.open(newline="", encoding="utf-8-sig") as fh:
            reader = csv.DictReader(fh)
            if not reader.fieldnames:
                print(red("  ! File is empty.")); return
            cols = {n.strip().lower(): n for n in reader.fieldnames if n}
            if "text" not in cols:
                print(red(f"  ! Missing required 'text' column. Found: {', '.join(reader.fieldnames)}")); return
            good, errors, total = [], [], 0
            for rownum, row in enumerate(reader, start=2):  # row 1 = header
                total += 1
                text, e1 = validate_text(row.get(cols["text"]))
                cat, e2 = validate_category(row.get(cols.get("category", ""), "") if "category" in cols else "")
                problems = [e for e in (e1, e2) if e]
                if problems:
                    errors.append((rownum, "; ".join(problems)))
                else:
                    good.append((text, cat))
    except FileNotFoundError:
        print(red("  ! File not found.")); return
    except (OSError, UnicodeDecodeError, csv.Error) as exc:
        print(red(f"  ! Could not read CSV: {exc}")); return

    for text, cat in good:
        add_record(store, text, cat, source=path.name)
    if good:
        save_store(store)
    print(green(f"  ✔ Imported {len(good)} of {total} row(s)."))
    if errors:
        DATA_DIR.mkdir(exist_ok=True)
        with ERROR_LOG.open("w", encoding="utf-8") as log:
            log.write(f"Import of {path.name} at {datetime.now():%Y-%m-%d %H:%M:%S}\n")
            for rownum, msg in errors:
                log.write(f"row {rownum}: {msg}\n")
        print(yellow(f"  ⚠ {len(errors)} row(s) rejected; details in {ERROR_LOG.relative_to(BASE_DIR)}"))
        for rownum, msg in errors[:5]:
            print(f"    row {rownum}: {msg}")
        if len(errors) > 5:
            print(dim(f"    … and {len(errors) - 5} more"))


def action_export(store: Store) -> None:
    REPORT_DIR.mkdir(exist_ok=True)
    s = compute_summary(store)
    groups = store_groups(store)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")

    md = [f"# Duplicate Text Finder Report", f"_Generated {s['generated']} · mode: {s['mode']}_", "",
          "## Summary", "", "| Metric | Value |", "|---|---|",
          f"| Total entries | {s['total']} |", f"| Unique entries | {s['unique']} |",
          f"| Duplicate groups | {s['groups']} |", f"| Redundant copies | {s['redundant']} ({s['dup_rate']:.1%}) |",
          f"| Avg text length | {s['avg_len']:.1f} |", "", "## Warnings", ""]
    md += [f"- **{lv}**: {m}" for lv, m in s["warnings"]] or ["- None"]
    md += ["", "## Duplicate groups", ""]
    for n, (_, g) in enumerate(groups, 1):
        md.append(f"{n}. `{g[0][1]}` × {len(g)} (IDs {', '.join(str(i) for i, _ in g)})")
    if not groups:
        md.append("No duplicates found.")
    (REPORT_DIR / f"report-{stamp}.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    txt = [f"AUDIT LOG {s['generated']}", f"Mode: {s['mode']}",
           f"Entries={s['total']} Unique={s['unique']} Groups={s['groups']} Redundant={s['redundant']}"]
    txt += [f"[{lv}] {m}" for lv, m in s["warnings"]]
    for _, g in groups:
        txt.append(f"DUP x{len(g)}: {g[0][1]!r} ids={[i for i, _ in g]}")
    (REPORT_DIR / f"audit-{stamp}.txt").write_text("\n".join(txt) + "\n", encoding="utf-8")

    with (REPORT_DIR / f"duplicates-{stamp}.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["group", "id", "text", "category", "keep_or_remove"])
        by_id = {r.id: r for r in store.records}
        for n, (_, g) in enumerate(groups, 1):
            for idx, (i, t) in enumerate(g):
                w.writerow([n, i, t, by_id[i].category, "keep" if idx == 0 else "remove"])
    print(green(f"  ✔ Exported 3 files to {REPORT_DIR.relative_to(BASE_DIR)}/ (report-{stamp}.md, audit-{stamp}.txt, duplicates-{stamp}.csv)"))


SAMPLE = [
    # (text, category)
    ("Submit physics lab report", "Homework"), ("Buy milk", "Errands"), ("Buy milk", "Errands"),
    ("buy milk", "Errands"), ("Call the dentist", "Health"), ("Call the dentist", "Health"),
    ("Call the dentist", "Health"), ("Read chapter 4", "Homework"), ("Read chapter 4 ", "Homework"),
    ("Email Professor Rao", "Homework"), ("Email Professor Rao", "Work"), ("Pay electricity bill", "Bills"),
    ("Pay electricity bill", "Bills"), ("Renew library books", "Errands"), ("Team standup at 10am", "Work"),
    ("Team standup at 10am", "Work"), ("Update project README", "Work"), ("Water the plants", "Home"),
    ("Water the plants", "Home"), ("Water  the plants", "Home"), ("Book train tickets", "Travel"),
    ("Pack charger and passport", "Travel"), ("Review pull request #42", "Work"), ("Review pull request #43", "Work"),
    ("Morning run 5km", "Health"), ("Morning run 5km", "Health"), ("Drink 2L of water", "Health"),
    ("Clean the kitchen", "Home"), ("Fix bike tyre", "Home"), ("Backup laptop files", "Work"),
    ("Backup laptop files", "Work"), ("Study for maths quiz", "Homework"), ("Study for maths quiz", "Homework"),
    ("A", "Misc"), ("A", "Misc"), ("Plan weekend trip", "Travel"), ("Donate old clothes", "Errands"),
    ("Schedule eye checkup", "Health"), ("Write thank-you note", "Misc"),
    ("x" * 195 + " END", "Edge"),                      # near the length limit
    ("Résumé update – naïve café ☕", "Edge"),          # unicode
]


def action_seed(store: Store) -> None:
    if store.records and not ask_yes_no(f"  This ADDS {len(SAMPLE)} sample rows to your {len(store.records)} existing ones. Continue?"):
        return
    for text, cat in SAMPLE:
        add_record(store, text, cat, source="sample")
    save_store(store)
    print(green(f"  ✔ Added {len(SAMPLE)} sample entries."))


def action_toggle(store: Store) -> None:
    print(bold("\n-- Matching mode --"))
    print(f"  Current: {match_mode_label(store)}")
    print("  1) Exact (default)\n  2) Ignore case\n  3) Ignore extra whitespace\n  4) Ignore both")
    n = ask_int("Choose 1-4: ", 1, 4)
    store.ignore_case = n in (2, 4)
    store.ignore_space = n in (3, 4)
    save_store(store)
    print(green(f"  ✔ Now using: {match_mode_label(store)}"))


# --------------------------------------------------------------------------
# Menu loop
# --------------------------------------------------------------------------
MENU = [
    ("1", "Add entry", action_add),
    ("2", "List all entries", action_list),
    ("3", "Find duplicates in database", action_find),
    ("4", "Scan a text file for duplicate lines", action_scan_file),
    ("5", "Compare two texts", action_compare),
    ("6", "Search / filter entries", action_search),
    ("7", "Executive summary & warnings", lambda s: show_summary(s)),
    ("8", "Bulk import from CSV", action_import_csv),
    ("9", "Export reports (MD / TXT / CSV)", action_export),
    ("10", "Remove duplicates (keep first)", action_remove_dups),
    ("11", "Delete an entry", action_delete),
    ("12", "Load sample dataset", action_seed),
    ("13", "Change matching mode", action_toggle),
    ("0", "Exit", None),
]


def main() -> int:
    if sys.version_info < (3, 10):
        print("Python 3.10+ is required."); return 1
    store = load_store()
    banner()
    print(dim(f"  {len(store.records)} entries loaded from {DATA_FILE.relative_to(BASE_DIR)}"))
    actions = {k: fn for k, _, fn in MENU}
    try:
        while True:
            print(bold("\nMAIN MENU"))
            for key, label, _ in MENU:
                print(f"  {key.rjust(2)}. {label}")
            choice = input(cyan("\nSelect an option: ")).strip()
            if choice == "0":
                break
            fn = actions.get(choice)
            if fn is None:
                print(red("  ! Invalid choice - pick a number from the menu."))
                continue
            try:
                fn(store)
            except OSError as exc:
                print(red(f"  ! File error: {exc}"))
    except (EOFError, KeyboardInterrupt):
        print()
    save_store(store)
    print(green("Data saved. Goodbye!"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
