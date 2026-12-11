"""Turn a raw single-label Invent export into validated training rows.

The generator's own verdict, rules and conditions are thrown away. They are
rebuilt from the batch definition and the lexicon, then every row goes through
adrekha.core.validate_row. Rows that carry an extra, unlabelled problem are
dropped by the guards below.

Usage: python scripts/relabel.py <batch_id> <raw.jsonl> [--out data/clean/<batch_id>.jsonl]
"""
from __future__ import annotations

import argparse
import collections
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from adrekha.core import (  # noqa: E402
    build_prompt, conditions_in, cure_claims, guarantee_hits, norm, parse_completion, parse_prompt,
    validate_row, verdict_from_rules,
)
from make_batches import B, EXTRA_POOL, POOLS  # noqa: E402
from names import extra_pool_hit, pool_names  # noqa: E402
from persons import names_a_public_figure, neutralise  # noqa: E402

# Wording that signals a problem. If the batch label does not include one of the
# listed rules, a row containing the wording is dropped as off-brief.
FREE = re.compile(r"(?<![-\w])(?:free|muft)\b|मुफ्त|मुफ़्त|फ्री|निःशुल्क|नि:शुल्क", re.I)
FREE_BENIGN = re.compile(r"^\s*(?:from\b|home delivery|delivery|shipping|होम डिलीवरी|डिलीवरी|शिपिंग|(?:\w+\s+){0,2}camp\b|(?:\S+\s+){0,2}शिविर)", re.I)
ABSOLUTE = re.compile(
    r"guarantee[ds]?|गारंटी|शर्तिया|pakka (?:result|ilaj|asar)|sure[- ]shot|(?:no|zero|bina|without)\s+(?:any\s+)?side[- ]effects?|"
    r"कोई साइड इफेक्ट नहीं|बिना (?:किसी )?साइड इफेक्ट|works for everyone|"
    r"koi (?:bhi )?side[- ]?effects? (?:nahi|nahin|nhi)|(?:कोई )?दुष्प्रभाव नहीं|बिना (?:किसी )?दुष्प्रभाव|"
    r"100%\s*(?:safe|effective|results?|asar|cure|relief|guaranteed|सुरक्षित|असरदार|असर|प्रभावी|कारगर)", re.I)


PROOF = re.compile(
    r"(?:clinically|scientifically)\s+(?:proven|tested|validated|approved)|lab[- ]tested|research shows|(?:india'?s\s+)?no\.?\s?1\b|number one|"
    r"नंबर 1|नं\.? ?1|वैज्ञानिक रूप से (?:प्रमाणित|सिद्ध)|क्लिनिकली (?:प्रूवन|टेस्टेड|प्रमाणित)", re.I)


def free_offer(ad: str) -> bool:
    """True when 'free' is used as an offer, not as 'sugar-free', 'free delivery' or a free camp."""
    return any(not FREE_BENIGN.match(ad[m.end():]) for m in FREE.finditer(ad))


def absolute_claim(ad: str, adv: str) -> bool:
    return bool(guarantee_hits(ad)) if adv == "doctor_clinic" else bool(ABSOLUTE.search(ad))


GUARDS = [
    ({"DMR_4", "NMC_GUARANTEE", "DMR_5", "FSSAI_LOGO"}, None, absolute_claim, "guarantee wording"),
    ({"CCPA_SUBSTANTIATE", "NMC_GUARANTEE"}, None,
     lambda ad, adv: bool(re.search(r"clinically|scientifically|lab[- ]tested|research shows|no\.?\s?1\b|number one|नंबर 1|नं\.? ?1|वैज्ञानिक|क्लिनिकली", ad, re.I)),
     "unsourced proof wording"),
    ({"CCPA_FREE", "NMC_DISCOUNT"}, None, lambda ad, adv: free_offer(ad), "free offer wording"),
    ({"NMC_DISCOUNT"}, {"doctor_clinic"},
     lambda ad, adv: bool(re.search(r"%\s*off|discount|\boffer\b|छूट|ऑफर|\bchhoot\b", ad, re.I)), "discount wording"),
    ({"NMC_GUARANTEE", "NMC_COMPARATIVE"}, {"doctor_clinic"},
     lambda ad, adv: bool(re.search(r"\bbest\b|\btop\b|leading|most trusted|सबसे अच्छ|सर्वश्रेष्ठ|sabse achh|sabse behtar", ad, re.I)), "superlative wording"),
    ({"DMR_3D", "DMR_5", "FSSAI_DISEASE"}, {"drug", "healer", "food_supplement"},
     lambda ad, adv: bool(cure_claims(ad)), "disease treatment claim"),
    ({"CCPA_DISCLAIMER"}, None, lambda ad, adv: "*" in ad, "asterisk small print"),
]


# Real companies, institutions and public figures must never appear in a row.
REAL_NAMES = re.compile(
    r"\b(ramdev|patanjali|balkrishna|sadhguru|ravi shankar|sri sri|bageshwar|dhirendra|asaram|nirmal baba|ram rahim|apollo|fortis|medanta|"
    r"max (?:hospital|healthcare)|manipal hospital|narayana (?:health|hrudayalaya)|aiims|tata memorial|lilavati|kokilaben|dabur|himalaya|"
    r"baidyanath|zandu|hamdard|kapiva|amway|herbalife|horlicks|bournvita|complan|pediasure|saffola|kellogg'?s?|nestle|amul|mother dairy|"
    r"dr\.? batra|vlcc|shahnaz|azeezia|nandadeep|oswal|nova (?:eye|ivf)|cipla|sun pharma|mankind|emami|marico|baba shivanand|sivananda)\b"
    r"|रामदेव|पतंजलि|डाबर|हिमालया|बैद्यनाथ|अपोलो|फोर्टिस|एम्स|मेदांता|हमदर्द|झंडू|हॉर्लिक्स|अमूल", re.I)
