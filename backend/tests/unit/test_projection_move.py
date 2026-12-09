from uuid import uuid4

from helmuth.domain.models import BoardState, Decision, DecisionCreated, DecisionMoved
from helmuth.domain.projection import apply


def test_decision_moved_clears_needs_reassign_and_updates_tile_and_slot():
    tile_a = uuid4()
    tile_b = uuid4()
    decision_id = uuid4()
    decision = Decision(
        id=decision_id,
        statement="Events go through Kafka",
        tile_id=tile_a,
        needs_reassign=True,
    )
    state = apply(BoardState(), DecisionCreated(decision=decision))
    assert state.decisions[decision_id].needs_reassign is True

    after = apply(
        state,
        DecisionMoved(decision_id=decision_id, from_tile=tile_a, to_tile=tile_b, manual=True),
    )
    moved = after.decisions[decision_id]
    assert moved.tile_id == tile_b
    assert moved.slot == 0
    assert moved.needs_reassign is False
    assert moved.ruin_tile_id is None
    assert moved.ruin_slot is None


def test_decision_moved_to_bench_clears_needs_reassign_and_slot():
    tile_a = uuid4()
    decision_id = uuid4()
    decision = Decision(
        id=decision_id,
        statement="Events go through Kafka",
        tile_id=tile_a,
        needs_reassign=True,
    )
    state = apply(BoardState(), DecisionCreated(decision=decision))

    after = apply(
        state,
        DecisionMoved(decision_id=decision_id, from_tile=tile_a, to_tile=None, manual=True),
    )
    moved = after.decisions[decision_id]
    assert moved.tile_id is None
    assert moved.slot is None
    assert moved.needs_reassign is False
