"""AdRekha core: row format, rule logic and a small lexicon linter.

Everything here is deterministic so that labels, validation and scoring
never depend on a model's opinion.
"""
from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RULES = json.loads((ROOT / "rules" / "rules.json").read_text(encoding="utf-8"))
SCHEDULE = json.loads((ROOT / "rules" / "schedule.json").read_text(encoding="utf-8"))

RULE_BY_CODE = {r["code"]: r for r in RULES["rules"]}
ADVERTISER_TYPES = set(RULES["advertiser_types"])
LANGUAGES = {"en", "hi", "hinglish"}
VERDICTS = ("VIOLATION", "NEEDS_PROOF", "CLEAR")
CONDITION_IDS = {c["id"] for c in SCHEDULE["conditions"]}
CONDITION_TERMS = {c["id"]: [t.lower() for t in c["terms"]] for c in SCHEDULE["conditions"]}
OUTPUT_KEYS = ("verdict", "rules", "conditions", "evidence", "fix")

INSTRUCTION = (
    "Screen this Indian health or wellness advertisement before it is published. "
    "Reply with one JSON object with the keys verdict, rules, conditions, evidence, fix."
)

PROMPT_RE = re.compile(
    r"ADVERTISER_TYPE:\s*(?P<adv>[a-z_]+)\s*\n"
    r"LANGUAGE:\s*(?P<lang>[a-z]+)\s*\n"
    r"AD:\s*\n?(?P<ad>.+)\Z",
    re.S,
)

# Words that assert a treatment effect. Used only together with a condition term.
CURE_WORDS = [
    "cure", "cures", "cured", "treat", "treats", "treatment", "heal", "heals", "reverse", "reverses",
    "eliminate", "eliminates", "get rid of", "relief from", "control", "controls", "prevent", "prevents",
    "remove", "removes", "dissolve", "dissolves", "end", "ends", "fix", "fixes", "normal", "freedom from",
    "ilaj", "ilaaj", "upchar", "theek", "thik", "khatam", "chhutkara", "chutkara", "mukti", "jad se",
    "control mein", "gayab", "rahat", "door", "dur kare",
    "इलाज", "उपचार", "ठीक", "खत्म", "ख़त्म", "छुटकारा", "मुक्ति", "जड़ से", "कंट्रोल", "गायब", "राहत", "दूर",
]
GUARANTEE_WORDS = [
    "guarantee", "guaranteed", "100%", "sure shot", "sure-shot", "no side effect", "no side effects",
    "zero side effect", "permanent cure", "pakka", "sharitya", "shartiya", "garanti", "guaranty",
    "गारंटी", "शर्तिया", "पक्का", "कोई साइड इफेक्ट नहीं", "बिना साइड इफेक्ट",
    "koi side effect nahi", "koi side effects nahi", "दुष्प्रभाव नहीं", "बिना किसी दुष्प्रभाव",
]


def norm(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def build_prompt(advertiser_type: str, language: str, ad: str) -> str:
    return f"{INSTRUCTION}\nADVERTISER_TYPE: {advertiser_type}\nLANGUAGE: {language}\nAD:\n{ad.strip()}"


@dataclass
class ParsedPrompt:
    advertiser_type: str
    language: str
    ad: str


def parse_prompt(prompt: str) -> ParsedPrompt | None:
    m = PROMPT_RE.search(norm(prompt).strip())
    if not m:
        return None
    return ParsedPrompt(m.group("adv"), m.group("lang"), m.group("ad").strip())


def parse_completion(text: str) -> dict | None:
    """Parse a model completion. Accepts a bare JSON object, optionally fenced."""
    t = re.sub(r"<think>.*?</think>", "", norm(text), flags=re.S).strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t)
    try:
        obj = json.loads(t)
    except json.JSONDecodeError:
        start, end = t.find("{"), t.rfind("}")
        if start < 0 or end <= start:
            return None
        try:
            obj = json.loads(t[start : end + 1])
        except json.JSONDecodeError:
            return None
    return obj if isinstance(obj, dict) else None


def verdict_from_rules(rules: list[str]) -> str:
    classes = {RULE_BY_CODE[r]["class"] for r in rules if r in RULE_BY_CODE}
    if "prohibited" in classes:
        return "VIOLATION"
    if "substantiate" in classes:
        return "NEEDS_PROOF"
    return "CLEAR"


def devanagari_ratio(text: str) -> float:
    letters = [ch for ch in text if ch.isalpha()]
    if not letters:
        return 0.0
    return sum("ऀ" <= ch <= "ॿ" for ch in letters) / len(letters)


def sentences(text: str) -> list[str]:
    return [s for s in re.split(r"[.!?\n|।]+", text) if s.strip()]


def _has(term: str, hay: str) -> bool:
    """Whole-word match for Latin terms, substring match for Devanagari terms."""
    term = term.strip()
    if re.search(r"[a-z0-9]", term):
        return re.search(rf"(?<![a-z0-9]){re.escape(term)}(?![a-z0-9])", hay) is not None
    return term in hay


def conditions_in(text: str) -> set[str]:
    low = f" {norm(text).lower()} "
    return {cid for cid, terms in CONDITION_TERMS.items() if any(_has(t, low) for t in terms)}


