"""Scoring. Deterministic, no LLM judge, so re-grading costs nothing and never moves.

Two metrics, both reported:

  official  MultiHop-RAG's own qa_evaluate.py: correct when the prediction shares ANY word with the gold
            answer (`has_intersection`). Copied verbatim. It is lenient enough to game: "Yes no Insufficient
            information" would score on nearly every question.
  strict    normalized exact match on the short answer: case, punctuation and a leading "the" ignored. This
            is the headline number.

Evidence recall (no LLM at all) is scored on the full 2,556: the share of a question's gold articles that a
system's selected evidence contains.
"""
from __future__ import annotations

import re

_PUNCT = re.compile(r"[^\w\s]")


def has_intersection(prediction: str, gold: str) -> bool:  # verbatim from MultiHop-RAG qa_evaluate.py
    return bool(set(prediction.split()).intersection(gold.split()))


def official(pred: str, gold: str) -> bool:
    return has_intersection(pred.lower(), gold.lower())


def _n(s: str) -> str:
    s = _PUNCT.sub(" ", s.lower())
    s = re.sub(r"\s+", " ", s).strip()
    return s[4:] if s.startswith("the ") else s


def strict(pred: str, gold: str) -> bool:
    return _n(pred) == _n(gold)


def evidence_recall(selected_urls: set[str], gold_urls: list[str]) -> float | None:
    if not gold_urls:
        return None
    return sum(u in selected_urls for u in gold_urls) / len(gold_urls)
