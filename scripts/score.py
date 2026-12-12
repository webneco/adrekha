"""Score model predictions against gold rows. No model is used as a judge.

Usage:
    python scripts/score.py --gold data/test.jsonl --pred preds_base.jsonl [--pred preds_tuned.jsonl]

gold rows: {"prompt": ..., "completion": "<gold JSON>"}
pred rows: {"prompt": ..., "output": "<raw model text>"}   (matched to gold by prompt)
"""
from __future__ import annotations

import argparse
import collections
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from adrekha.core import (  # noqa: E402
    OUTPUT_KEYS, VERDICTS, cure_claims, guarantee_hits, norm, parse_completion, parse_prompt,
)


def load(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def overlaps(a: str, b: str) -> bool:
    a, b = norm(a).strip(), norm(b).strip()
    return bool(a and b) and (a in b or b in a)


def f1(tp: int, fp: int, fn: int) -> float:
    return 0.0 if tp == 0 else 2 * tp / (2 * tp + fp + fn)


def score(gold: list[dict], pred: list[dict]) -> dict:
    by_prompt = {p["prompt"]: p.get("output", "") for p in pred}
    n = len(gold)
    c = collections.Counter()
    per_verdict = {v: collections.Counter() for v in VERDICTS}
    for g in gold:
        gp = parse_prompt(g["prompt"])
        gj = json.loads(g["completion"])
        raw = by_prompt.get(g["prompt"], "")
        pj = parse_completion(raw)
        valid = pj is not None and all(k in pj for k in OUTPUT_KEYS) and pj["verdict"] in VERDICTS \
            and isinstance(pj["rules"], list) and isinstance(pj["evidence"], list)
        if not valid:
            c["invalid"] += 1
            per_verdict[gj["verdict"]]["fn"] += 1
            if gj["verdict"] != "CLEAR":
                c["missed"] += 1
            c["rule_fn"] += len(gj["rules"])
            c["cond_fn"] += len(gj["conditions"])
            continue
        c["valid"] += 1
        pv, gv = pj["verdict"], gj["verdict"]
        if pv == gv:
            c["verdict_ok"] += 1
            per_verdict[gv]["tp"] += 1
        else:
            per_verdict[gv]["fn"] += 1
            per_verdict[pv]["fp"] += 1
        if gv == "CLEAR" and pv != "CLEAR":
            c["false_flag"] += 1
        if gv != "CLEAR" and pv == "CLEAR":
            c["missed"] += 1
        gr, pr = set(gj["rules"]), {str(r) for r in pj["rules"]}
        c["rule_tp"] += len(gr & pr); c["rule_fp"] += len(pr - gr); c["rule_fn"] += len(gr - pr)
        rules_ok = gr == pr
        c["rules_exact"] += rules_ok
        gc, pc = set(gj["conditions"]), {str(x) for x in (pj.get("conditions") or [])}
        c["cond_tp"] += len(gc & pc); c["cond_fp"] += len(pc - gc); c["cond_fn"] += len(gc - pc)
        spans = [e for e in pj["evidence"] if isinstance(e, str)]
        verbatim = all(norm(e) in norm(gp.ad) for e in spans) and len(spans) == len(pj["evidence"])
        if gv != "CLEAR":
            c["flagged_gold"] += 1
            c["evidence_verbatim"] += verbatim and bool(spans)
            c["evidence_hit"] += verbatim and any(overlaps(e, ge) for e in spans for ge in gj["evidence"])
            fix = pj.get("fix") or ""
            fix_ok = isinstance(fix, str) and len(fix.split()) >= 5 and not guarantee_hits(fix) \
                and not (gp.advertiser_type in {"drug", "healer"} and cure_claims(fix))
            c["fix_pass"] += fix_ok
        c["strict"] += (pv == gv) and rules_ok and (verbatim or gv == "CLEAR")

    clear_n = sum(json.loads(g["completion"])["verdict"] == "CLEAR" for g in gold)
    flagged_n = n - clear_n
    macro = sum(f1(v["tp"], v["fp"], v["fn"]) for v in per_verdict.values()) / len(VERDICTS)
    pct = lambda a, b: round(100 * a / b, 1) if b else None  # noqa: E731
    return {
        "n": n,
        "json_valid_pct": pct(c["valid"], n),
        "verdict_accuracy_pct": pct(c["verdict_ok"], n),
        "verdict_macro_f1": round(macro, 3),
        "false_flag_pct_of_clear": pct(c["false_flag"], clear_n),
        "missed_pct_of_flagged": pct(c["missed"], flagged_n),
        "rules_exact_pct": pct(c["rules_exact"], n),
        "rule_micro_f1": round(f1(c["rule_tp"], c["rule_fp"], c["rule_fn"]), 3),
        "condition_f1": round(f1(c["cond_tp"], c["cond_fp"], c["cond_fn"]), 3),
        "evidence_verbatim_pct": pct(c["evidence_verbatim"], flagged_n),
        "evidence_hit_pct": pct(c["evidence_hit"], flagged_n),
        "fix_pass_pct": pct(c["fix_pass"], flagged_n),
        "strict_pct": pct(c["strict"], n),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gold", type=Path, required=True)
    ap.add_argument("--pred", type=Path, action="append", required=True)
    ap.add_argument("--json", type=Path, help="also write the results to this file")
    ap.add_argument("--breakdown", action="store_true", help="also score each language and each advertiser type")
    args = ap.parse_args()
    gold = load(args.gold)
    preds = {p.stem: load(p) for p in args.pred}
    results = {name: score(gold, rows) for name, rows in preds.items()}
    keys = list(next(iter(results.values())))
    width = max(len(k) for k in keys)
    print(" " * width, *[f"{name:>16}" for name in results])
    for k in keys:
        print(f"{k:<{width}}", *[f"{str(r[k]):>16}" for r in results.values()])
    if args.breakdown:
        groups: dict[str, list[dict]] = collections.defaultdict(list)
        for g in gold:
            gp = parse_prompt(g["prompt"])
            groups[f"language={gp.language}"].append(g)
            groups[f"advertiser={gp.advertiser_type}"].append(g)
        shown = ["n", "strict_pct", "verdict_accuracy_pct", "rules_exact_pct", "false_flag_pct_of_clear", "missed_pct_of_flagged"]
        breakdown = {name: {grp: {k: v for k, v in score(rows, pred).items() if k in shown}
                            for grp, rows in sorted(groups.items())} for name, pred in preds.items()}
        for grp in sorted(groups):
            print(f"\n{grp}  (n={len(groups[grp])})")
            for k in shown[1:]:
                print(f"  {k:<{width}}", *[f"{str(breakdown[name][grp][k]):>16}" for name in preds])
        for name in results:
            results[name]["breakdown"] = breakdown[name]
    if args.json:
        args.json.write_text(json.dumps(results, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
