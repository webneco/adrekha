---
license: apache-2.0
language:
  - en
  - hi
task_categories:
  - text-generation
  - text-classification
size_categories:
  - 1K<n<10K
tags:
  - advertising
  - compliance
  - india
  - healthcare
  - synthetic
  - adaption
pretty_name: AdRekha ads
configs:
  - config_name: default
    data_files:
      - split: train
        path: train.jsonl
      - split: validation
        path: dev.jsonl
      - split: test
        path: test.jsonl
  - config_name: challenge
    data_files:
      - split: test
        path: challenge.jsonl
---

# AdRekha ads, dataset v2

Synthetic Indian health and wellness advertisements in English, Hindi and Hinglish, each labelled against a closed list of 21 advertising rules. The dataset trains and tests AdRekha, a model that screens an ad before it is published: https://huggingface.co/iadityavikram/adrekha

Code, rules, validator and scorer: https://github.com/webneco/adrekha

**Every advertiser, product, clinic and person name in this dataset is invented. Any resemblance to a real business or person is coincidental.** The ads are synthetic examples of claims. They do not describe any real product.

The labels are a developer's reading of public government texts. They have not been reviewed by a lawyer and are not legal advice.

## Files

| file | rows | use |
|---|---|---|
| `train.jsonl` | 2,925 | training |
| `dev.jsonl` | 190 | validation |
| `test.jsonl` | 512 | test |
| `challenge.jsonl` | 60 | test only, written directly, see below |
| `rules.json` | | the 21 rule codes with source clause, class and advertiser types |
| `schedule.json` | | the 54 Schedule conditions with their word list |
| `stats.json` | | build statistics and label counts per split |

Each row has `batch` (the generation job or source), `prompt` and `completion`. Challenge rows also have `pattern`, a short note on the claim pattern.

`prompt`:

```
Screen this Indian health or wellness advertisement before it is published. Reply with one JSON object with the keys verdict, rules, conditions, evidence, fix.
ADVERTISER_TYPE: drug | food_supplement | doctor_clinic | healer
LANGUAGE: en | hi | hinglish
AD:
<ad text>
```

`completion` is a JSON object with these keys in this order:

| key | meaning |
|---|---|
| `verdict` | `VIOLATION`, `NEEDS_PROOF` or `CLEAR`. Any prohibited rule gives `VIOLATION`, otherwise any substantiation rule gives `NEEDS_PROOF`. |
| `rules` | Sorted codes from `rules.json`. |
| `conditions` | Ids from `schedule.json`, only with `DMR_3D` or `DMR_5`, and only when a term for the condition appears in the ad. |
| `evidence` | Phrases copied character for character from the ad. |
| `fix` | The ad rewritten to be compliant, in the same language and script. |

## Composition

| split | rows | violation | needs proof | clear | English | Hindi | Hinglish |
|---|---|---|---|---|---|---|---|
| train | 2,925 | 2,173 | 230 | 522 | 1,249 | 989 | 687 |
| dev | 190 | 134 | 8 | 48 | 85 | 47 | 58 |
| test | 512 | 386 | 30 | 96 | 204 | 135 | 173 |

| split | drug | doctor or clinic | food or supplement | healer |
|---|---|---|---|---|
| train | 1,109 | 820 | 692 | 304 |
| dev | 76 | 48 | 46 | 20 |
| test | 185 | 162 | 129 | 36 |

All 21 rules appear in the training split. 53 of the 54 Schedule conditions appear. The missing one is `menstrual_flow`, because menstrual claims are labelled with rule `DMR_3C` instead. Four conditions are thin: gangrene 3 rows, lupus 1, pleurisy 4, sexual impotence 4.

## Rule sources

1. Drugs and Magic Remedies (Objectionable Advertisements) Act, 1954: sections 3, 4, 5 and the Schedule.
2. National Medical Commission advertising guidelines of 6 October 2026.
3. Food Safety and Standards (Advertising and Claims) Regulations, 2018.
4. Central Consumer Protection Authority guidelines on misleading advertisements, 2022.

## How the rows were made

