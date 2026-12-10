import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from helmuth.ingest.normalize import NormalizedEvent

OBJECT_RELATIONS = {"issue_pr", "issue_commit", "issue_page", "pr_commit"}
KIND_ORDER = {"issue": 0, "pull_request": 0, "page_version": 0, "issue_change": 1, "comment": 2}
NUMBER = re.compile(r"(\d+)")


def _natural(ref: str) -> tuple[object, ...]:
    return tuple(int(part) if part.isdigit() else part for part in NUMBER.split(ref))


def event_order(event: NormalizedEvent) -> tuple[object, ...]:
    return (
        event.occurred_at,
        _natural(event.object_ref),
        KIND_ORDER.get(event.kind, 9),
        str(event.raw_id),
    )


@dataclass
class Change:
    events: list[NormalizedEvent] = field(default_factory=list)

    @property
    def first_at(self) -> datetime:
        return self.events[0].occurred_at

    @property
    def last_at(self) -> datetime:
        return self.events[-1].occurred_at

    @property
    def object_refs(self) -> list[str]:
        return list(dict.fromkeys(event.object_ref for event in self.events))

    @property
    def change_id(self) -> str:
        return str(self.events[0].raw_id)


def _components(refs: Iterable[str], edges: Iterable[tuple[str, str, str]]) -> dict[str, str]:
    parent: dict[str, str] = {ref: ref for ref in refs}

    def find(ref: str) -> str:
        while parent[ref] != ref:
            parent[ref] = parent[parent[ref]]
            ref = parent[ref]
        return ref

    for from_ref, to_ref, relation in edges:
        if relation not in OBJECT_RELATIONS:
            continue
        if from_ref in parent and to_ref in parent:
            parent[find(from_ref)] = find(to_ref)
    return {ref: find(ref) for ref in parent}


def group(
    events: Sequence[NormalizedEvent],
    edges: Iterable[tuple[str, str, str]],
    window_days: int,
) -> list[Change]:
    ordered = sorted(events, key=event_order)
    edge_list = [edge for edge in edges if edge[2] in OBJECT_RELATIONS]
    refs = {event.object_ref for event in ordered}
    refs |= {ref for from_ref, to_ref, _ in edge_list for ref in (from_ref, to_ref)}
    roots = _components(refs, edge_list)
    window = timedelta(days=window_days)
    open_changes: dict[str, Change] = {}
    changes: list[Change] = []
    for event in ordered:
        root = roots[event.object_ref]
        current = open_changes.get(root)
        if current is None or event.occurred_at - current.first_at > window:
            current = Change()
            open_changes[root] = current
            changes.append(current)
        current.events.append(event)
    return sorted(changes, key=lambda change: event_order(change.events[0]))
