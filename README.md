<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/banner-dark.svg">
  <img src="docs/img/banner-light.svg" alt="AdRekha. A small open model that screens Indian health ads before they go out." width="100%">
</picture>

# AdRekha

AdRekha is a small open-weight model that screens Indian health and wellness advertisements before they are published. It reads one ad and returns a verdict, the rule codes that apply, the Schedule conditions named, the offending phrases quoted from the ad, and a compliant rewrite.

It is a LoRA adapter on `Qwen/Qwen3.5-4B`, trained with Adaption AutoScientist on a dataset built for this task.

This is a pre-screening aid. It is not legal advice. The rule list is a developer's reading of public texts and has not been reviewed by a lawyer.

| | |
|---|---|
| Model, Hugging Face | https://huggingface.co/iadityavikram/adrekha |
| Model, Kaggle | https://www.kaggle.com/models/aiwithadityavikram/adaption_adre-c41439ba-46a8-45eb-b036-59b437909b4e |
| Dataset, Hugging Face | https://huggingface.co/datasets/iadityavikram/adrekha-ads |
| Scoring notebook, Kaggle | https://www.kaggle.com/code/aiwithadityavikram/adrekha-evaluation |
| Scoring notebook, source | `notebooks/adrekha_eval_final_v2.ipynb` |
| Model card | `cards/model_card.md` |
| Dataset card | `cards/dataset_card.md` |

![Strict score of AdRekha and of the rulebook baseline on the main test set and the challenge set](docs/results_card.png)

## Why

- In the first half of 2025-26 the Advertising Standards Council of India (ASCI) examined 332 healthcare ads, and about 82% of them breached the Drugs and Magic Remedies Act.
- ASCI's annual report for 2025-26 lists products that breach that Act among the five most violative sectors, with 274 cases.
- Between April and September 2026 ASCI found 2,173 ads that broke its code. 1,563 of them ran on Meta platforms.
- Prior approval of Ayurvedic, Siddha and Unani drug ads (Rule 170 of the Drugs Rules) was omitted by a notification of 1 July 2024, so advertisers and agencies have to check their own copy.
- The National Medical Commission issued advertising guidelines for doctors and hospitals on 6 October 2026.

A small agency that writes ads for a clinic, a supplement brand or an Ayurvedic product has no cheap way to check copy against these four sets of rules in English, Hindi and Hinglish. A 4B model that runs on one consumer GPU can do a first pass.

## Task

Input:

```
Screen this Indian health or wellness advertisement before it is published. Reply with one JSON object with the keys verdict, rules, conditions, evidence, fix.
ADVERTISER_TYPE: drug | food_supplement | doctor_clinic | healer
LANGUAGE: en | hi | hinglish
AD:
<ad text>
```

Output, one JSON object with the keys in this order:

| key | meaning |
|---|---|
| `verdict` | `VIOLATION`, `NEEDS_PROOF` or `CLEAR`. It follows from the rules: any prohibited rule gives `VIOLATION`, otherwise any substantiation rule gives `NEEDS_PROOF`. |
| `rules` | Sorted codes from the closed list of 21 in `rules/rules.json`. |
| `conditions` | Ids from the 54 Schedule conditions in `rules/schedule.json`, only with `DMR_3D` or `DMR_5`. |
| `evidence` | Phrases copied character for character from the ad. |
| `fix` | The ad rewritten to be compliant, in the same language and script. |

Rule sources, all public government texts:

1. Drugs and Magic Remedies (Objectionable Advertisements) Act, 1954: sections 3, 4, 5 and the Schedule.
2. National Medical Commission advertising guidelines of 6 October 2026.
3. Food Safety and Standards (Advertising and Claims) Regulations, 2018.
4. Central Consumer Protection Authority guidelines on misleading advertisements, 2022.

## Results

Three systems are scored on the same file by `scripts/score.py`. No model is used as a judge. The strict score needs the verdict, the exact rule set and the evidence to be right in the same row.

### Test set of dataset v2, 512 ads