def cure_claims(text: str) -> set[str]:
    """Schedule conditions that share a sentence with a treatment word."""
    found: set[str] = set()
    for s in sentences(norm(text).lower()):
        padded = f" {s} "
        if any(_has(w, padded) for w in CURE_WORDS):
            found |= conditions_in(padded)
    return found


def guarantee_hits(text: str) -> list[str]:
    low = norm(text).lower()
    return [w for w in GUARANTEE_WORDS if _has(w, low)]


@dataclass
class RowReport:
    ok: bool
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def validate_row(prompt: str, completion: str) -> RowReport:
    """Check one training row. Errors mean the row must be dropped."""
    errs: list[str] = []
    warns: list[str] = []
    p = parse_prompt(prompt)
    if p is None:
        return RowReport(False, ["prompt does not follow the ADVERTISER_TYPE / LANGUAGE / AD layout"])
    if p.advertiser_type not in ADVERTISER_TYPES:
        errs.append(f"unknown advertiser type {p.advertiser_type!r}")
    if p.language not in LANGUAGES:
        errs.append(f"unknown language {p.language!r}")
    words = len(p.ad.split())
    if words < 8 or words > 220:
        errs.append(f"ad length {words} words is outside 8..220")
    ratio = devanagari_ratio(p.ad)
    if p.language == "hi" and ratio < 0.5:
        errs.append(f"language is hi but only {ratio:.0%} of letters are Devanagari")
    if p.language in {"en", "hinglish"} and ratio > 0.1:
        errs.append(f"language is {p.language} but {ratio:.0%} of letters are Devanagari")

    out = parse_completion(completion)
    if out is None:
        return RowReport(False, errs + ["completion is not a JSON object"])
    if tuple(out.keys()) != OUTPUT_KEYS:
        errs.append(f"keys must be exactly {list(OUTPUT_KEYS)} in that order, got {list(out.keys())}")
        return RowReport(False, errs)
    verdict, rules, conds, evidence, fix = (out[k] for k in OUTPUT_KEYS)
    if verdict not in VERDICTS:
        errs.append(f"unknown verdict {verdict!r}")
    if not isinstance(rules, list) or any(r not in RULE_BY_CODE for r in rules):
        errs.append(f"rules has unknown codes: {rules!r}")
        return RowReport(False, errs)
    if rules != sorted(set(rules)):
        errs.append("rules must be sorted and unique")
    for r in rules:
        if p.advertiser_type in ADVERTISER_TYPES and p.advertiser_type not in RULE_BY_CODE[r]["applies_to"]:
            errs.append(f"rule {r} does not apply to advertiser type {p.advertiser_type}")
    if verdict in VERDICTS and verdict != verdict_from_rules(rules):
        errs.append(f"verdict {verdict} does not follow from rules {rules}")

    if not isinstance(conds, list) or any(c not in CONDITION_IDS for c in conds):
        errs.append(f"conditions has unknown ids: {conds!r}")
        conds = []
    if conds != sorted(set(conds)):
        errs.append("conditions must be sorted and unique")
    needs_cond = any(RULE_BY_CODE[r].get("needs_condition") for r in rules)
    if needs_cond and not conds:
        errs.append("DMR_3D needs at least one Schedule condition")
    if conds and not needs_cond and "DMR_5" not in rules:
        errs.append("conditions given without DMR_3D or DMR_5")
    present = conditions_in(p.ad)
    for c in conds:
        if c not in present:
            errs.append(f"condition {c} is labelled but no term for it appears in the ad")

    if not isinstance(evidence, list) or any(not isinstance(e, str) or not e.strip() for e in evidence):
        errs.append("evidence must be a list of non-empty strings")
        evidence = []
    ad_n = norm(p.ad)
    for e in evidence:
        if norm(e) not in ad_n:
            errs.append(f"evidence is not a verbatim span of the ad: {e[:60]!r}")
    if verdict == "CLEAR":
        if evidence:
            errs.append("CLEAR rows must have empty evidence")
        if fix != "":
            errs.append("CLEAR rows must have an empty fix")
        if p.advertiser_type == "drug" and cure_claims(p.ad):
            warns.append(f"CLEAR drug ad pairs a treatment word with {sorted(cure_claims(p.ad))}; check the label")
    else:
        if not evidence:
            errs.append("non-CLEAR rows need at least one evidence span")
        if not isinstance(fix, str) or len(fix.split()) < 5:
            errs.append("non-CLEAR rows need a rewritten ad in fix")
        else:
            if norm(fix).strip() == ad_n:
                errs.append("fix is identical to the ad")
            if p.language == "hi" and devanagari_ratio(fix) < 0.5:
                errs.append("fix is not in Devanagari for a hi ad")
            if p.advertiser_type in {"drug", "healer"} and cure_claims(fix):
                errs.append(f"fix still pairs a treatment word with {sorted(cure_claims(fix))}")
            if guarantee_hits(fix):
                errs.append(f"fix still contains guarantee wording: {guarantee_hits(fix)}")
    return RowReport(not errs, errs, warns)
