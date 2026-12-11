"""Find invented pool names in an ad, in Latin or Devanagari script.

Every advertiser name in the dataset comes from a pool of coined names
(scripts/make_batches.py). Hindi ads often spell the same coined name in
Devanagari ("बालवेदा" for "Balveda"). This module maps both spellings to the
canonical pool name, so that such rows are kept and so that the held-out-names
split treats both spellings as one name.

Labelling only trusts rules/name_aliases.json, a table of Devanagari
spellings that were read and accepted by hand. The fuzzy matcher below
(transliterate, reduce to a coarse phonetic form, compare by edit distance)
only proposes candidates for that review, because it also matches ordinary
Hindi words such as स्वास्थ्य or शतावरी.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_batches import EXTRA_POOL, POOLS  # noqa: E402

# Devanagari healer titles are the same group as their Roman form.
ALIAS = {"बाबा जी": "Baba ji", "गुरु जी": "Guru ji", "पंडित जी": "Pandit ji", "महाराज जी": "Maharaj ji"}

CONS = {
    "क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "n", "च": "ch", "छ": "chh", "ज": "j", "झ": "jh", "ञ": "n",
    "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n", "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
    "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m", "य": "y", "र": "r", "ल": "l", "व": "v", "श": "sh",
    "ष": "sh", "स": "s", "ह": "h", "ळ": "l",
}
VOWELS = {"अ": "a", "आ": "a", "इ": "i", "ई": "i", "उ": "u", "ऊ": "u", "ऋ": "ri", "ए": "e", "ऐ": "ai", "ओ": "o",
          "औ": "au", "ऑ": "o", "ऍ": "e"}
MATRAS = {"ा": "a", "ि": "i", "ी": "i", "ु": "u", "ू": "u", "ृ": "ri", "े": "e", "ै": "ai", "ो": "o", "ौ": "au",
          "ॉ": "o", "ॅ": "e"}
VIRAMA, NUKTA, ANUSVARA, CHANDRABINDU, VISARGA = "्", "़", "ं", "ँ", "ः"


def to_latin(word: str) -> str:
    """Rough Devanagari to Latin transliteration, good enough for name matching."""
    out: list[str] = []
    chars = list(word)
    for i, ch in enumerate(chars):
        nxt = chars[i + 1] if i + 1 < len(chars) else ""
        if ch in CONS:
            out.append(CONS[ch])
            if nxt == NUKTA:
                nxt = chars[i + 2] if i + 2 < len(chars) else ""
            # inherent vowel unless a matra or virama follows; dropped at the end of the word
            if nxt and nxt not in MATRAS and nxt != VIRAMA:
                out.append("a")
        elif ch in VOWELS:
            out.append(VOWELS[ch])
        elif ch in MATRAS:
            out.append(MATRAS[ch])
        elif ch in (ANUSVARA, CHANDRABINDU):
            out.append("n")
    return "".join(out)


def phonetic(s: str) -> str:
    s = re.sub(r"[^a-z]", "", s.lower())
    for a, b in (("chh", "ch"), ("ph", "f"), ("kh", "k"), ("gh", "g"), ("th", "t"), ("dh", "d"), ("bh", "b"),
                 ("jh", "j"), ("sh", "s"), ("ck", "k"), ("q", "k"), ("x", "ks"), ("z", "j"), ("w", "v"),
                 ("ee", "i"), ("oo", "u"), ("aa", "a"), ("ai", "e"), ("au", "o"), ("y", "i")):
        s = s.replace(a, b)
    s = re.sub(r"c(?!h)", "k", s)
    return re.sub(r"(.)\1+", r"\1", s)


def skeleton(p: str) -> str:
    return re.sub(r"[aeiou]", "", p)


def edit(a: str, b: str) -> int:
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def close(dev_word: str, latin_name_word: str) -> bool:
    a, b = phonetic(to_latin(dev_word)), phonetic(latin_name_word)
    if len(b) < 5 or not a or a[0] != b[0]:
        return False
    limit = 1 if len(b) <= 6 else 2
    return edit(a, b) <= limit and edit(skeleton(a), skeleton(b)) <= 1


ROOT = Path(__file__).resolve().parents[1]
_ALIASES = json.loads((ROOT / "rules" / "name_aliases.json").read_text(encoding="utf-8"))
DEV_WORD = re.compile(r"[\u0900-\u0963\u0970-\u097F]+")


def _alias_hits(table: dict[str, list[str]], ad: str) -> set[str]:
    words = set(DEV_WORD.findall(ad))
    hits = set()
    for canonical, spellings in table.items():
        for sp in spellings:
            if (sp in ad) if " " in sp else (sp in words):
                hits.add(canonical)
    return hits


def pool_names(adv: str, ad: str) -> list[str]:
    """Canonical pool names that appear in the ad, in Latin script or a reviewed Devanagari spelling."""
    low = ad.lower()
    found = {ALIAS.get(n, n) for n in POOLS.get(adv, []) if n.lower() in low}
    found |= _alias_hits(_ALIASES.get(adv, {}), ad)
    return sorted(found)


def extra_pool_hit(batch: str, ad: str) -> bool:
    """True when the ad names a product from the batch's extra pool (either script)."""
    low = ad.lower()
    if any(n.lower() in low for n in EXTRA_POOL.get(batch, [])):
        return True
    table = {k: v for k, v in _ALIASES.get("extra", {}).items() if k in EXTRA_POOL.get(batch, [])}
    return bool(_alias_hits(table, ad))


def candidates(adv: str, ad: str, extra: list[str] | None = None) -> list[tuple[str, str]]:
    """(Devanagari word, pool name) pairs that look alike. For review only, never used for labelling."""
    firsts = [(n.split()[0], n) for n in list(POOLS.get(adv, [])) + list(extra or [])
              if re.fullmatch(r"[A-Za-z]+", n.split()[0]) and n.split()[0].lower() not in {"baba", "guru", "pandit", "maharaj"}]
    return [(w, n) for w in set(DEV_WORD.findall(ad)) if len(w) >= 4 for first, n in firsts if close(w, first)]
