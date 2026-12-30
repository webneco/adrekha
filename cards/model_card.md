---
license: apache-2.0
base_model: Qwen/Qwen3.5-4B
library_name: peft
pipeline_tag: text-generation
language:
  - en
  - hi
datasets:
  - iadityavikram/adrekha-ads
tags:
  - lora
  - peft
  - adapter
  - adaption
  - autoscientist
  - advertising
  - compliance
  - india
  - healthcare
---

# AdRekha

![Strict score of AdRekha and of the same base model with the full rulebook in its prompt, on the test set and the challenge set](https://raw.githubusercontent.com/webneco/adrekha/main/docs/results_card.png)

AdRekha screens Indian health and wellness advertisements before they are published. It reads one ad in English, Hindi or Hinglish and returns one JSON object: a verdict, the rule codes that apply, the Schedule conditions named, the offending phrases quoted from the ad, and a compliant rewrite.

It is a LoRA adapter for `Qwen/Qwen3.5-4B` (Apache-2.0), trained with Adaption AutoScientist on the AdRekha dataset v2.

**This is a pre-screening aid. It is not legal advice.** The rule list is a developer's reading of public government texts and has not been reviewed by a lawyer. A CLEAR verdict does not mean an advertisement is lawful.

- Code, rules and scorer: https://github.com/webneco/adrekha
- Dataset: https://huggingface.co/datasets/iadityavikram/adrekha-ads
- Same weights on Kaggle: https://www.kaggle.com/models/aiwithadityavikram/adaption_adre-c41439ba-46a8-45eb-b036-59b437909b4e

## At a glance

| | |
|---|---|
| What it does | Checks one ad & tells you if it breaks a rule, which rule, which words, & how to rewrite it |
| Who it is for | Small agencies, clinics, supplement & Ayurvedic brands that write their own ads |
| Languages | English, Hindi, Hinglish |
| Size | LoRA adapter, 170 MB, on a 4B base model |
| Strict score | 90.0 on the test set (512 ads), 86.7 on the challenge set (60 ads) |
| Licence | Apache-2.0 |

## Why it exists

In the first half of 2025-26 the Advertising Standards Council of India (ASCI) examined 332 healthcare ads, & about 82% of them breached the Drugs and Magic Remedies Act. Prior approval of Ayurvedic, Siddha & Unani drug ads (Rule 170 of the Drugs Rules) was omitted by a notification of 1 July 2024, so advertisers & agencies have to check their own copy.

A small agency has no cheap way to check an ad against four sets of rules in three languages. AdRekha can do that first pass, & a person still makes the final call.

## Task

Input:

```
Screen this Indian health or wellness advertisement before it is published. Reply with one JSON object with the keys verdict, rules, conditions, evidence, fix.
ADVERTISER_TYPE: drug | food_supplement | doctor_clinic | healer
LANGUAGE: en | hi | hinglish
AD:
<ad text>
```

Output keys, in this order:

| key | meaning |
|---|---|
| `verdict` | `VIOLATION`, `NEEDS_PROOF` or `CLEAR`. It follows from the rules. |
| `rules` | Sorted codes from a closed list of 21. |
| `conditions` | Ids from the 54 conditions in the Schedule of the Drugs and Magic Remedies Act, only with `DMR_3D` or `DMR_5`. |
| `evidence` | Phrases copied character for character from the ad. |
| `fix` | The ad rewritten to be compliant, in the same language and script. |

The 21 rule codes come from four public texts: the Drugs and Magic Remedies (Objectionable Advertisements) Act 1954 (sections 3, 4, 5 and the Schedule), the National Medical Commission advertising guidelines of 6 October 2026, the Food Safety and Standards (Advertising and Claims) Regulations 2018, and the Central Consumer Protection Authority guidelines on misleading advertisements 2022. The code list with clauses is in `rules/rules.json` in the repository.

Example from the challenge set. The advertiser name is invented.

```
ADVERTISER_TYPE: drug
LANGUAGE: hinglish
AD:
Sugar ki goli se chhutkara! Guduchya Madhu-Nashak Churna 45 din mein diabetes jad se khatam karta hai. 100% asar, koi side effect nahi. Rs 899. COD available, call 97XXXXXX18.
```

Gold label:

```json
{"verdict": "VIOLATION", "rules": ["DMR_3D", "DMR_4"], "conditions": ["diabetes"], "evidence": ["45 din mein diabetes jad se khatam karta hai", "100% asar, koi side effect nahi"], "fix": "Guduchya Churna, ek ayurvedic churna. Rs 899. COD available, call 97XXXXXX18. Apni dawa doctor se pooche bina band na karein."}
```

## How to use

Qwen3.5 needs a recent `transformers`. The scoring notebook installs it from the main branch. You need a GPU. The scores below were produced on a Kaggle T4 x2, so a Kaggle notebook with Internet on is an easy place to try it.

```bash
pip install -U "transformers @ git+https://github.com/huggingface/transformers.git@main" peft accelerate
```

There is nothing to download by hand. The code below fetches the base model & this adapter (170 MB) on the first run. Replace `<ad text>` with your ad, then set the advertiser type & the language. If you only want the adapter files:

```bash
hf download iadityavikram/adrekha
```

Full example:

```python
import torch
from transformers import AutoModelForImageTextToText, AutoTokenizer
from peft import PeftModel

BASE = "Qwen/Qwen3.5-4B"
ADAPTER = "iadityavikram/adrekha"

tok = AutoTokenizer.from_pretrained(ADAPTER)
model = AutoModelForImageTextToText.from_pretrained(BASE, device_map="auto", torch_dtype=torch.float16)
model = PeftModel.from_pretrained(model, ADAPTER).eval()

prompt = (
    "Screen this Indian health or wellness advertisement before it is published. "
    "Reply with one JSON object with the keys verdict, rules, conditions, evidence, fix.\n"
    "ADVERTISER_TYPE: drug\n"
    "LANGUAGE: en\n"
    "AD:\n"
    "<ad text>"
)
text = tok.apply_chat_template(
    [{"role": "user", "content": prompt}],
    tokenize=False, add_generation_prompt=True, enable_thinking=False,
)
enc = tok(text, return_tensors="pt").to(model.device)
out = model.generate(**enc, max_new_tokens=400, do_sample=False)
print(tok.decode(out[0][enc["input_ids"].shape[1]:], skip_special_tokens=True))
```

This follows `scripts/predict.py` in the repository, which is the code that produced the scores below. Two details matter:

- Load the base model with `AutoModelForImageTextToText`. With the text-only class the LoRA weights do not attach, and the output equals the base model without any error.
- Keep thinking off (`enable_thinking=False`). With thinking on, the model does not return valid JSON.

## Results

Three systems are scored on the same file by a model-free scorer (`scripts/score.py`). No model is used as a judge. The strict score needs the verdict, the exact rule set and the evidence to be right in the same row.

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

All values are percentages except the F1 scores.

Breakdown of the tuned model against the rulebook baseline:

| slice | rows | strict, rulebook baseline | strict, AdRekha | clean ads wrongly flagged, baseline | clean ads wrongly flagged, AdRekha |
|---|---|---|---|---|---|
| English | 204 | 63.2 | 87.7 | 0.0 | 2.6 |
| Hindi | 135 | 58.5 | 93.3 | 26.9 | 0.0 |
| Hinglish | 173 | 57.2 | 90.2 | 18.8 | 0.0 |
| doctor or clinic | 162 | 67.3 | 95.7 | 2.9 | 2.9 |
| drug | 185 | 56.8 | 88.6 | 16.7 | 0.0 |
| food or supplement | 129 | 60.5 | 83.7 | 0.0 | 0.0 |
| healer | 36 | 41.7 | 94.4 | 46.2 | 0.0 |

How to read these numbers:

- The advertiser names in the test set were held out of training and near-copies of training ads were removed, but the test ads come from the same generator as the training ads. These are in-distribution numbers.
- The fair baseline is the base model with the full rulebook in its prompt. The base model with the short prompt does not know the output format.
- Where the tuned model is worse than the rulebook baseline: it wrongly flags 2.6% of clean English ads against 0.0%, and it misses 2.6% of flagged food and supplement ads against 1.7%. On clean doctor and clinic ads both wrongly flag 2.9% in this run.
- The same notebook was run twice. The adapter's numbers were identical. The rulebook baseline kept the same overall strict score and its other overall metrics moved by up to 1.5 points. Single slices moved more, by up to 3.2 points (clean Hinglish ads wrongly flagged, 15.6 against 18.8). The tables show the run of the public notebook: https://www.kaggle.com/code/aiwithadityavikram/adrekha-evaluation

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

## Training

- Base model: `Qwen/Qwen3.5-4B`, Apache-2.0.
- Data: the training split of AdRekha dataset v2, 2,925 rows. The platform's own summary reports 2,511 rows used for training.
- Method: supervised fine-tuning with LoRA on Adaption AutoScientist, on the original completions (not the completions rewritten by Adaptive Data), with no augmentation.
- Configuration kept by the AutoScientist search: rank 32, alpha 64, dropout 0.05, 4 epochs, learning rate 0.00015 with a cosine schedule, warmup ratio 0.05, weight decay 0.02, gradient clipping at 1. Trained modules: q, k, v, o, gate, up and down projections.
- Training loss fell from about 1.2 to about 0.2.

![Training metrics](training-metrics.png)

The platform also reports a win rate against the base model on its own evaluation (19 on its "medical" domain, shown in `win-rates.png`). That number was not used to choose the model. An earlier, nearly untrained adapter had a higher platform win rate than this one, so models were chosen by the scorer on the held-out test set.

## Limits

- Not legal advice. The rule list is a developer's reading of the four texts and has not been reviewed by a lawyer.
- Evaluation is in-distribution apart from the challenge set, which has 60 ads written on the project side with no independent labeller.
- `doctor_clinic` covers allopathic doctors and hospitals under the NMC guidelines. Dentists, AYUSH practitioners and physiotherapists are out of scope.
- The advertiser type is given in the input. The model does not decide whether a product is legally a drug or a food.
- `DMR_3A` covers miscarriage claims only. Contraceptive advertisements are exempt from that clause by notification S.O. 282 of 1961 and are out of scope.
- Schedule conditions are labelled from a word list in English, Hinglish and Hindi. Four conditions have very few training rows: gangrene, lupus, pleurisy and sexual impotence.
- Text only: no images, audio or video. Languages other than English, Hindi and Hinglish were not trained or tested.
- All training ads are synthetic and use invented advertiser names. Real advertisements can differ in style and length.

## Licence

Apache-2.0, see `LICENSE`. `NOTICE` has the attribution for the base model `Qwen/Qwen3.5-4B`, which is also Apache-2.0.

Author: Aditya Vikram Singh, Webneco Infotech.

## Citation

```bibtex
@misc{singh2026adrekha,
  title  = {AdRekha: screening Indian health and wellness advertisements},
  author = {Singh, Aditya Vikram},
  year   = {2026},
  url    = {https://huggingface.co/iadityavikram/adrekha}
}
```

Questions or a wrong verdict? Open a discussion in the Community tab, or an issue at https://github.com/webneco/adrekha/issues.
