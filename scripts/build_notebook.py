"""Rebuild the code and data bundle inside a Kaggle scoring notebook.

The notebooks are self-contained: one cell holds a base64 zip with the
validator, the rules, the prediction and scoring scripts and the test file.
After any change to those files the bundle must be rebuilt, or the notebook
scores with stale rules. This script does that and sets the config cell.

Usage:
    python scripts/build_notebook.py --template notebooks/adrekha_eval_final_v2.ipynb \
        --out notebooks/adrekha_eval_final_v2.ipynb --test data/final_v2/test.jsonl --run-base
"""
from __future__ import annotations

import argparse
import base64
import io
import json
import re
import textwrap
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CODE = ["adrekha/core.py", "adrekha/rulebook.py", "rules/rules.json", "rules/schedule.json",
        "scripts/predict.py", "scripts/score.py"]


def bundle(tests: list[str]) -> str:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for rel in CODE + tests:
            z.write(ROOT / rel, rel)
    return "\n".join(textwrap.wrap(base64.b64encode(buf.getvalue()).decode("ascii"), 76))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--template", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--test", action="append", required=True, help="test file to bundle; the first one is scored")
    ap.add_argument("--run-base", action="store_true", help="also run the two base-model passes")
    ap.add_argument("--think-probe", type=int, default=0)
    ap.add_argument("--adapter-match", default="", help="part of the adapter path, when several models are attached")
    args = ap.parse_args()

    nb = json.loads(Path(args.template).read_text(encoding="utf-8"))
    done = {"config": False, "bundle": False, "score": False}
    for cell in nb["cells"]:
        src = "".join(cell["source"])
        if cell["cell_type"] == "code" and src.startswith("BASE = "):
            src = re.sub(r'TEST = "[^"]*".*', f'TEST = "{args.test[0]}"', src)
            src = re.sub(r"RUN_BASE = \w+", f"RUN_BASE = {args.run_base}", src)
            src = re.sub(r"THINK_PROBE = \d+", f"THINK_PROBE = {args.think_probe}", src)
            if "ADAPTER_MATCH" not in src:
                src = src.rstrip("\n") + '\nADAPTER_MATCH = ""   # part of the adapter path, needed when several models are attached\n'
            src = re.sub(r'ADAPTER_MATCH = "[^"]*"', f'ADAPTER_MATCH = "{args.adapter_match}"', src)
            done["config"] = True
        elif "hits = sorted(glob.glob(" in src and "ADAPTER_MATCH" not in src:
            src = src.replace(
                '    assert hits, "no adapter_config.json under /kaggle/input: attach the exported model as an input"\n',
                '    assert hits, "no adapter_config.json under /kaggle/input: attach the exported model as an input"\n'
                '    print("adapters found:", hits)\n'
                '    hits = [h for h in hits if ADAPTER_MATCH in h]\n'
                '    assert len(hits) == 1, "set ADAPTER_MATCH so that exactly one adapter is selected"\n')
        elif 'BUNDLE = """' in src:
            head, rest = src.split('BUNDLE = """', 1)
            tail = rest.split('"""', 1)[1]
            src = head + 'BUNDLE = """\n' + bundle(args.test) + '\n"""' + tail
            done["bundle"] = True
        elif 'run("scripts/score.py", "--gold", TEST, *flags, "--json", "results.json")' in src:
            src = src.replace('*flags, "--json", "results.json")', '*flags, "--breakdown", "--json", "results.json")')
            done["score"] = True
        elif '*flags, "--breakdown", "--json", "results.json")' in src:
            done["score"] = True
        cell["source"] = src.splitlines(keepends=True)
        if cell["cell_type"] == "code":
            cell["outputs"], cell["execution_count"] = [], None
    missing = [k for k, v in done.items() if not v]
    if missing:
        raise SystemExit(f"template cells not found: {missing}")
    Path(args.out).write_text(json.dumps(nb, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {args.out}  ({Path(args.out).stat().st_size / 1e6:.2f} MB)  test={args.test[0]}  run_base={args.run_base}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
