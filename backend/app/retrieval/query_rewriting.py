"""Opt-in query preparation. Context is a search hint, never paper evidence."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
import re

MAX_MESSAGES = 6
MAX_TOPIC = 320
MAX_TITLE = 180


@dataclass(frozen=True)
class PaperContext:
    paper_id: str
    title: str = ""
    filename: str = ""


@dataclass(frozen=True)
class Turn:
    role: str
    content: str
    paper_ids: tuple[str, ...]


@dataclass(frozen=True)
class QueryPlan:
    original: str
    retrieval_query: str | None
    paper_ids: tuple[str, ...]
    reason: str
    clarification: str | None = None


# Restrict any optional disambiguator to a position in the supplied user turns.
TopicSelector = Callable[[str, tuple[str, ...]], int | None]

_PAPER = re.compile(
    r"\b(?:this|that|the selected) (?:paper|study|article)\b|"
    r"^(?:what|which) (?:are|were|is|was) (?:the )?(?:main |key )?"
    r"(?:findings|results|methodology|limitations|conclusions|contributions)\s*[?.!]*$",
    re.I,
)
_REFERENCE = re.compile(
    r"\b(?:it|its|they|their|them|those|these|that (?:method|result|approach|finding|tool)"
    r"|the (?:previous|same) (?:method|result|approach|finding|tool)s?)\b|"
    r"^(?:explain|expand on|elaborate on|describe) (?:that|this)\b|"
    r"^(?:what|how) about\b", re.I,
)
_ORDINAL = re.compile(r"\b(?:the )?(first|second|third) (?:point|item|method)\b", re.I)
_AMBIGUOUS = re.compile(r"\b(?:compare|versus|vs\.?|or)\b", re.I)


def rewrite_query(
    question: str, papers: Sequence[PaperContext], history: Sequence[Turn] = (),
    *, select_topic: TopicSelector | None = None,
) -> QueryPlan:
    """Accept oldest-first scoped messages. Never copy assistant prose into search."""
    scope = tuple(dict.fromkeys(p.paper_id for p in papers if p.paper_id))
    q = question.strip()

    def clarify(reason):
        return QueryPlan(question, None, scope, reason,
                         "Which paper, method or result do you mean?")

    if not q or not scope:
        return clarify("missing_question_or_scope")
    ordinal = _ORDINAL.search(q)
    paper_ref = _PAPER.search(q)
    reference = _REFERENCE.search(q)
    # An explicit subject before a possessive can already bind it locally.
    if reference and reference[0].lower() in {"its", "their", "it"} and any(
        p.title.strip() and p.title.strip().casefold() in q[:reference.start()].casefold()
        for p in papers
    ):
        reference = None
    if not (paper_ref or ordinal or reference):
        return QueryPlan(question, question, scope, "standalone")
    if len(scope) != 1:
        return clarify("ambiguous_paper")
    paper = next(p for p in papers if p.paper_id == scope[0])
    label = (paper.title.strip() or paper.filename.strip())[:MAX_TITLE]
    topics = []
    for turn in reversed(history[-MAX_MESSAGES:]):
        if turn.role != "user":
            continue
        # A scope switch or truncated topic must not revive an older referent.
        text = turn.content.strip()
        if set(turn.paper_ids) != set(scope) or len(text) > MAX_TOPIC:
            break
        if text and not (_REFERENCE.search(text) or _ORDINAL.search(text)):
            topics.append(text)

    topic = ""
    if ordinal:
        number = ("first", "second", "third").index(ordinal[1].lower()) + 1
        points = re.findall(rf"(?m)^[ \t]*{number}[.)][ \t]+([^\n]+)", topics[0] if topics else "")
        if len(points) != 1:
            return clarify("missing_point")
        topic = points[0]
    elif not paper_ref:
        if topics:
            topic = topics[0]
            if len(topics) > 1 and select_topic is not None:
                try:
                    index = select_topic(question, tuple(topics))
                except Exception:
                    return clarify("selector_failure")
                if type(index) is not int or not 0 <= index < len(topics):
                    return clarify("uncertain_topic")
                topic = topics[index]
            if _AMBIGUOUS.search(topic):
                return clarify("ambiguous_topic")
        elif not re.search(r"\b(?:they|their)\b.*\b(?:use|report|find|evaluate)\b", q, re.I):
            return clarify("missing_topic")
    if not label and not topic:
        return clarify("missing_metadata")

    # Retain the complete current wording, including negation and exact numbers.
    context = " — ".join(s for s in (label, topic) if s)
    return QueryPlan(question, f"{context}\n{question}", scope,
                     "user_topic" if topic else "paper_metadata")
