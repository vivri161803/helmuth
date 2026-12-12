from collections.abc import Sequence
from uuid import UUID

from helmuth.domain import layout
from helmuth.domain.models import (
    BaselineConfirmed,
    BaselineUpdated,
    BoardCreated,
    BoardState,
    BoardStep,
    Decision,
    DecisionCreated,
    DecisionMoved,
    DecisionState,
    EvidenceAdded,
    EvidenceAttached,
    Fact,
    FirstContact,
    RealignmentExecuted,
    RealignmentPreviewed,
    RealignmentStale,
    StoredEvent,
    Tile,
    TileCreated,
    TileDeleted,
    TileMoved,
    TransitionProposed,
    TransitionReviewed,
)


def _occupied_slots(state: BoardState, tile_id: UUID) -> set[int]:
    used: set[int] = set()
    for decision in state.decisions.values():
        if (
            decision.dismissed_at is None
            and decision.tile_id == tile_id
            and decision.slot is not None
        ):
            used.add(decision.slot)
        if decision.ruin_tile_id == tile_id and decision.ruin_slot is not None:
            used.add(decision.ruin_slot)
    return used


def _update_decision(
    state: BoardState, decision_id: UUID, changes: dict[str, object]
) -> BoardState:
    existing = state.decisions.get(decision_id)
    if existing is None:
        raise ValueError(f"unknown decision: {decision_id}")
    updated = existing.model_copy(update=changes)
    return state.model_copy(update={"decisions": {**state.decisions, decision_id: updated}})


def _reset_acceptance(
    state: BoardState, fact: TransitionProposed | EvidenceAdded, changes: dict[str, object]
) -> dict[str, object]:
    existing = state.decisions.get(fact.decision_id)
    if existing is not None and existing.state != fact.to_state:
        return {**changes, "accepted_at": None}
    return changes


def apply(state: BoardState, fact: Fact) -> BoardState:
    if isinstance(fact, BoardCreated):
        return state.model_copy(
            update={"jira_project_key": fact.jira_project_key, "status": "draft"}
        )
    if isinstance(fact, TileCreated):
        tiles = {**state.tiles, fact.tile.id: fact.tile}
        return state.model_copy(update={"tiles": tiles})
    if isinstance(fact, TileDeleted):
        return _apply_tile_deleted(state, fact)
    if isinstance(fact, TileMoved):
        relocated = dict(state.tiles)
        for move in fact.moves:
            moved_tile = relocated.get(move.tile_id)
            if moved_tile is None:
                raise ValueError(f"unknown tile: {move.tile_id}")
            relocated[move.tile_id] = moved_tile.model_copy(update={"q": move.q, "r": move.r})
        return state.model_copy(update={"tiles": relocated})
    if isinstance(fact, DecisionCreated):
        decision = fact.decision
        if decision.tile_id is None:
            slot: int | None = None
        elif decision.slot is not None:
            slot = decision.slot
        else:
            slot = layout.first_free_slot(
                decision.tile_id, _occupied_slots(state, decision.tile_id)
            )
        placed = decision.model_copy(update={"slot": slot})
        decisions = {**state.decisions, placed.id: placed}
        return state.model_copy(update={"decisions": decisions})
    if isinstance(fact, DecisionMoved):
        existing = state.decisions.get(fact.decision_id)
        if existing is None:
            raise ValueError(f"unknown decision: {fact.decision_id}")
        if fact.to_tile is None:
            slot = None
        elif existing.tile_id == fact.to_tile and existing.slot is not None:
            slot = existing.slot
        else:
            slot = layout.first_free_slot(fact.to_tile, _occupied_slots(state, fact.to_tile))
        changes: dict[str, object] = {
            "tile_id": fact.to_tile,
            "slot": slot,
            "needs_reassign": False,
        }
        if not fact.manual and existing.tile_id is not None and existing.tile_id != fact.to_tile:
            changes["ruin_tile_id"] = existing.tile_id
            changes["ruin_slot"] = existing.slot
        moved = existing.model_copy(update=changes)
        decisions = {**state.decisions, moved.id: moved}
        return state.model_copy(update={"decisions": decisions})
    if isinstance(fact, BaselineConfirmed):
        return state.model_copy(update={"status": "active", "time_zero": fact.time_zero})
    if isinstance(fact, TransitionProposed):
        proposed: dict[str, object] = {
            "state": fact.to_state,
            "pending_state": fact.to_state,
            "pending_tile_id": fact.new_tile_id,
            "open_transition_id": fact.transition_id,
            "last_transition_id": fact.transition_id,
        }
        if fact.reassign:
            proposed["needs_reassign"] = False
        return _update_decision(state, fact.decision_id, _reset_acceptance(state, fact, proposed))
    if isinstance(fact, EvidenceAdded):
        added: dict[str, object] = {
            "state": fact.to_state,
            "pending_state": fact.to_state,
            "pending_tile_id": fact.new_tile_id,
        }
        return _update_decision(state, fact.decision_id, _reset_acceptance(state, fact, added))
    if isinstance(fact, EvidenceAttached):
        return state
    if isinstance(fact, TransitionReviewed):
        existing = state.decisions.get(fact.decision_id)
        if existing is None:
            raise ValueError(f"unknown decision: {fact.decision_id}")
        review_changes: dict[str, object] = {
            "pending_state": None,
            "pending_tile_id": None,
            "open_transition_id": None,
        }
        if fact.outcome == "confirmed":
            final: DecisionState = fact.confirmed_state or existing.pending_state or existing.state
            review_changes["state"] = final
            if final == DecisionState.SUPERSEDED and fact.new_statement:
                review_changes["statement"] = fact.new_statement
            if final == DecisionState.CONFIRMED:
                review_changes["ruin_tile_id"] = None
                review_changes["ruin_slot"] = None
        else:
            if fact.corrected_state is None and existing.origin == "emerged":
                review_changes["dismissed_at"] = fact.dismissed_at
                review_changes["slot"] = None
            elif fact.corrected_state is not None:
                review_changes["state"] = fact.corrected_state
                if fact.corrected_state == DecisionState.CONFIRMED:
                    review_changes["ruin_tile_id"] = None
                    review_changes["ruin_slot"] = None
            if fact.corrected_statement is not None:
                review_changes["statement"] = fact.corrected_statement
        if review_changes.get("state", existing.state) != existing.state:
            review_changes["accepted_at"] = None
        return _update_decision(state, fact.decision_id, review_changes)
    if isinstance(fact, FirstContact):
        return _update_decision(state, fact.decision_id, {"first_contact_at": fact.date})
    if isinstance(fact, BaselineUpdated):
        return _apply_baseline_updated(state, fact)
    if isinstance(fact, RealignmentExecuted):
        return _apply_realignment(state, fact)
    if isinstance(fact, RealignmentPreviewed | RealignmentStale):
        return state
    raise ValueError(f"unknown fact type: {fact.type}")


