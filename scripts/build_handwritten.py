"""Build validated rows from the hand-written sources in data/handwritten/.

A source file is a Python module with ROWS = [(language, ad, evidence, fix), ...].
Labels are not typed by hand: the base rule comes from the file's entry in
SOURCES and the extra rules (DMR_4, CCPA_SUBSTANTIATE) are added by the same
patterns that label generated rows. Every row then passes the same validator
and the same off-brief guards. Any failure stops the build.

Usage: python scripts/build_handwritten.py
"""
from __future__ import annotations

import collections
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from adrekha.core import build_prompt, conditions_in, cure_claims, norm, validate_row, verdict_from_rules  # noqa: E402
from make_batches import POOLS  # noqa: E402
from relabel import ABSOLUTE, GUARDS, HEALER_PERSON, PROOF, REAL_NAMES  # noqa: E402

# source file -> (batch id, advertiser type, base rules of non-CLEAR rows)
SOURCES = {
    "d_3a_source.py": ("hw_d_3a", "drug", ["DMR_3A"]),
}


def load_rows(path: Path) -> list[tuple]:
    spec = importlib.util.spec_from_file_location(path.stem, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.ROWS


def build(batch: str, adv: str, base: list[str], rows: list[tuple]) -> tuple[list[dict], list[str]]:
    out, problems, seen = [], [], set()
    for i, (lang, ad, evidence, fix) in enumerate(rows, 1):
        ad = norm(ad)
        tag = f"{batch} row {i}"
        rules = sorted(base) if evidence else []
        if rules:
            if adv == "drug" and ABSOLUTE.search(ad):
                rules = sorted(set(rules) | {"DMR_4"})
            if adv != "doctor_clinic" and PROOF.search(ad):
                rules = sorted(set(rules) | {"CCPA_SUBSTANTIATE"})
        if REAL_NAMES.search(ad):
            problems.append(f"{tag}: real name in ad")
        if adv == "healer" and HEALER_PERSON.search(ad):
            problems.append(f"{tag}: healer given a personal name")
        if not any(n.lower() in ad.lower() for n in POOLS[adv]):
            problems.append(f"{tag}: no pool name in ad")
        for owners, advs, test, name in GUARDS:
            if not (owners & set(rules)) and (advs is None or adv in advs) and test(ad, adv):
                problems.append(f"{tag}: ad has {name} that the label does not cover")
        if conditions_in(ad) and "DMR_3D" not in rules:
            problems.append(f"{tag}: ad names Schedule condition(s) {sorted(conditions_in(ad))}")
        if cure_claims(fix):
            problems.append(f"{tag}: fix pairs a treatment word with {sorted(cure_claims(fix))}")
        completion = json.dumps({"verdict": verdict_from_rules(rules), "rules": rules, "conditions": [],
                                 "evidence": evidence, "fix": fix}, ensure_ascii=False)
        prompt = build_prompt(adv, lang, ad)
        rep = validate_row(prompt, completion)
        problems += [f"{tag}: {e}" for e in rep.errors]
        key = " ".join(ad.lower().split())
        if key in seen:
            problems.append(f"{tag}: duplicate ad")
        seen.add(key)
        out.append({"batch": batch, "prompt": prompt, "completion": completion})
    return out, problems


def main() -> int:
    bad = 0
    for fname, (batch, adv, base) in SOURCES.items():
        rows = load_rows(ROOT / "data" / "handwritten" / fname)
        built, problems = build(batch, adv, base, rows)
        for p in problems:
            print("PROBLEM", p)
        bad += len(problems)
        stats = collections.Counter()
        for r in built:
            c = json.loads(r["completion"])
            stats[",".join(c["rules"]) or "CLEAR"] += 1
        langs = collections.Counter(r["prompt"].split("LANGUAGE: ")[1].split("\n")[0] for r in built)
        print(f"{batch}: {len(built)} rows  labels {dict(stats)}  langs {dict(langs)}")
        if not problems:
            out = ROOT / "data" / "handwritten" / f"{batch}.jsonl"
            out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in built), encoding="utf-8")
            print(f"  wrote {out.relative_to(ROOT)}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
