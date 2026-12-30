"""Build the Kaggle notebook that scores other open models with the full rulebook prompt.

Same code, same prompt and same settings as the rulebook baseline in
notebooks/adrekha_eval_final_v2.ipynb: scripts/predict.py --mode rulebook,
batch size 8, greedy decoding, half precision, thinking off where the chat
template has that switch.

Usage:
    python scripts/build_compare_notebook.py --out notebooks/adrekha_compare_open_models.ipynb
    python scripts/build_compare_notebook.py --out <notebook> --limit 8     # quick check of every model
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from build_notebook import bundle

MODELS = {
    "gemma_4_e4b": "google/gemma-4-E4B-it",
    "phi_4_mini": "microsoft/Phi-4-mini-instruct",
    "ministral_3_8b": "mistralai/Ministral-3-8B-Instruct-2512-BF16",
    "qwen3_5_9b": "Qwen/Qwen3.5-9B",
}
TESTS = {"final_v2": "data/final_v2/test.jsonl", "challenge": "data/challenge/challenge.jsonl"}

INTRO = """# AdRekha: comparison with other open models

Runs open, ungated instruct models on the two AdRekha test files. Every model gets the full rulebook as its system prompt, the same way the rulebook baseline is run in the main scoring notebook. Scoring is done in code by `scripts/score.py`; no model is used as a judge. Needs a T4 x2 GPU and Internet on."""

SETUP = """import subprocess, sys, os, io, json, base64, shutil, time, zipfile
print(subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-U",
    "transformers @ git+https://github.com/huggingface/transformers.git@main", "accelerate", "peft"],
    capture_output=True, text=True).stderr[-800:])
import torch, transformers
# With mistral-common installed, transformers would encode the rendered Mistral prompt as plain text.
subprocess.run([sys.executable, "-m", "pip", "uninstall", "-q", "-y", "mistral-common"])
print("torch", torch.__version__, "transformers", transformers.__version__, "gpus", torch.cuda.device_count())
os.environ["HF_HOME"] = "/tmp/hf"   # model files stay out of the notebook output"""

UNPACK = '''BUNDLE = """
{bundle}
"""
os.makedirs("/kaggle/working/adrekha", exist_ok=True)
zipfile.ZipFile(io.BytesIO(base64.b64decode(BUNDLE))).extractall("/kaggle/working/adrekha")
os.chdir("/kaggle/working/adrekha")
for t in TESTS.values():
    print(t, sum(1 for _ in open(t, encoding="utf-8")), "rows")'''

RUN = """def run(*args):
    cmd = [sys.executable, *args]
    print("$", " ".join(cmd), flush=True)
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    for line in p.stdout:
        if not line.startswith(("Loading checkpoint", "Loading weights", "Fetching")):
            print(line, end="", flush=True)
    if p.wait() != 0:
        raise RuntimeError("step failed: " + " ".join(args))

failed = {}
for name, model in MODELS.items():
    start = time.time()
    try:
        for test, path in TESTS.items():
            run("scripts/predict.py", "--model", model, "--mode", "rulebook", "--test", path, "--batch-size", str(BATCH),
                *(["--limit", str(LIMIT)] if LIMIT else []), "--out", f"preds/{test}/{name}.jsonl")
            for line in list(open(f"preds/{test}/{name}.jsonl", encoding="utf-8"))[:2]:
                print("PRED:", json.loads(line)["output"][:600].replace("\\n", " "))
    except Exception as e:   # one model that does not run must not stop the others
        failed[name] = repr(e)
        print("FAILED", name, repr(e))
    shutil.rmtree("/tmp/hf", ignore_errors=True)
    print(f"{name}: {time.time() - start:.0f}s", flush=True)
print("failed:", failed)"""

SCORE = """for test, path in TESTS.items():
    gold = path
    if LIMIT:
        gold = f"gold_{test}.jsonl"
        open(gold, "w", encoding="utf-8").writelines(list(open(path, encoding="utf-8"))[:LIMIT])
    flags = [x for name in MODELS if name not in failed for x in ("--pred", f"preds/{test}/{name}.jsonl")]
    if flags:
        print("=====", test)
        run("scripts/score.py", "--gold", gold, *flags, "--breakdown", "--json", f"results_{test}.json")"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--limit", type=int, default=0, help="rows per test file, 0 for all")
    ap.add_argument("--only", action="append", choices=list(MODELS), help="run only this model, can be repeated")
    args = ap.parse_args()
    models = {k: v for k, v in MODELS.items() if not args.only or k in args.only}
    config = (f"MODELS = {json.dumps(models, indent=4)}\nTESTS = {json.dumps(TESTS, indent=4)}\n"
              f"BATCH = 8\nLIMIT = {args.limit}   # rows per test file, 0 for all")
    sources = [config, SETUP, UNPACK.replace("{bundle}", bundle(list(TESTS.values()))), RUN, SCORE]
    cells = [{"cell_type": "markdown", "metadata": {}, "source": INTRO.splitlines(keepends=True)}]
    cells += [{"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [],
               "source": s.splitlines(keepends=True)} for s in sources]
    nb = {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                                       "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}
    args.out.write_text(json.dumps(nb, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {args.out}  models={list(models)}  limit={args.limit}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
