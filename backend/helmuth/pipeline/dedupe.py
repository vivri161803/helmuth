from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel

from helmuth.config import get_settings
from helmuth.models import judge, prompts
from helmuth.pipeline.similarity import cosine


class SameDecision(BaseModel):
    same: bool


@dataclass
class Candidate:
    statement: str
    quote: str
    vector: Sequence[float]
    payload: Any
    merged_quotes: list[str] = field(default_factory=list)


async def dedupe(candidates: Sequence[Candidate]) -> list[Candidate]:
    threshold = get_settings().dedupe_threshold
    kept: list[Candidate] = []
    for candidate in candidates:
        duplicate_of = None
        for existing in kept:
            if cosine(candidate.vector, existing.vector) < threshold:
                continue
            verdict = await judge.call(
                SameDecision, prompts.same_decision(existing.statement, candidate.statement)
            )
            if verdict.same:
                duplicate_of = existing
                break
        if duplicate_of is None:
            kept.append(candidate)
        elif candidate.quote != duplicate_of.quote:
            duplicate_of.merged_quotes.append(candidate.quote)
    return kept
