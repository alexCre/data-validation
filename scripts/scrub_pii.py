#!/usr/bin/env python
"""Scrub PII from raw CSV exports before they are committed to git.

    python scripts/scrub_pii.py                  # scrub every data/*/csv/*.csv in place
    python scripts/scrub_pii.py --check          # report only; exit 1 if anything needs scrubbing
    python scripts/scrub_pii.py path/to/file.csv # scrub specific files

What it does (rules live in adapters/pii_policy.py):
  * drops columns in RAW_PII_COLUMNS (farmer / staff names, staff user ids)
  * replaces any `unique_name` value that looks like a personal name with REDACTED

Files that need no change are not touched. Review the report: a value that is a
genuine plot label (not a name) should be added to REVIEWED_NON_NAMES instead.
"""

import argparse
import csv
import io
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from adapters.pii_policy import RAW_PII_COLUMNS, REDACTED, looks_like_personal_name  # noqa: E402

csv.field_size_limit(10**9)


def scrub_file(path: Path, write: bool) -> dict:
    raw = path.read_bytes()
    text = raw.decode("utf-8-sig")
    bom = raw.startswith(b"\xef\xbb\xbf")
    newline = "\r\n" if "\r\n" in text[:100_000] else "\n"

    rows = list(csv.reader(io.StringIO(text, newline="")))
    if not rows:
        return {"dropped": [], "redacted": Counter()}

    header = rows[0]
    drop_idx = [i for i, c in enumerate(header) if c in RAW_PII_COLUMNS]
    name_idx = header.index("unique_name") if "unique_name" in header else None

    redacted: Counter = Counter()
    if name_idx is not None:
        for row in rows[1:]:
            if len(row) > name_idx and looks_like_personal_name(row[name_idx]):
                redacted[row[name_idx]] += 1
                row[name_idx] = REDACTED

    if drop_idx:
        rows = [[v for i, v in enumerate(r) if i not in drop_idx] for r in rows]

    changed = bool(drop_idx or redacted)
    if changed and write:
        buf = io.StringIO(newline="")
        csv.writer(buf, lineterminator=newline).writerows(rows)
        out = buf.getvalue().encode("utf-8")
        path.write_bytes((b"\xef\xbb\xbf" if bom else b"") + out)
    return {"dropped": [header[i] for i in drop_idx], "redacted": redacted}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="*", type=Path, help="CSV files (default: data/*/csv/*.csv)")
    ap.add_argument("--check", action="store_true", help="report only, do not modify files")
    args = ap.parse_args()

    files = args.paths or sorted((ROOT / "data").glob("*/csv/*.csv"))
    needs_scrub = False
    for f in files:
        res = scrub_file(f, write=not args.check)
        if res["dropped"] or res["redacted"]:
            needs_scrub = True
            verb = "would scrub" if args.check else "scrubbed"
            print(f"{verb} {f.name}")
            if res["dropped"]:
                print(f"    dropped columns: {', '.join(res['dropped'])}")
            for value, n in res["redacted"].items():
                print(f"    unique_name -> {REDACTED}: {value!r} x{n}")
    if not needs_scrub:
        print(f"clean: {len(files)} file(s), nothing to scrub")
    return 1 if (needs_scrub and args.check) else 0


if __name__ == "__main__":
    sys.exit(main())
