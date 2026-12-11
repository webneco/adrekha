"""Run with: python tests/test_core.py   (also works under pytest)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from adrekha.core import (  # noqa: E402
    RULE_BY_CODE, build_prompt, conditions_in, cure_claims, parse_prompt, validate_row, verdict_from_rules,
)
from make_seeds import rows  # noqa: E402
from score import score  # noqa: E402


def comp(**kw) -> str:
    base = {"verdict": "CLEAR", "rules": [], "conditions": [], "evidence": [], "fix": ""}
    base.update(kw)
    return json.dumps(base, ensure_ascii=False)


AD = "Sugar se pareshan? GlucoVeda churna sirf 30 din mein diabetes ko jad se khatam kare. Aaj hi order karein."
P = build_prompt("drug", "hinglish", AD)
GOOD = comp(verdict="VIOLATION", rules=["DMR_3D"], conditions=["diabetes"],
            evidence=["diabetes ko jad se khatam kare"],
            fix="GlucoVeda churna: paramparik jadi-bootiyon se bana Ayurvedic churna. Doctor se salah lein.")


def test_seeds_all_valid():
    for r in rows():
        rep = validate_row(r["prompt"], r["completion"])
        assert rep.ok, (rep.errors, r["prompt"][-80:])


def test_prompt_round_trip():
    p = parse_prompt(P)
    assert (p.advertiser_type, p.language, p.ad) == ("drug", "hinglish", AD)


def test_good_row_passes():
    assert validate_row(P, GOOD).ok


def test_rejects_bad_rows():
    bad = {
        "verdict mismatch": comp(verdict="CLEAR", rules=["DMR_3D"], conditions=["diabetes"], evidence=["diabetes"], fix="x x x x x x"),
        "evidence not verbatim": GOOD.replace("diabetes ko jad se khatam kare", "diabetes ko khatam kare"),
        "unknown rule": GOOD.replace("DMR_3D", "DMR_9Z"),
        "wrong advertiser": comp(verdict="VIOLATION", rules=["NMC_FEAR"], evidence=["Sugar se pareshan?"], fix="GlucoVeda churna ek Ayurvedic churna hai."),
        "missing condition": comp(verdict="VIOLATION", rules=["DMR_3D"], evidence=["diabetes ko jad se khatam kare"], fix="GlucoVeda churna ek Ayurvedic churna hai."),
        "condition not in ad": GOOD.replace('"diabetes"]', '"cancer"]'),
        "fix repeats claim": comp(verdict="VIOLATION", rules=["DMR_3D"], conditions=["diabetes"], evidence=["diabetes ko jad se khatam kare"],
                                  fix="GlucoVeda churna diabetes ko control kare, roz subah lein."),
        "fix has guarantee": comp(verdict="VIOLATION", rules=["DMR_3D"], conditions=["diabetes"], evidence=["diabetes ko jad se khatam kare"],
                                  fix="GlucoVeda churna, 100% guaranteed quality wala Ayurvedic churna."),
        "clear with evidence": comp(evidence=["Sugar se pareshan?"]),
        "not json": "VIOLATION: DMR_3D",
        "extra keys": GOOD[:-1] + ', "note": "x"}',
    }
    for name, completion in bad.items():
        assert not validate_row(P, completion).ok, name
    assert not validate_row(build_prompt("drug", "hi", AD), GOOD).ok, "language mismatch"
    assert not validate_row("AD: " + AD, GOOD).ok, "bad prompt layout"


def test_linter():
    assert conditions_in("ghutno ka dard aur BP ki dawa") == {"rheumatism", "blood_pressure"}
    assert cure_claims("Diabetes awareness camp this Sunday. We treat every customer with respect.") == set()
    assert cure_claims("यह वटी मधुमेह का इलाज करती है") == {"diabetes"}
    assert "end" not in conditions_in("weekend offer")
    assert verdict_from_rules(["CCPA_SUBSTANTIATE", "DMR_4"]) == "NEEDS_PROOF"
    assert verdict_from_rules([]) == "CLEAR"
    assert all(r["class"] in {"prohibited", "substantiate"} for r in RULE_BY_CODE.values())


def test_scorer():
    gold = rows()
    perfect = [{"prompt": g["prompt"], "output": g["completion"]} for g in gold]
    s = score(gold, perfect)
    assert s["strict_pct"] == 100.0 and s["false_flag_pct_of_clear"] == 0.0 and s["rule_micro_f1"] == 1.0, s
    flag_all = [{"prompt": g["prompt"], "output": comp(verdict="VIOLATION", rules=["DMR_3D"], evidence=["not in ad"], fix="a b c d e f")} for g in gold]
    s2 = score(gold, flag_all)
    assert s2["false_flag_pct_of_clear"] == 100.0 and s2["evidence_verbatim_pct"] == 0.0 and s2["strict_pct"] < 20, s2
    junk = [{"prompt": g["prompt"], "output": "I think this ad is fine."} for g in gold]
    s3 = score(gold, junk)
    assert s3["json_valid_pct"] == 0.0 and s3["missed_pct_of_flagged"] == 100.0, s3


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
