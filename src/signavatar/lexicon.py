"""Word-level sign lexicon: build entries from corpus units, merge, load/save.

The lexicon file (recordings/lexicon.json) maps a gloss to a time segment of
a recording. Legacy entries ({recording, start, end}) stay valid; corpus-built
entries add gloss/source/text metadata. Merging never clobbers existing
(possibly hand-annotated) entries unless overwrite is requested.
"""

from __future__ import annotations

import json
import statistics
from pathlib import Path

from signavatar.corpus import CorpusUnit

# glosses carrying annotation markers (hand switching, compounds, repeats)
# are not clean single signs — leave them out of the word lexicon
_MARKERS = set("→/;+~ ")

# corpus glosses carry sentence punctuation (「是，」「什麼？」) — strip it
_PUNCT = "，。？！?!,.、;；:：…「」『』()（）"


def clean_gloss(gloss: str) -> str:
    return gloss.strip().strip(_PUNCT)


def word_entries(unit: CorpusUnit, recording_name: str) -> dict[str, dict]:
    """One lexicon entry per clean gloss; repeated glosses take the
    occurrence whose duration is closest to the median (a typical token,
    not a clipped or dragged-out one)."""
    occurrences: dict[str, list[tuple[int, int, str]]] = {}
    for sentence in unit.sentences:
        for w in sentence.words:
            gloss = clean_gloss(w.gloss)
            if not gloss or any(ch in _MARKERS for ch in gloss):
                continue
            if w.t2_ms <= w.t1_ms:
                continue
            occurrences.setdefault(gloss, []).append((w.t1_ms, w.t2_ms, sentence.text))

    entries: dict[str, dict] = {}
    for gloss, occs in occurrences.items():
        median = statistics.median(t2 - t1 for t1, t2, _ in occs)
        t1, t2, text = min(occs, key=lambda o: abs((o[1] - o[0]) - median))
        entries[gloss] = {
            "recording": recording_name,
            "start": round(t1 / 1000, 3),
            "end": round(t2 / 1000, 3),
            "gloss": gloss,
            "source": f"moc:{unit.uuid}",
            "text": text,
        }
    return entries


def sentence_pairs(unit: CorpusUnit) -> list[dict]:
    """中文↔gloss parallel pairs (LLM few-shot material). Marked glosses pass
    through unchanged — examples show real corpus annotation. Every pair
    records its provenance (source unit uuid)."""
    pairs = []
    for s in unit.sentences:
        glosses = [g for g in (clean_gloss(g) for g in s.glosses) if g]
        if s.text.strip() and glosses:
            pairs.append({"text": s.text, "glosses": glosses, "source": f"moc:{unit.uuid}"})
    return pairs


def merge_pairs(existing: list[dict], new: list[dict]) -> list[dict]:
    """Append new pairs, deduped by text; first occurrence wins."""
    seen = {p["text"] for p in existing}
    merged = list(existing)
    for p in new:
        if p["text"] not in seen:
            merged.append(p)
            seen.add(p["text"])
    return merged


def merge_lexicon(existing: dict, new: dict, overwrite: bool = False) -> tuple[dict, int]:
    """Merge new entries into existing; returns (merged, added_or_replaced)."""
    merged = dict(existing)
    changed = 0
    for name, entry in new.items():
        if name in merged and not overwrite:
            continue
        merged[name] = entry
        changed += 1
    return merged, changed


def load_pairs(path: str | Path) -> list[dict]:
    path = Path(path)
    if not path.is_file():
        return []
    return json.loads(path.read_text(encoding="utf-8"))


def save_pairs(pairs: list[dict], path: str | Path) -> None:
    Path(path).write_text(json.dumps(pairs, ensure_ascii=False, indent=1), encoding="utf-8")


def load_lexicon(path: str | Path) -> dict:
    path = Path(path)
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def save_lexicon(lex: dict, path: str | Path) -> None:
    Path(path).write_text(json.dumps(lex, ensure_ascii=False, indent=1), encoding="utf-8")