def _apply_tile_deleted(state: BoardState, fact: TileDeleted) -> BoardState:
    existing_tile = state.tiles.get(fact.tile_id)
    if existing_tile is None:
        raise ValueError(f"unknown tile: {fact.tile_id}")
    tiles = {
        **state.tiles,
        fact.tile_id: existing_tile.model_copy(update={"deleted_at": fact.deleted_at}),
    }
    decisions = dict(state.decisions)
    for decision_id, decision in state.decisions.items():
        changes: dict[str, object] = {}
        live = decision.dismissed_at is None
        if decision.tile_id == fact.tile_id:
            changes.update({"tile_id": None, "slot": None, "needs_reassign": live})
        if decision.pending_tile_id == fact.tile_id:
            changes.update({"pending_tile_id": None, "needs_reassign": live})
        if changes:
            decisions[decision_id] = decision.model_copy(update=changes)
    return state.model_copy(update={"tiles": tiles, "decisions": decisions})


def _apply_baseline_updated(state: BoardState, fact: BaselineUpdated) -> BoardState:
    existing = state.decisions.get(fact.decision_id)
    if existing is None:
        raise ValueError(f"unknown decision: {fact.decision_id}")
    source = {
        **(existing.source or {}),
        "kind": "confluence",
        "ref": fact.document_ref,
        "version": fact.version,
    }
    return _update_decision(
        state,
        fact.decision_id,
        {"spec_statement": fact.statement, "quote": fact.new_quote, "source": source},
    )


def _apply_realignment(state: BoardState, fact: RealignmentExecuted) -> BoardState:
    existing = state.decisions.get(fact.decision_id)
    if existing is None:
        raise ValueError(f"unknown decision: {fact.decision_id}")
    if fact.kind == "open_ticket":
        return state
    changes: dict[str, object] = {"accepted_at": fact.executed_at}
    if existing.state in (DecisionState.SUPERSEDED, DecisionState.NEW):
        changes["state"] = DecisionState.CONFIRMED
    return _update_decision(state, fact.decision_id, changes)


def changed_tiles(before: BoardState, after: BoardState) -> list[Tile]:
    return [tile for tile_id, tile in after.tiles.items() if before.tiles.get(tile_id) != tile]


def changed_decisions(before: BoardState, after: BoardState) -> list[Decision]:
    return [
        decision
        for decision_id, decision in after.decisions.items()
        if before.decisions.get(decision_id) != decision
    ]


def project(events: Sequence[StoredEvent], until: int | None = None) -> BoardState:
    state = BoardState()
    for event in events:
        if until is not None and event.seq > until:
            break
        state = apply(state, event.fact)
    return state


def steps(events: Sequence[StoredEvent]) -> list[BoardStep]:
    confirm_index: int | None = None
    for index, event in enumerate(events):
        if isinstance(event.fact, BaselineConfirmed):
            confirm_index = index
            break
    if confirm_index is None:
        return []
    initial = BoardState()
    state = initial
    for event in events[: confirm_index + 1]:
        state = apply(state, event.fact)
    confirm_event = events[confirm_index]
    assert isinstance(confirm_event.fact, BaselineConfirmed)
    result = [
        BoardStep(
            seq=confirm_event.seq,
            type=confirm_event.fact.type,
            occurred_at=confirm_event.fact.time_zero,
            changed_decisions=changed_decisions(initial, state),
            changed_tiles=changed_tiles(initial, state),
        )
    ]
    for event in events[confirm_index + 1 :]:
        after = apply(state, event.fact)
        result.append(
            BoardStep(
                seq=event.seq,
                type=event.fact.type,
                occurred_at=event.occurred_at,
                changed_decisions=changed_decisions(state, after),
                changed_tiles=changed_tiles(state, after),
            )
        )
        state = after
    return result
