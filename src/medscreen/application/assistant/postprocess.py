"""Checks and fixes applied to the raw LLM text."""
import json
import re
from dataclasses import asdict

from medscreen.application.assistant.prompts import NO_ANSWER_PHRASE
from medscreen.domain.assistant import Passage
from medscreen.domain.triage import CaseCard

CJK = re.compile(r"[　-〿㐀-䶿一-鿿＀-￯]")  # Chinese characters and punctuation
_CITATION = re.compile(r"\[(\d+(?:\s*[,–-]\s*\d+)*)\]")  # [1], [3, 4], [2-4]
_NO_ANSWER = re.compile(rf"\s*(?:{NO_ANSWER_PHRASE}|В документах нет ответа на этот вопрос)\.?", re.IGNORECASE)


def strip_thinking(text: str) -> str:
    """Removes the "thoughts" of reasoning models such as Qwen3."""
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)
    return text.replace("<think>", "").replace("</think>", "").strip()


def cut_at_cjk(text: str) -> str:
    match = CJK.search(text)
    return text[:match.start()].rstrip(" ,，") + "…" if match else text


def says_no_answer(text: str) -> bool:
    return bool(_NO_ANSWER.search(text))


def drop_false_no_answer(text: str, n_passages: int) -> str:
    """Small models sometimes add "no answer" after a perfectly good answer with references."""
    if citations(text, n_passages) and says_no_answer(text):
        return _NO_ANSWER.sub("", text).strip()
    return text


def citations(text: str, n_passages: int) -> list[int]:
    numbers: set[int] = set()
    for group in _CITATION.findall(text):
        for part in re.split(r"\s*,\s*", group):
            ends = [int(x) for x in re.split(r"\s*[–-]\s*", part)]  # "2-4" -> [2, 4], "3" -> [3]
            first, last = min(ends), min(max(ends), n_passages)
            numbers.update(range(max(first, 1), last + 1))
    return sorted(numbers)


def _numbers(text: str) -> set[str]:
    text = _CITATION.sub(" ", text)
    text = re.sub(r"(?m)^\s*\d+[.)]\s", " ", text)  # list numbering
    return {n.replace(",", ".") for n in re.findall(r"\d+(?:[.,]\d+)?", text)}


def _percentages(card: CaseCard) -> set[str]:
    """A probability of 0.443 may be written as 44% or 44.3%."""
    values = [card.eye.prob_referable, card.eye.confidence] if card.eye else []
    if card.ml:
        values += [card.ml.risk] + [w.risk_after for w in card.ml.what_if]
    return {text for v in values if v is not None for text in (str(round(v * 100)), f"{v * 100:.1f}")}


def unverified_numbers(text: str, passages: list[Passage], card: CaseCard | None) -> list[str]:
    """Numbers that are neither in the sources nor in the card: possibly made up by the LLM."""
    allowed = _numbers(" ".join(p.text for p in passages))
    if card:
        allowed |= _numbers(json.dumps(asdict(card), ensure_ascii=False)) | _percentages(card)
    return sorted(n for n in _numbers(text) - allowed if not (n.isdigit() and int(n) <= 10))
