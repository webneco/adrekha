"""Assemble validated rows into train / dev / test files.

Split rule: held-out names. Every advertiser name in the ads comes from a pool of
coined names (scripts/make_batches.py). A few names per advertiser type are set
aside for dev and test, and every row that mentions one of them goes to that
split. Translations of one ad keep the same name, so they always land together,
and the test set measures the task on names the model never saw in training.

Rows whose names fall in two different splits are dropped. Rows without a pool
name (early jobs that ran before the pools existed) can only go to train and are
marked provisional; pass --pooled-only to leave them out.

Usage: python scripts/assemble.py [--pooled-only] [--out data/final]
"""
from __future__ import annotations

import argparse
import collections
import glob
import hashlib
import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from adrekha.core import norm, parse_completion, parse_prompt, validate_row  # noqa: E402
from make_batches import POOLS  # noqa: E402

# Devanagari healer titles are the same group as their Roman form.
ALIAS = {"बाबा जी": "Baba ji", "गुरु जी": "Guru ji", "पंडित जी": "Pandit ji", "महाराज जी": "Maharaj ji"}
TEST_SHARE, DEV_SHARE = 0.11, 0.05
SEEDS = 400


def ad_key(ad: str) -> str:
    return re.sub(r"[\W_]+", " ", norm(ad).lower()).strip()


def names_in(adv: str, ad: str) -> list[str]:
    low = ad.lower()
    found = {ALIAS.get(n, n) for n in POOLS.get(adv, []) if n.lower() in low}
    return sorted(found)


def load(pooled_only: bool) -> tuple[list[dict], collections.Counter]:
    rows, seen, drops = [], set(), collections.Counter()
    for path in sorted(glob.glob(str(ROOT / "data" / "clean" / "*.jsonl"))):
        batch = Path(path).stem
        for line in open(path, encoding="utf-8"):
            if not line.strip():
                continue
            r = json.loads(line)
            if not validate_row(r["prompt"], r["completion"]).ok:
                drops["failed validation"] += 1
                continue
            p = parse_prompt(r["prompt"])
            c = json.loads(r["completion"])
            key = ad_key(p.ad)
            if key in seen:
                drops["duplicate ad across jobs"] += 1
                continue
            seen.add(key)
            names = names_in(p.advertiser_type, p.ad)
            if pooled_only and not names:
                drops["no pool name (pooled-only build)"] += 1
                continue
            rows.append({
                "id": hashlib.sha1(key.encode("utf-8")).hexdigest()[:12],
                "prompt": r["prompt"], "completion": r["completion"],
                "advertiser_type": p.advertiser_type, "language": p.language,
                "verdict": c["verdict"], "rules": c["rules"],
                "label": "+".join(c["rules"]) or "CLEAR",
                "batch": re.sub(r"_v\d+$", "", batch), "names": names, "pooled": bool(names),
            })
    return rows, drops


def pick_names(rows: list[dict], seed: int) -> dict[tuple[str, str], str]:
    """Choose dev and test names per advertiser type. The most used name stays in train."""
    rng = random.Random(seed)
    out: dict[tuple[str, str], str] = {}
    for adv in sorted(POOLS):
        count = collections.Counter(n for r in rows if r["advertiser_type"] == adv for n in r["names"])
        if not count:
            continue
        total = sum(1 for r in rows if r["advertiser_type"] == adv and r["pooled"])
        names = [n for n, _ in count.most_common()][1:]
        rng.shuffle(names)
        got = {"test": 0, "dev": 0}
        want = {"test": TEST_SHARE * total, "dev": DEV_SHARE * total}
        for n in names:
            for split in ("test", "dev"):
                if got[split] < want[split] and count[n] <= 1.6 * want[split]:
                    out[(adv, n)] = split
                    got[split] += count[n]
                    break
    return out


def split_rows(rows: list[dict], held: dict[tuple[str, str], str]) -> tuple[dict[str, list[dict]], int]:
    parts: dict[str, list[dict]] = {"train": [], "dev": [], "test": []}
    mixed = 0
    for r in rows:
        where = {held.get((r["advertiser_type"], n), "train") for n in r["names"]} or {"train"}
        if len(where) > 1:
            mixed += 1
            continue
        parts[where.pop()].append(r)
    return parts, mixed


def quality(parts: dict[str, list[dict]]) -> tuple[int, int]:
    """Higher is better: labels seen in train that also appear in test, then smallest test label count."""
    train_labels = {r["label"] for r in parts["train"]}
    test = collections.Counter(r["label"] for r in parts["test"])
    covered = sum(1 for lab in train_labels if test[lab] >= 3)
    return covered, min((test[lab] for lab in train_labels), default=0)


def table(rows: list[dict], field: str) -> dict[str, int]:
    return dict(sorted(collections.Counter(r[field] for r in rows).items()))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pooled-only", action="store_true")
    ap.add_argument("--out", default=str(ROOT / "data" / "final"))
    args = ap.parse_args()

    rows, drops = load(args.pooled_only)
    best = None
    for seed in range(SEEDS):
        held = pick_names(rows, seed)
        parts, mixed = split_rows(rows, held)
        q = quality(parts)
        if best is None or q > best[0]:
            best = (q, seed, held, parts, mixed)
    q, seed, held, parts, mixed = best
    drops["names fall in two splits"] = mixed

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    for name, part in parts.items():
        rng.shuffle(part)
        with open(out / f"{name}.jsonl", "w", encoding="utf-8") as f:
            for r in part:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    # Plain two-column file for upload to Adaption.
    with open(out / "adaption_train.jsonl", "w", encoding="utf-8") as f:
        for r in parts["train"]:
            f.write(json.dumps({"prompt": r["prompt"], "completion": r["completion"]}, ensure_ascii=False) + "\n")

    rule_cover = sorted({code for r in parts["train"] for code in r["rules"]})
    stats = {
        "build": "pooled-only" if args.pooled_only else "all validated rows (early jobs without name pools are train only)",
        "seed": seed, "dropped": dict(drops),
        "held_out_names": {s: sorted(f"{a}: {n}" for (a, n), v in held.items() if v == s) for s in ("dev", "test")},
        "rules_in_train": rule_cover,
        "splits": {name: {"rows": len(part), "provisional_rows": sum(1 for r in part if not r["pooled"]),
                          "verdict": table(part, "verdict"), "language": table(part, "language"),
                          "advertiser_type": table(part, "advertiser_type"), "label": table(part, "label")}
                   for name, part in parts.items()},
    }
    (out / "stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"seed {seed}  labels with 3+ test rows: {q[0]}  smallest test label: {q[1]}")
    print("dropped:", dict(drops))
    for name, part in parts.items():
        s = stats["splits"][name]
        print(f"{name:5s} {s['rows']:5d}  provisional {s['provisional_rows']:4d}  {s['verdict']}  {s['language']}  {s['advertiser_type']}")
    print("rules in train:", len(rule_cover), rule_cover)
    labs = sorted({r["label"] for part in parts.values() for r in part})
    print("label                              train  dev test")
    for lab in labs:
        print(f"{lab:34s} " + " ".join(f"{sum(1 for r in parts[s] if r['label'] == lab):5d}" for s in ("train", "dev", "test")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
