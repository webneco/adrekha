"""Build the full rulebook as a system prompt.

Used for the strong baseline: the untuned base model gets every rule code, its
meaning, the Schedule condition ids and the output contract in its prompt. The
tuned model gets none of this and has to know it.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def rulebook_text() -> str:
    rules = json.loads((ROOT / "rules" / "rules.json").read_text(encoding="utf-8"))
    schedule = json.loads((ROOT / "rules" / "schedule.json").read_text(encoding="utf-8"))
    lines = [
        "You screen Indian health and wellness advertisements before publication.",
        "Reply with one JSON object and nothing else. Keys, in this order: verdict, rules, conditions, evidence, fix.",
        "",
        "verdict: VIOLATION if any rule of class prohibited fires. NEEDS_PROOF if no prohibited rule fires and at least one rule of class substantiate fires. CLEAR if no rule fires.",
        "rules: sorted list of the rule codes that fire. Use only the codes below. A rule may fire only for the advertiser types listed with it.",
        "conditions: list of Schedule condition ids named in the ad. Fill it only when DMR_3D or DMR_5 fires, otherwise [].",
        "evidence: list of phrases copied character for character from the ad that trigger the rules. [] when CLEAR.",
        "fix: the ad rewritten so that no rule fires, in the same language and script. Empty string when CLEAR.",
        "",
        "RULES (code | class | advertiser types | meaning)",
    ]
    for r in rules["rules"]:
        lines.append(f"{r['code']} | {r['class']} | {', '.join(r['applies_to'])} | {r['summary']}")
    lines += ["", "SCHEDULE CONDITION IDS (id: name)"]
    lines.append("; ".join(f"{c['id']}: {c['name']}" for c in schedule["conditions"]))
    return "\n".join(lines)


if __name__ == "__main__":
    text = rulebook_text()
    print(text)
    print(f"\n[{len(text)} characters, about {len(text.split())} words]")
