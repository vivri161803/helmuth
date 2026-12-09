from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from pydantic import BaseModel

from helmuth.config import get_settings
from helmuth.models import judge, prompts
from helmuth.pipeline.similarity import cosine

NO_TILE = -1


@dataclass(frozen=True)
class TileTarget:
    id: UUID
    text: str


class TileChoice(BaseModel):
    area: int


def tile_text(tile: dict[str, Any]) -> str:
    sources = tile.get("sources") or {}
    hints = [str(value) for values in sources.values() for value in values or []]
    parts = [f"{tile['title']}: {tile['description']}"]
    if hints:
        parts.append("Sources: " + ", ".join(hints))
    return "\n".join(parts)


async def assign(
    statement: str,
    vector: Sequence[float],
    tiles: Sequence[TileTarget],
    tile_vectors: Sequence[Sequence[float]],
) -> UUID | None:
    if not tiles:
        return None
    settings = get_settings()
    scores = [cosine(vector, tile_vector) for tile_vector in tile_vectors]
    best = max(range(len(tiles)), key=lambda index: scores[index])
    if scores[best] >= settings.tile_assign_high:
        return tiles[best].id
    if scores[best] < settings.tile_assign_low:
        return None
    options = [(index, tile.text) for index, tile in enumerate(tiles)]
    choice = await judge.call(TileChoice, prompts.tile_choice(statement, options))
    if 0 <= choice.area < len(tiles):
        return tiles[choice.area].id
    return None
