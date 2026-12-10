from collections.abc import Sequence
from typing import Literal

from pydantic import BaseModel

from helmuth.models import judge, prompts
from helmuth.pipeline.retrieval import Candidate


class RelationVerdict(BaseModel):
    candidate: int
    nli: Literal["entail", "contradict", "neutral"]
    adds_detail: bool
    proposes_alternative: bool
    new_statement: str | None
    rationale: str
    confidence: float


class Classification(BaseModel):
    verdicts: list[RelationVerdict]


class NewDecisionConfirmation(BaseModel):
    adopted: bool
    rationale: str
    confidence: float


async def classify(
    statement: str, found: Sequence[Candidate], change_text: str
) -> list[tuple[Candidate, RelationVerdict]]:
    if not found:
        return []
    prompt = prompts.classification(statement, [c.statement for c in found], change_text)
    result = await judge.call(Classification, prompt)
    paired: dict[int, RelationVerdict] = {}
    for verdict in result.verdicts:
        if 0 <= verdict.candidate < len(found) and verdict.candidate not in paired:
            paired[verdict.candidate] = verdict
    return [(found[index], paired[index]) for index in sorted(paired)]


async def confirm_new_decision(
    statement: str, found: Sequence[Candidate], change_text: str
) -> NewDecisionConfirmation:
    prompt = prompts.confirm_new_decision(statement, [c.statement for c in found], change_text)
    return await judge.call(NewDecisionConfirmation, prompt)
