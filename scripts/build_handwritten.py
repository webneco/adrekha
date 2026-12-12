"""Build validated rows from the hand-written sources in data/handwritten/.

A training source is a Python module with ROWS = [(language, ad, evidence, fix), ...].
Labels are not typed by hand: the base rule comes from the file's entry in
SOURCES and the extra rules (DMR_4, CCPA_SUBSTANTIATE) are added by the same
patterns that label generated rows. Every row then passes the same validator
and the same off-brief guards. Any failure stops the build.

The challenge source (CHALLENGE) is a test-only file. Each row declares its
rules and conditions, and the build fails unless the code agrees with them:
the pattern rules and the Schedule conditions are derived again and must match,
no guard may fire for wording the label does not cover, every advertiser name
must be one held out for test, and no ad may be a near-copy of a training row.

Usage: python scripts/build_handwritten.py
"""
from __future__ import annotations

import collections
import importlib.util
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from adrekha.core import build_prompt, conditions_in, cure_claims, norm, validate_row, verdict_from_rules  # noqa: E402
from assemble import shingles  # noqa: E402
from make_batches import EXTRA_POOL, POOLS  # noqa: E402
from names import pool_names  # noqa: E402
from persons import names_a_public_figure, neutralise  # noqa: E402
from relabel import ABSOLUTE, GUARDS, HEALER_PERSON, PROOF, REAL_NAMES  # noqa: E402

# source file -> (batch id, advertiser type, base rules of non-CLEAR rows)
SOURCES = {
    "d_3a_source.py": ("hw_d_3a", "drug", ["DMR_3A"]),
}
# test-only source -> output file. Never copied into data/clean_v2, never trained on.
CHALLENGE = ("challenge_source.py", ROOT / "data" / "challenge" / "challenge.jsonl")
WEB = re.compile(r"www\.|https?://|\.(com|in|org|net)\b", re.I)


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


def build_challenge(rows: list[tuple]) -> tuple[list[dict], list[str]]:
    held = json.loads((ROOT / "data" / "held_out_names.json").read_text(encoding="utf-8"))["held_out_names"]["test"]
    test_names = collections.defaultdict(set)
    for item in held:
        adv, name = item.split(": ", 1)
        test_names[adv].add(name)
    train_path = ROOT / "data" / "final_v2" / "train.jsonl"
    train_sh = [shingles(json.loads(line)["prompt"].split("AD:\n", 1)[1])
                for line in train_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    out, problems, seen = [], [], set()
    for i, (adv, lang, ad, rules, conds, evidence, fix, pattern) in enumerate(rows, 1):
        ad = norm(ad)
        tag = f"challenge row {i}"
        declared = sorted(rules)
        # The pattern rules are derived exactly as for generated rows and must match the declared label.
        derived = set(declared)
        if adv == "drug" and ABSOLUTE.search(ad):
            derived.add("DMR_4")
        if adv != "doctor_clinic" and declared and PROOF.search(ad):
            derived.add("CCPA_SUBSTANTIATE")
        for code, pat, ok in (("DMR_4", ABSOLUTE, adv == "drug"), ("CCPA_SUBSTANTIATE", PROOF, adv != "doctor_clinic")):
            if code in declared and not (ok and pat.search(ad)):
                problems.append(f"{tag}: {code} declared but its wording pattern does not match")
        if sorted(derived) != declared:
            problems.append(f"{tag}: code derives {sorted(derived)}, declared {declared}")
        want_conds: list[str] = []
        if "DMR_3D" in declared or "DMR_5" in declared:
            want_conds = sorted(cure_claims(ad) or conditions_in(ad))
        if want_conds != sorted(conds):
            problems.append(f"{tag}: code derives conditions {want_conds}, declared {sorted(conds)}")
        if WEB.search(ad):
            problems.append(f"{tag}: web address in ad")
        if REAL_NAMES.search(ad) or names_a_public_figure(ad):
            problems.append(f"{tag}: real name in ad")
        if neutralise(ad) != ad or neutralise(fix) != fix or any(neutralise(e) != e for e in evidence):
            problems.append(f"{tag}: titled full name in ad, evidence or fix")
        if adv == "healer" and HEALER_PERSON.search(ad):
            problems.append(f"{tag}: healer given a personal name")
        found = pool_names(adv, ad)
        if not found or not set(found) <= test_names[adv]:
            problems.append(f"{tag}: advertiser name must be one held out for test, found {found}")
        if "NMC_PRODUCT_ENDORSE" in declared and not any(n.lower() in ad.lower() for n in EXTRA_POOL["c_endorse"]):
            problems.append(f"{tag}: endorsed product is not from the invented pool")
        for owners, advs, test, name in GUARDS:
            if not (owners & set(declared)) and (advs is None or adv in advs) and test(ad, adv):
                problems.append(f"{tag}: ad has {name} that the label does not cover")
        if cure_claims(fix):
            problems.append(f"{tag}: fix pairs a treatment word with {sorted(cure_claims(fix))}")
        sh = shingles(ad)
        near = max((len(sh & t) / len(sh | t) for t in train_sh), default=0.0)
        if near >= 0.5:
            problems.append(f"{tag}: near-copy of a training row (Jaccard {near:.2f})")
        completion = json.dumps({"verdict": verdict_from_rules(declared), "rules": declared, "conditions": sorted(conds),
                                 "evidence": evidence, "fix": fix}, ensure_ascii=False)
        prompt = build_prompt(adv, lang, ad)
        problems += [f"{tag}: {e}" for e in validate_row(prompt, completion).errors]
        key = " ".join(ad.lower().split())
        if key in seen:
            problems.append(f"{tag}: duplicate ad")
        seen.add(key)
        out.append({"batch": "challenge", "prompt": prompt, "completion": completion, "pattern": pattern})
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
    fname, out = CHALLENGE
    built, problems = build_challenge(load_rows(ROOT / "data" / "handwritten" / fname))
    for p in problems:
        print("PROBLEM", p)
    bad += len(problems)
    verdicts = collections.Counter(json.loads(r["completion"])["verdict"] for r in built)
    advs = collections.Counter(r["prompt"].split("ADVERTISER_TYPE: ")[1].split("\n")[0] for r in built)
    langs = collections.Counter(r["prompt"].split("LANGUAGE: ")[1].split("\n")[0] for r in built)
    print(f"challenge: {len(built)} rows  verdicts {dict(verdicts)}  advertisers {dict(advs)}  langs {dict(langs)}")
    if not problems:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in built), encoding="utf-8")
        print(f"  wrote {out.relative_to(ROOT)}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