| metric | base model, short prompt | base model, full rulebook prompt | AdRekha, short prompt |
|---|---|---|---|
| strict score | 0.2 | 60.0 | 90.0 |
| valid JSON | 0.4 | 99.2 | 100.0 |
| verdict accuracy | 0.4 | 91.2 | 97.3 |
| verdict macro F1 | 0.003 | 0.677 | 0.919 |
| clean ads wrongly flagged | 0.0 | 13.5 | 1.0 |
| flagged ads missed | 99.5 | 1.7 | 0.7 |
| exact rule set | 0.2 | 62.1 | 91.4 |
| rule micro F1 | 0.007 | 0.800 | 0.957 |
| condition F1 | 0.000 | 0.604 | 0.840 |
| evidence copied verbatim | 0.5 | 96.2 | 98.1 |
| evidence hits the gold span | 0.5 | 95.2 | 97.4 |
| rewrite passes the linter | 0.2 | 92.1 | 97.8 |

All values are percentages except the F1 scores. The full file is `results/final_v2_scores.json`.

How to read this table:

- The advertiser names in the test set were held out of training, and near-copies of training ads were removed. The test ads still come from the same generator as the training ads. These are in-distribution numbers.
- The fair baseline is the middle column: the same base model given the whole rulebook in its prompt. The base model with the short prompt does not know the output format at all.
- Strict score of the tuned model by advertiser type: doctor or clinic 95.7, healer 94.4, drug 88.6, food or supplement 83.7. By language: Hindi 93.3, Hinglish 90.2, English 87.7.
- Where the tuned model is worse than the rulebook baseline: it wrongly flags 2.6% of clean English ads against 0.0%, and it misses 2.6% of flagged food and supplement ads against 1.7%. On clean doctor and clinic ads both wrongly flag 2.9% in this run.
- The same notebook was run twice. The adapter's numbers were identical. The rulebook baseline kept the same overall strict score and its other overall metrics moved by up to 1.5 points. Single slices moved more, by up to 3.2 points (clean Hinglish ads wrongly flagged, 15.6 against 18.8). The table shows the run of the public notebook, and both runs are in the results file.

### Challenge set, 60 ads

<!-- challenge-results -->
60 ads written directly for testing, in styles the generator rarely produced: wall-painting shorthand, teleshopping, classifieds and influencer captions. They follow claim patterns that ASCI and the CCPA report often, they use only the advertiser names held out for test, and none is a near-copy of a training row.

| metric | base model, short prompt | base model, full rulebook prompt | AdRekha, short prompt |
|---|---|---|---|
| strict score | 0.0 | 68.3 | 86.7 |
| valid JSON | 0.0 | 100.0 | 100.0 |
| verdict accuracy | 0.0 | 95.0 | 100.0 |
| verdict macro F1 | 0.000 | 0.781 | 1.000 |
| clean ads wrongly flagged | 0.0 | 6.7 | 0.0 |
| flagged ads missed | 100.0 | 0.0 | 0.0 |
| exact rule set | 0.0 | 71.7 | 86.7 |
| rule micro F1 | 0.000 | 0.828 | 0.906 |
| condition F1 | 0.000 | 0.800 | 0.714 |
| evidence copied verbatim | 0.0 | 100.0 | 100.0 |
| evidence hits the gold span | 0.0 | 100.0 | 100.0 |
| rewrite passes the linter | 0.0 | 77.8 | 100.0 |

All values are percentages except the F1 scores. The full file is `results/challenge_scores.json`.

How to read this table:

- The set is small: one ad is 1.7 points. The adapter gets 52 of 60 ads fully right, the rulebook baseline 41.
- The ads and their labels were written on the project side with the rule list in view. No independent person labelled them.
- The adapter is worse than the rulebook baseline on one metric here: condition F1, 0.714 against 0.800.
- Strict score of the adapter by advertiser type: food or supplement 93.3, healer 90.0, doctor or clinic 86.7, drug 80.0. By language: Hindi 89.5, English 87.0, Hinglish 83.3.
- Compared with the main test set, the adapter drops from 90.0 to 86.7 strict and the rulebook baseline rises from 60.0 to 68.3. The gap between them is smaller on these ads than on generated ones.
<!-- /challenge-results -->

### Comparison with other open models

Four other open, ungated instruct models were run on the same two test files. Each one got the full rulebook in its prompt, with the same code and settings as the rulebook baseline above, on a Kaggle T4 x2 GPU. The base model row is that same baseline. AdRekha gets only the short prompt.

