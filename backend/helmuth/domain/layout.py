from collections.abc import Iterable
from uuid import UUID

SLOTS_PER_RING = 5


def first_free_slot(tile_id: UUID | None, occupied: Iterable[int]) -> int | None:
    if tile_id is None:
        return None
    used = set(occupied)
    slot = 0
    while slot in used:
        slot += 1
    return slot


def slot_capacity(occupied: Iterable[int]) -> int:
    highest = max(occupied, default=0)
    return ((max(highest, 0) // SLOTS_PER_RING) + 1) * SLOTS_PER_RING
