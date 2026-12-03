"""Document assistant: what it finds and what it answers."""
from dataclasses import dataclass, field
from enum import StrEnum


class Language(StrEnum):
    ENGLISH = "en"
    RUSSIAN = "ru"
    KYRGYZ = "ky"


class AnswerStatus(StrEnum):
    OK = "ok"
    NO_CONTEXT = "no_context"  # the documents have no answer: an honest "I don't know"
    REFUSED = "refused"  # prompt injection attempt
    GREETING = "greeting"
    EMPTY = "empty"


@dataclass(frozen=True)
class Passage:
    """A document fragment found by the search."""
    doc: str
    title: str
    page: int
    text: str
    score: float


@dataclass(frozen=True)
class Source(Passage):
    number: int  # the [n] used in the answer


@dataclass(frozen=True)
class Answer:
    status: AnswerStatus
    text: str
    language: Language
    sources: list[Source] = field(default_factory=list)
    cited: list[int] = field(default_factory=list)
    unverified_numbers: list[str] = field(default_factory=list)