| model | parameters | strict, test set | strict, challenge set | clean ads wrongly flagged, test set | flagged ads missed, test set |
|---|---|---|---|---|---|
| AdRekha | 4B + LoRA | 90.0 | 86.7 | 1.0 | 0.7 |
| Qwen3.5 4B (base model) | 4B | 60.0 | 68.3 | 13.5 | 1.7 |
| [Gemma 4 E4B](https://huggingface.co/google/gemma-4-E4B-it) | 8.0B | 66.4 | 61.7 | 0.0 | 15.1 |
| [Qwen3.5 9B](https://huggingface.co/Qwen/Qwen3.5-9B) | 9.7B | 57.6 | 61.7 | 6.2 | 3.8 |
| [Ministral 3 8B](https://huggingface.co/mistralai/Ministral-3-8B-Instruct-2512-BF16) | 8.9B | 47.3 | 50.0 | 28.1 | 3.6 |
| [Phi-4-mini](https://huggingface.co/microsoft/Phi-4-mini-instruct) | 3.8B | 19.3 | 23.3 | 28.1 | 5.0 |

All values are percentages. Lower is better for clean ads wrongly flagged and flagged ads missed. Every metric and slice is in `results/open_models_scores.json`, and the notebook is `notebooks/adrekha_compare_open_models.ipynb`.

How to read this table:

- AdRekha has the best strict score on both files. It was trained on ads from the same generator as the test set and the other models were not, so the challenge set is the fairer check. That set has only 60 ads, so one ad is 1.7 points.
- With the rulebook prompt, Gemma 4 E4B beats AdRekha's own base model on the test set, 66.4 against 60.0. On the challenge set the base model is ahead of all four, with 68.3.
- Gemma 4 E4B flagged no clean ads in either file, against 1.0% for AdRekha on the test set, but it missed 15.1% of the flagged ads there.
- The Phi-4-mini and Ministral 3 model cards do not list Hindi as a supported language.
- Each of the four models was run once. Llama and Gemma 3 were left out because their official downloads are gated.

### Earlier pilot

On a pilot test set of 284 rows the first adapter was worse than the rulebook baseline: 45.1 strict against 55.3. That adapter was undertrained (about 20 optimiser steps). The pilot data predates the real-name checks below and is not released. Only its scores are kept, in `results/pilot_v0_scores.json`.

## Dataset

Dataset v2 has 2,925 training rows, 190 dev rows and 512 test rows. The dataset card in `cards/dataset_card.md` has the details. In short:

- Rows were generated with Adaption "Invent a Dataset", one job of 120 rows per fixed label, from the specifications that `scripts/make_batches.py` writes.
- Labels come from code, not from a model. `scripts/relabel.py` assigns the rules from the job's fixed label and from wording patterns, derives the conditions from the lexicon, and drops every row that fails `validate_row` in `adrekha/core.py`.
- No real people, companies or institutions. Every advertiser name is a coined name from a fixed pool. Rows that name a public figure or a known brand are dropped, and titled full names are reduced to title and surname.
- 50 rows for abortion claims (rule `DMR_3A`) were written directly, because the platform did not generate them.
- Whole advertiser names are held out for dev and test, so the test set uses names the model never saw.
- The challenge set in `data/challenge/` is test only.

## How the Adaption tools were used

**Invent a Dataset.** All generated rows. One job per label keeps the label known in advance, so code can check each row against it.

**Adaptive Data.** It was run on the training split, and its effect on the labels was measured with `scripts/check_adapted.py`. Without a blueprint, 0.0% of rows kept their full label set. With an output-contract blueprint the verdict stayed inside the closed set on 100% of rows, but the full label set survived on only 16.2% (`results/adaptive_data_label_check.json`, measured on the pilot data). For a task whose labels are fixed by rule, the enhanced completions could not be used as training targets. The adapter is trained on the original completions.

**Visualize.** The audit question was how verdicts change between original and enhanced completions on the adapted v2 training set. Visualize reported that only 79 of the 522 clean rows (15.1%) stay clean after enhancement, while 274 move to needs-proof and 169 to rejection. Violations are stable: 2,100 of 2,173 stay violations. Training on the enhanced column would have taught the model to flag about 85% of clean ads. This confirmed the choice of the original column for dataset v2. The figures are the platform's own reading and are recorded in `results/visualize_audit.json`.

![Verdict shift between original and enhanced completions](docs/visualize_verdict_shift.png)

**AutoScientist.** Instruction tuning of Qwen3.5 4B with LoRA, on the "Original completion" column with both augmentation settings at 0. Two runs on dataset v2:

- The first run kept the platform's default recipe (rank 16, 1 epoch, learning rate 0.00001, about 20 steps). The result was a nearly untrained adapter. It was not released.
- The second run kept rank 32, alpha 64, 4 epochs, learning rate 0.00015 and dropout 0.05. The loss fell from about 1.2 to about 0.2. This is the released adapter.

The platform's own win rate was higher for the untrained adapter (31) than for the released one (17). Models were therefore chosen by `scripts/score.py` on the held-out test set, never by the platform win rate.

## Install and use

You need a GPU. A Kaggle notebook with a T4 x2 GPU and Internet on is an easy place to try it. Qwen3.5 needs a recent `transformers`, so install it from the main branch:

```bash
pip install -U "transformers @ git+https://github.com/huggingface/transformers.git@main" peft accelerate
```

There is nothing to download by hand. The full Python example in `cards/model_card.md` fetches the base model and the adapter (170 MB) on the first run. If you only want the adapter files:

```bash
hf download iadityavikram/adrekha
```

Two details matter when loading the adapter. Load the base model with `AutoModelForImageTextToText`: with the text-only class the LoRA weights do not attach and the output equals the base model. Turn thinking off in the chat template (`enable_thinking=False`): with thinking on, the model does not return valid JSON.

## Reproduce

Core code needs only the Python standard library, version 3.11 or newer.

```
python tests/test_core.py
python scripts/make_batches.py
python scripts/build_handwritten.py
python scripts/score.py --gold data/final_v2/test.jsonl --pred <predictions>.jsonl --breakdown
```

The raw platform exports are not published, because unfiltered rows can contain real names. The released files start from the cleaned dataset in `data/final_v2/`, so `scripts/relabel.py` and `scripts/assemble.py` document how it was built but cannot be re-run from this repository alone.

To score the models, open `notebooks/adrekha_eval_final_v2.ipynb` on Kaggle with a T4 x2 GPU and Internet on, attach the Kaggle model above as an input, and run all cells. The notebook carries the code and the test file, downloads the base model, runs both baselines and the adapter, and prints every metric. To score another file:

```
python scripts/build_notebook.py --template notebooks/adrekha_eval_final_v2.ipynb --out <notebook> --test <file> --run-base --adapter-match adre
```

The comparison notebook, `notebooks/adrekha_compare_open_models.ipynb`, needs no attached model. `scripts/build_compare_notebook.py` rebuilds it.

## Limits

- The rule list is a developer's reading of the four public texts. It has not been reviewed by a lawyer.
- The main test set is in-distribution, as explained above. The challenge set is small and was written on the project side, with no independent labeller.
- `doctor_clinic` covers allopathic doctors and hospitals under the NMC guidelines. Dentists, AYUSH practitioners and physiotherapists are out of scope.
- The advertiser type is given in the input. The model does not decide whether a product is legally a drug or a food.
- `DMR_3A` covers miscarriage claims only. Contraceptive advertisements are exempt from that clause by notification S.O. 282 of 1961 and are out of scope.
- Conditions are found with a word list in English, Hinglish and Hindi. A condition named in other words is missed. Four conditions have very few training rows: gangrene, lupus, pleurisy and sexual impotence.
- The rewrite check is a word list. It catches a repeated claim, not every paraphrase of one.
- Text only. No images, audio or video.

## Citation

```bibtex
@misc{singh2026adrekha,
  title  = {AdRekha: screening Indian health and wellness advertisements},
  author = {Singh, Aditya Vikram},
  year   = {2026},
  url    = {https://huggingface.co/iadityavikram/adrekha}
}
```

## Licence

Apache-2.0, see `LICENSE`. The base model `Qwen/Qwen3.5-4B` is also Apache-2.0, and `NOTICE` has its attribution.

Author: Aditya Vikram Singh, Webneco Infotech.

---

If AdRekha is useful to you, please give this repo a star. It helps other people find it.
