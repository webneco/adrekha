"""Run a model over a test file and write raw outputs for scripts/score.py.

Needs a GPU. Written for a Kaggle notebook (T4 or P100).

    pip install -U "transformers @ git+https://github.com/huggingface/transformers.git@main" peft accelerate

    # weak baseline: base model, same short prompt the tuned model gets
    python scripts/predict.py --model Qwen/Qwen3.5-4B --test data/final/test.jsonl --out preds/base_short.jsonl
    # strong baseline: base model with the whole rulebook in the system prompt
    python scripts/predict.py --model Qwen/Qwen3.5-4B --mode rulebook --test data/final/test.jsonl --out preds/base_rulebook.jsonl
    # tuned model (merged weights, or a LoRA adapter on top of the base)
    python scripts/predict.py --model <hf-user>/adrekha-qwen3.5-4b --test data/final/test.jsonl --out preds/tuned.jsonl
    python scripts/predict.py --model Qwen/Qwen3.5-4B --adapter <hf-user>/adrekha-lora --test ... --out ...

Then: python scripts/score.py --gold data/final/test.jsonl --pred preds/base_short.jsonl --pred preds/base_rulebook.jsonl --pred preds/tuned.jsonl
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from adrekha.rulebook import rulebook_text  # noqa: E402


def messages_for(prompt: str, mode: str) -> list[dict]:
    if mode == "rulebook":
        return [{"role": "system", "content": rulebook_text()}, {"role": "user", "content": prompt}]
    return [{"role": "user", "content": prompt}]


def render(tok, msgs: list[dict], thinking: bool = False) -> str:
    """Chat template. Thinking is off unless asked for, where the template supports the flag."""
    try:
        return tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True, enable_thinking=thinking)
    except TypeError:
        return tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)


def load_model(name: str, adapter: str | None, four_bit: bool):
    import torch
    import transformers
    from transformers import AutoTokenizer

    # The Mistral tokenizer files ship a wrong split pattern; transformers fixes it on request.
    tok = AutoTokenizer.from_pretrained(name, **({"fix_mistral_regex": True} if "mistral" in name.lower() else {}))
    if adapter:
        # Use the tokenizer and chat template the adapter was trained with, when it ships them.
        try:
            tuned_tok = AutoTokenizer.from_pretrained(adapter)
            same = (tuned_tok.chat_template or "") == (tok.chat_template or "")
            print(f"adapter tokenizer loaded; chat template same as base: {same}; vocab {len(tuned_tok)} vs {len(tok)}", flush=True)
            if tuned_tok.chat_template:
                tok = tuned_tok
        except Exception as e:
            print("adapter tokenizer not used:", repr(e)[:200], flush=True)
    tok.padding_side = "left"
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    kwargs = {"device_map": "auto", "torch_dtype": torch.float16}
    if four_bit:
        from transformers import BitsAndBytesConfig
        kwargs["quantization_config"] = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_compute_dtype=torch.float16)
    # A LoRA adapter trained on the full image-text model only fits that class: its
    # weight names include the language-model prefix that the text-only class lacks.
    order = ("AutoModelForImageTextToText", "AutoModelForCausalLM")
    model, last = None, None
    for cls in order:
        try:
            model = getattr(transformers, cls).from_pretrained(name, **kwargs)
            print("loaded with", cls, flush=True)
            break
        except Exception as e:  # the right class depends on the transformers version
            last = e
    if model is None:
        raise last
    if adapter:
        import os
        from peft import PeftModel
        model = PeftModel.from_pretrained(model, adapter)
        state = model.state_dict()
        lora_b = [k for k in state if "lora_B" in k]
        live = sum(1 for k in lora_b if float(state[k].abs().sum()) > 0)
        print(f"adapter check: {live} of {len(lora_b)} lora_B tensors are non-zero", flush=True)
        path = os.path.join(adapter, "adapter_model.safetensors")
        if os.path.isfile(path):
            from safetensors import safe_open
            with safe_open(path, "pt") as f:
                keys = list(f.keys())
            print(f"adapter file: {len(keys)} tensors, e.g. {keys[0]}", flush=True)
            print("model key e.g.", lora_b[0] if lora_b else "none", flush=True)
        if live == 0:
            raise RuntimeError("adapter weights were not applied: every lora_B tensor is zero")
    model.eval()
    return tok, model


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--adapter")
    ap.add_argument("--test", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--mode", choices=["short", "rulebook"], default="short")
    ap.add_argument("--batch-size", type=int, default=8)
    ap.add_argument("--max-new-tokens", type=int, default=400)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--four-bit", action="store_true")
    ap.add_argument("--thinking", action="store_true", help="leave the template's thinking mode on")
    args = ap.parse_args()

    import torch

    rows = [json.loads(line) for line in args.test.read_text(encoding="utf-8").splitlines() if line.strip()]
    if args.limit:
        rows = rows[: args.limit]
    done = set()
    if args.out.exists():  # resume after a notebook restart
        done = {json.loads(line)["prompt"] for line in args.out.read_text(encoding="utf-8").splitlines() if line.strip()}
    todo = [r for r in rows if r["prompt"] not in done]
    print(f"{len(rows)} rows, {len(done)} already done, {len(todo)} to run, mode {args.mode}")
    if not todo:
        return 0

    tok, model = load_model(args.model, args.adapter, args.four_bit)
    todo.sort(key=lambda r: len(r["prompt"]))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    start = time.time()
    with open(args.out, "a", encoding="utf-8") as f:
        for i in range(0, len(todo), args.batch_size):
            batch = todo[i: i + args.batch_size]
            texts = [render(tok, messages_for(r["prompt"], args.mode), args.thinking) for r in batch]
            # The chat template already wrote the special tokens, so none are added here.
            enc = tok(texts, return_tensors="pt", padding=True, add_special_tokens=False).to(model.device)
            with torch.no_grad():
                out = model.generate(**enc, max_new_tokens=args.max_new_tokens, do_sample=False,
                                     pad_token_id=tok.pad_token_id)
            for r, ids in zip(batch, out):
                text = tok.decode(ids[enc["input_ids"].shape[1]:], skip_special_tokens=True).strip()
                f.write(json.dumps({"prompt": r["prompt"], "output": text, "model": args.model,
                                    "adapter": args.adapter, "mode": args.mode}, ensure_ascii=False) + "\n")
            f.flush()
            n = min(i + args.batch_size, len(todo))
            print(f"{n}/{len(todo)}  {(time.time() - start) / n:.1f}s per row", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
