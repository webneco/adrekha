# AdRekha

A small open-weight model that screens Indian health and wellness advertisements before they are published. It reads an ad and returns a verdict, the rule codes that fire, the offending phrases quoted verbatim, and a compliant rewrite.

Entry for the Adaptive Intelligence Challenge (Adaption x HackCulture, December 2026). Status: work in progress.

This is a pre-screening aid. It is not legal advice.

## Why

- In the first half of 2025-26, ASCI examined 332 healthcare ads and about 82% of them breached the Drugs and Magic Remedies Act.
- Between April and September 2026, ASCI found 1,563 ads on Meta platforms that broke its code.
- Pre-approval of Ayurvedic drug ads (Rule 170) has been dropped, so advertisers and agencies now self-certify.
- The National Medical Commission issued new advertising guidelines for doctors and hospitals on 6 October 2026. No base model has seen them.

## Task

Input:

```
Screen this Indian health or wellness advertisement before it is published. Reply with one JSON object with the keys verdict, rules, conditions, evidence, fix.
ADVERTISER_TYPE: drug | food_supplement | doctor_clinic | healer
LANGUAGE: en | hi | hinglish
AD:
<ad text>
```

Output (one JSON object):

| key | meaning |
|---|---|
| verdict | VIOLATION, NEEDS_PROOF or CLEAR. Follows mechanically from the rules. |
| rules | Sorted codes from the closed list in `rules/rules.json` (21 codes in v0.1). |
| conditions | Schedule condition ids from `rules/schedule.json`, only with DMR_3D or DMR_5. |
| evidence | Phrases copied character for character from the ad. |
| fix | The ad rewritten to be compliant, in the same language and script. |

## Rule sources

Only public government texts are used. Clause mappings are in `rules/rules.json`.

1. Drugs and Magic Remedies (Objectionable Advertisements) Act, 1954, sections 3, 4, 5 and the 54-entry Schedule.
2. NMC Guidelines on Ethical Advertising and Public Communication, 6 October 2026.
3. Food Safety and Standards (Advertising and Claims) Regulations, 2018.
4. CCPA Guidelines for Prevention of Misleading Advertisements, 2022.

## How quality is controlled

No model is used as a judge anywhere.

- `adrekha/core.py` validates every training row: layout, closed rule list, rule versus advertiser type, verdict derived from rules, condition named in the ad, evidence is a verbatim span, script matches the language, and the rewrite passes a lexicon linter.
- `scripts/validate_rows.py` filters an Adaption export and prints why rows were dropped.
- `scripts/score.py` scores predictions: verdict accuracy and macro F1, false-flag rate on clean ads, miss rate, rule-code F1, condition F1, verbatim evidence rate, rewrite pass rate, and a strict score that needs verdict, rules and evidence all right.
- `tests/test_core.py` covers the validator, linter and scorer.

## Pipeline

1. Invent a Dataset (Adaption) with the specification in `prompts/invent_pilot.txt`.
2. Validate in code, drop bad rows, regenerate the weak rule codes.
3. Forge the four source texts into rule-grounded rows. Blueprint for policy rules. Expand for more languages.
4. Visualize audit of label, language and advertiser balance. Record what it changed.
5. AutoScientist: instruction tuning on Qwen/Qwen3.5-4B.
6. Evaluate base versus tuned on two test sets that never touch Adaption: a synthetic held-out set and a set of real ad claims from publicly reported cases.
7. Release weights and dataset on Hugging Face and Kaggle with model card, dataset card and a reproducible notebook.

## Run

```
python scripts/make_seeds.py
python tests/test_core.py
python scripts/validate_rows.py data/pilot.csv --out data/pilot.valid.jsonl
python scripts/score.py --gold data/test.jsonl --pred preds_base.jsonl --pred preds_tuned.jsonl
```

## Known limits of v0.1

- The rule list is a draft read from the public texts on 11 December 2026 and still needs review by a domain expert.
- `doctor_clinic` covers allopathic doctors and hospitals only.
- The advertiser type is given in the input. The model does not decide whether a product is legally a drug or a food.
- The linter is a word list. It catches obvious repeats of a claim in the rewrite, not every paraphrase.