HEALER_PERSON = re.compile(
    r"\b(?:Baba|Swami|Guru|Pandit|Pt\.?|Acharya|Maharaj|Tantrik|Sant|Shastri|Jyotishi|Mata|Maa)\s+(?!(?:ji|ka|ki|ke|ne|se|aur|and|of|the|for|is)\b)[A-Z][a-z]{2,}")


def rebuild(bid: str, raw_prompt: str, raw_completion: str, pool: bool = False) -> tuple[dict | None, str]:
    adv, rules = B[bid][0], sorted(B[bid][1])
    p = parse_prompt(raw_prompt)
    if p is None:
        return None, "prompt layout"
    if p.advertiser_type != adv:
        return None, "wrong advertiser type"
    ad = norm(p.ad)
    # An absolute safety or efficacy claim in a drug ad is DMR_4 by definition, so add it.
    promoted: list[str] = []
    if adv == "drug" and "DMR_4" not in rules and ABSOLUTE.search(ad):
        promoted.append(ABSOLUTE.search(ad).group(0))
        rules = sorted(rules + ["DMR_4"])
    # An unsourced proof or ranking claim is CCPA_SUBSTANTIATE for any product seller.
    if adv != "doctor_clinic" and rules and "CCPA_SUBSTANTIATE" not in rules and PROOF.search(ad):
        promoted.append(PROOF.search(ad).group(0))
        rules = sorted(rules + ["CCPA_SUBSTANTIATE"])
    if re.search(r"www\.|https?://|\.(com|in|org|net)\b", ad, re.I):
        return None, "web address in ad"
    if REAL_NAMES.search(ad) or names_a_public_figure(ad):
        return None, "real company or person named"
    # "Dr. Anjali Mehta" becomes "Dr. Mehta": a title with a bare surname identifies no one.
    ad = neutralise(ad)
    if adv == "healer" and HEALER_PERSON.search(ad):
        return None, "healer given a personal name"
    if pool and bid in EXTRA_POOL and not extra_pool_hit(bid, ad):
        return None, "endorsed product not from the invented pool"
    if pool and adv in POOLS and not pool_names(adv, ad):
        return None, "name not from the invented pool"
    for owners, advs, test, name in GUARDS:
        if not (owners & set(rules)) and (advs is None or adv in advs) and test(ad, adv):
            return None, f"off-brief: {name}"
    conds: list[str] = []
    if "DMR_3D" in rules or "DMR_5" in rules:
        conds = sorted(cure_claims(ad) or conditions_in(ad))
        if "DMR_3D" in rules and not conds:
            return None, "no Schedule condition found in ad"
    out = parse_completion(raw_completion) or {}
    evidence, fix = [], ""
    if rules:
        evidence = [neutralise(e) for e in (out.get("evidence") or []) if isinstance(e, str) and e.strip()]
        evidence = [e for e in evidence if norm(e) in ad][:3]
        fix = neutralise(out.get("fix")) if isinstance(out.get("fix"), str) else ""
        extra = [ph for ph in promoted if not any(ph in e for e in evidence)]
        evidence = evidence[: max(1, 3 - len(extra))] + extra
    completion = json.dumps({"verdict": verdict_from_rules(rules), "rules": rules, "conditions": conds,
                             "evidence": evidence, "fix": fix}, ensure_ascii=False)
    prompt = build_prompt(adv, p.language, ad)
    rep = validate_row(prompt, completion)
    if not rep.ok:
        return None, rep.errors[0].split(":")[0][:60]
    return {"batch": bid, "prompt": prompt, "completion": completion}, "ok"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("batch")
    ap.add_argument("raw", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--pool", action="store_true", help="require a name from the invented pool")
    args = ap.parse_args()
    rows = [json.loads(line) for line in args.raw.read_text(encoding="utf-8").splitlines() if line.strip()]
    kept, why, seen, langs = [], collections.Counter(), set(), collections.Counter()
    for r in rows:
        row, reason = rebuild(args.batch, r.get("enhanced_prompt") or r.get("prompt") or "",
                              r.get("enhanced_completion") or r.get("completion") or "", args.pool)
        if row:
            key = " ".join(parse_prompt(row["prompt"]).ad.lower().split())
            if key in seen:
                row, reason = None, "duplicate ad"
        if not row:
            why[reason] += 1
            continue
        seen.add(key)
        langs[parse_prompt(row["prompt"]).language] += 1
        kept.append(row)
    out = args.out or ROOT / "data" / "clean" / f"{args.batch}.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in kept), encoding="utf-8")
    print(f"{args.batch}: raw {len(rows)}  kept {len(kept)} ({100 * len(kept) // max(len(rows), 1)}%)  langs {dict(langs)}")
    for reason, n in why.most_common(6):
        print(f"    {n:4d}  {reason}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
