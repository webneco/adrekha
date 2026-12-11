"""Validate a dataset exported from Adaption (CSV or JSONL).

Usage:
    python scripts/validate_rows.py data/pilot.csv --out data/pilot.valid.jsonl

Keeps only rows that pass every check in adrekha.core.validate_row and
prints a per-reason rejection table plus the label balance of what survived.
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from adrekha.core import parse_completion, parse_prompt, validate_row  # noqa: E402

PROMPT_COLS = ("enhanced_prompt", "prompt", "instruction")
COMPLETION_COLS = ("enhanced_completion", "completion", "output", "response")


def read_rows(path: Path) -> list[dict]:
    if path.suffix == ".jsonl":
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if path.suffix == ".json":
        return json.loads(path.read_text(encoding="utf-8"))
    csv.field_size_limit(10**9)
    with path.open(newline="", encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


def pick(row: dict, names: tuple[str, ...]) -> str:
    for n in names:
        if row.get(n):
            return str(row[n])
    return ""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("path", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--show", type=int, default=5, help="rejected rows to print")
    args = ap.parse_args()

    rows = read_rows(args.path)
    kept, reasons, seen = [], collections.Counter(), set()
    balance = collections.Counter()
    shown = 0
    for i, row in enumerate(rows):
        prompt, completion = pick(row, PROMPT_COLS), pick(row, COMPLETION_COLS)
        rep = validate_row(prompt, completion)
        p = parse_prompt(prompt)
        key = " ".join(p.ad.lower().split()) if p else None
        if rep.ok and key in seen:
            rep.ok, rep.errors = False, ["duplicate ad text"]
        if not rep.ok:
            for e in rep.errors:
                reasons[e.split(":")[0][:70]] += 1
            if shown < args.show:
                shown += 1
                print(f"--- rejected row {i}: {rep.errors}\n{prompt[-300:]}\n=> {completion[:300]}\n")
            continue
        seen.add(key)
        out = parse_completion(completion)
        balance[(p.advertiser_type, p.language, out["verdict"])] += 1
        for r in out["rules"]:
            balance[("rule", r)] += 1
        kept.append({"prompt": prompt, "completion": json.dumps(out, ensure_ascii=False), "warnings": rep.warnings})

    print(f"rows: {len(rows)}  kept: {len(kept)}  rejected: {len(rows) - len(kept)}")
    print("\nrejection reasons:")
    for reason, n in reasons.most_common():
        print(f"  {n:5d}  {reason}")
    print("\nbalance of kept rows:")
    for key, n in sorted(balance.items(), key=lambda kv: str(kv[0])):
        print(f"  {n:5d}  {key}")
    if args.out:
        args.out.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in kept) + "\n", encoding="utf-8")
        print(f"\nwrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
