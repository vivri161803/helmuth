from uuid import uuid4

from helmuth.domain.layout import first_free_slot, slot_capacity


def test_T4_A4_cinque_slot_poi_dieci_poi_quindici():
    assert slot_capacity([]) == 5
    assert slot_capacity([0, 1, 2, 3, 4]) == 5
    assert slot_capacity([0, 1, 2, 3, 4, 5]) == 10
    assert slot_capacity(list(range(10))) == 10
    assert slot_capacity(list(range(11))) == 15


def test_T4_A4_sixth_pawn_takes_slot_5_and_first_five_do_not_change():
    tile = uuid4()
    occupied = [0, 1, 2, 3, 4]
    assert first_free_slot(tile, occupied) == 5
    assert occupied == [0, 1, 2, 3, 4]


def test_T4_A4_fixed_slot_in_same_tile_and_first_free_after_gap():
    tile = uuid4()
    assert first_free_slot(tile, [0, 2, 3]) == 1


def test_T4_A1_bench_has_no_slots():
    assert first_free_slot(None, [0, 1]) is None
