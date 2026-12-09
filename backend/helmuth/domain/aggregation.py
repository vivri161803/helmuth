from collections.abc import Sequence
from typing import Literal

from helmuth.domain.models import DecisionState, Evidence

EvidenceClass = Literal["C+", "C-", "U", "E", "e", "n"]


def evidence_class(evidence: Evidence) -> EvidenceClass:
    if evidence.nli == "contradict":
        if not evidence.committed:
            return "U"
        return "C+" if evidence.proposes_alternative else "C-"
    if evidence.nli == "entail":
        return "E" if evidence.committed else "e"
    return "n"


def next_state(from_state: DecisionState | None, evidence: Sequence[Evidence]) -> DecisionState:
    if from_state is None:
        return DecisionState.NEW
    restored = DecisionState.CONFIRMED if from_state == DecisionState.CHALLENGED else from_state
    current = from_state
    committed_seen = False
    for item in sorted(evidence, key=lambda e: e.occurred_at):
        kind = evidence_class(item)
        if kind == "C+":
            current = DecisionState.SUPERSEDED
        elif kind == "C-":
            current = DecisionState.ABANDONED
        elif kind == "U" and not committed_seen:
            current = DecisionState.CHALLENGED
        elif kind == "E" and current == DecisionState.CHALLENGED:
            current = restored
        if item.committed:
            committed_seen = True
    return current


def relation_for(evidence: Evidence) -> str:
    kind = evidence_class(evidence)
    if kind in ("E", "e"):
        return "details" if evidence.adds_detail else "confirms"
    if kind == "U":
        return "challenges"
    if kind == "C+":
        return "supersedes"
    if kind == "C-":
        return "abandons"
    return "unrelated"
