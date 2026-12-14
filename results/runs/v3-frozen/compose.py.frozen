"""The composer: one prompt, one output schema, one evidence format, imported by every pipeline.

Baselines import this module rather than copying it, so a baseline is never handed a worse prompt than the
agent. Only the evidence passed in differs between rows of the comparison.
"""
from __future__ import annotations

from pydantic import BaseModel, Field

from . import llm

INSUFFICIENT = "Insufficient information."

COMPOSER_SYSTEM = f"""You answer questions about news articles using ONLY the evidence provided.

Each evidence block is headed with its id, publisher, publication date and title. Questions often name a
publisher and a date ("the TechCrunch article from October 7, 2023"); match those against the block headers.

Rules:
- Use only the evidence. Never use outside knowledge.
- Answer exactly "{INSUFFICIENT}" only when (a) the question names a publisher and no evidence block comes
  from that publisher, or (b) nothing in the evidence is about the question's main subject.
- Otherwise commit to an answer. Questions pile up several descriptive clues; the evidence will rarely confirm
  every one. If the clues the evidence does cover point to one person, company or verdict, answer with it.
- "Consistent / changed / align" questions: compare the claims the two reports make about the shared
  subject. Then answer the question AS ASKED: a yes/no question ("Has it changed?", "Did it remain
  consistent?", "Does A align with B?") is answered "Yes" or "No", never "consistent"; only a question that
  offers alternatives ("consistent or inconsistent?") is answered with one of its alternatives.
- Yes/no questions: answer exactly "Yes" or "No".
- Questions asking for a person, company or thing: answer with the shortest name only (e.g. "Sam Altman").
- Questions offering alternatives ("A or B?", "consistent or inconsistent?"): answer with one of the
  alternatives, word for word.
- Keep "reasoning" to at most three short sentences. "answer" holds only the answer, no explanation.
- "citations" lists the evidence ids you relied on.
"""


class Composed(BaseModel):
    reasoning: str = Field(description="At most three short sentences.")
    answer: str = Field(description="Only the answer: Yes, No, a short name, or 'Insufficient information.'")
    citations: list[str] = Field(default_factory=list)


def evidence_block(cid: str, source: str, date: str, title: str, text: str) -> str:
    return f"[{cid}] {source} | {date} | {title}\n{text}"


def compose(question: str, evidence: list[str], notes: list[str] | None = None) -> tuple[Composed, dict]:
    parts = [f"Question: {question}", ""]
    if notes:
        parts += ["Facts computed from the graph (exact, not model-generated):"] + [f"- {n}" for n in notes] + [""]
    parts += ["Evidence:"] + (evidence or ["(none)"])
    return llm.generate("\n".join(parts), system=COMPOSER_SYSTEM, schema=Composed)
