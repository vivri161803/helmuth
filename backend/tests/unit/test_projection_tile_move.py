from uuid import uuid4

from helmuth.domain.models import (
    BoardState,
    Decision,
    DecisionCreated,
    Tile,
    TileCreated,
    TileMove,
    TileMoved,
)
from helmuth.domain.projection import apply


def _tile(q, r):
    return Tile(
        id=uuid4(),
        title="T",
        description="d",
        biome="montagna",
        pawn_set="torri",
        color="inchiostro",
        q=q,
        r=r,
    )


def test_T26_A2_tile_moved_changes_q_r_and_keeps_pawns():
    tile = _tile(0, 0)
    decision = Decision(id=uuid4(), statement="s", tile_id=tile.id, slot=2)
    state = apply(BoardState(), TileCreated(tile=tile))
    state = apply(state, DecisionCreated(decision=decision))
    after = apply(state, TileMoved(moves=[TileMove(tile_id=tile.id, q=3, r=-2)]))
    assert (after.tiles[tile.id].q, after.tiles[tile.id].r) == (3, -2)
    assert after.decisions[decision.id].tile_id == tile.id
    assert after.decisions[decision.id].slot == 2


def test_T26_A3_tile_moved_with_two_moves_swaps_tiles():
    a, b = _tile(0, 0), _tile(1, -1)
    state = apply(apply(BoardState(), TileCreated(tile=a)), TileCreated(tile=b))
    after = apply(
        state,
        TileMoved(moves=[TileMove(tile_id=a.id, q=1, r=-1), TileMove(tile_id=b.id, q=0, r=0)]),
    )
    assert (after.tiles[a.id].q, after.tiles[a.id].r) == (1, -1)
    assert (after.tiles[b.id].q, after.tiles[b.id].r) == (0, 0)


def test_T26_A2_tile_moved_ha_tipo_tile_moved():
    assert TileMoved(moves=[TileMove(tile_id=uuid4(), q=1, r=1)]).type == "tile_moved"
