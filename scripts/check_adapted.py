"""Measure what Adaptive Data did to the labels.

Adaptive Data keeps the uploaded prompt and completion and adds an
enhanced_completion column. For a task with a closed label set the question is
whether the enhanced completion still carries the same labels. This script
compares the two columns row by row with the project validator. No model is
used.

Usage: python scripts/check_adapted.py EXPORT.jsonl [--name NAME] [--json OUT]
"""
from __future__ import annotations

import argparse
import collections
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from adrekha.core import parse_completion, validate_row  # noqa: E402

VERDICTS = {"VIOLATION", "NEEDS_PROOF", "CLEAR"}


def as_list(value) -> list[str]:
    return [str(x) for x in value] if isinstance(value, list) else []


def measure(path: str) -> dict:
    c: collections.Counter = collections.Counter()
    rows = 0
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            r = json.loads(line)
            rows += 1
            gold = parse_completion(r.get("completion") or "")
            enh_text = r.get("enhanced_completion") or ""
            enh = parse_completion(enh_text)
            if r.get("checklist_max_score"):
                c["checklist_rows"] += 1
                c["checklist_full_marks"] += r.get("checklist_total_score") == r.get("checklist_max_score")
            if gold is None:
                c["original_unparseable"] += 1
                continue
            if enh is None:
                continue
            c["enhanced_is_json"] += 1
            same_verdict = enh.get("verdict") == gold["verdict"]
            same_rules = sorted(as_list(enh.get("rules"))) == sorted(gold["rules"])
            same_cond = sorted(as_list(enh.get("conditions"))) == sorted(gold["conditions"])
            same_evidence = enh.get("evidence") == gold["evidence"]
            c["verdict_in_closed_set"] += enh.get("verdict") in VERDICTS
            c["verdict_unchanged"] += same_verdict
            c["rules_unchanged"] += same_rules
            c["conditions_unchanged"] += same_cond
            c["evidence_unchanged"] += same_evidence
            c["fix_unchanged"] += enh.get("fix") == gold["fix"]
            c["all_labels_unchanged"] += same_verdict and same_rules and same_cond and same_evidence
            c["passes_validator"] += validate_row(r["prompt"], enh_text).ok
    keys = ["enhanced_is_json", "verdict_in_closed_set", "verdict_unchanged", "rules_unchanged",
            "conditions_unchanged", "evidence_unchanged", "fix_unchanged", "all_labels_unchanged",
            "passes_validator"]
    out = {"rows": rows}
    for k in keys:
        out[k] = {"rows": c[k], "pct": round(100 * c[k] / rows, 1) if rows else 0.0}
    if c["checklist_rows"]:
        out["checklist_full_marks"] = {"rows": c["checklist_full_marks"],
                                       "pct": round(100 * c["checklist_full_marks"] / c["checklist_rows"], 1)}
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("export")
    ap.add_argument("--name", default=None)
    ap.add_argument("--json", default=None, help="add the result to this JSON file under --name")
    args = ap.parse_args()
    res = measure(args.export)
    name = args.name or Path(args.export).stem
    print(name, "rows", res["rows"])
    for k, v in res.items():
        if isinstance(v, dict):
            print(f"  {k:24s}{v['rows']:6d}  {v['pct']:5.1f}%")
    if args.json:
        p = Path(args.json)
        data = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
        data[name] = res
        p.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