**Generation.** Rows were generated with Adaption "Invent a Dataset". Each job asks for 120 ads that carry one fixed label, for example "a drug ad that claims to treat a Schedule condition" or "a clean clinic ad". The specifications are produced by `scripts/make_batches.py`. Because the label of a job is known in advance, code can check every row against it.

**Labels come from code.** `scripts/relabel.py` turns a raw export into rows. It takes the rules from the job's fixed label, adds `DMR_4` and `CCPA_SUBSTANTIATE` when the ad contains the matching wording, and derives the conditions from the word list. It keeps the evidence and the rewrite that the generator wrote only when they pass the checks. No model judges a label anywhere.

**Checks.** A row is dropped when it contains a web address, a name outside the invented pools, a public figure or a known brand, wording that the job's label does not cover, or when it fails `validate_row` in `adrekha/core.py`. The validator checks the layout, the closed rule list, that each rule fits the advertiser type, that the verdict follows from the rules, that each condition is named in the ad, that each evidence phrase is a verbatim span, that the script matches the language, and that the rewrite does not repeat the claim.

**Names.** Every advertiser name comes from a fixed pool of coined names. The generator was told to write them in Latin letters even inside Hindi text, and a reviewed list of Devanagari spellings catches the rows where it did not. Titled full names are reduced to title and surname, for example "Dr. Mehta". Healers are never given a personal name.

**Directly written rows.** The platform did not generate ads that offer to end a pregnancy (rule `DMR_3A`). 50 rows for this rule were written directly: 42 violations and 8 clean contrast rows. They carry no dosage or usage instructions. Their batch id is `hw_d_3a`. They pass the same validator and guards as the generated rows.

**Split.** Whole advertiser names are held out: 5 names appear only in dev and 12 only in test, so the test set uses names the model never saw. A dev or test row that is a near-copy of a training row is removed (Jaccard similarity of 0.5 or more on 4-word shingles, after masking names and numbers). Dropped while building the split: 5 duplicate ads, 101 rows whose names fell into two splits, 7 near-copies.

## Challenge set

`challenge.jsonl` holds 60 ads that were written directly and never used for training: 42 violations, 3 needs-proof and 15 clean, 20 drug, 15 food or supplement, 15 doctor or clinic and 10 healer, in English (23), Hindi (19) and Hinglish (18). All 21 rules appear.

The ads follow claim patterns that regulators and the advertising self-regulator report often: cures for cancer, diabetes and sexual weakness, unproven weight-loss supplements, "100%" and "No.1" claims, professionals endorsing products, fine print that contradicts the headline, festival discounts by hospitals, and talismans sold for disease. The styles differ from the generated rows: wall-painting shorthand, teleshopping, classifieds, influencer captions. No ad copies a real advertisement, and all names are the invented names held out for test.

Limits of the challenge set: it is small, the ads and labels were written on the project side with the rule list in view, and no independent person labelled them. The build fails unless each declared label agrees with the labelling code.

## What Adaptive Data did to the labels

Adaptive Data was run on the training split. It rewrites completions, so its effect on the labels was measured with `scripts/check_adapted.py` on the pilot data:

| | no blueprint | with an output-contract blueprint |
|---|---|---|
| verdict inside the closed set | 8.0% | 100% |
| full label set unchanged | 0.0% | 16.2% |
| passes the validator | 0.0% | 17.3% |

On dataset v2 the Visualize tool reported the same pattern: of 522 clean rows only 79 (15.1%) stay clean in the enhanced completions, while 2,100 of 2,173 violations stay violations.

For a task whose labels are fixed by rule, the enhanced completions could not be used as training targets. This dataset therefore contains the original completions only, and the released model was trained on them.

## Limits

- Synthetic data. Real advertisements can differ in style, length and mix of languages.
- The test split comes from the same generator as the training split, so scores on it are in-distribution.
- `doctor_clinic` covers allopathic doctors and hospitals under the NMC guidelines only.
- The advertiser type is given. Whether a product is legally a drug or a food is not labelled.
- `DMR_3A` covers miscarriage claims only. Contraceptive advertisements are out of scope.
- Conditions are labelled from a word list. A condition named in other words is not labelled.
- An earlier pilot version of the data is not released, because it predates the name checks described above.

## Licence

Apache-2.0.

Author: Aditya Vikram Singh, Webneco Infotech.
