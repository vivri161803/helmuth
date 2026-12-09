from helmuth.domain.models import BoardCreated, BoardState, Fact, Tile, TileCreated


def apply(state: BoardState, fact: Fact) -> BoardState:
    if isinstance(fact, BoardCreated):
        return state.model_copy(
            update={"jira_project_key": fact.jira_project_key, "status": "draft"}
        )
    if isinstance(fact, TileCreated):
        tiles = {**state.tiles, fact.tile.id: fact.tile}
        return state.model_copy(update={"tiles": tiles})
    raise ValueError(f"unknown fact type: {fact.type}")


def changed_tiles(before: BoardState, after: BoardState) -> list[Tile]:
    return [tile for tile_id, tile in after.tiles.items() if before.tiles.get(tile_id) != tile]
