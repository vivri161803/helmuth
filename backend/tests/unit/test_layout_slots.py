from uuid import uuid4

from helmuth.domain.layout import first_free_slot, slot_capacity


def test_T4_A4_cinque_slot_poi_dieci_poi_quindici():
    assert slot_capacity([]) == 5
    assert slot_capacity([0, 1, 2, 3, 4]) == 5
    assert slot_capacity([0, 1, 2, 3, 4, 5]) == 10
    assert slot_capacity(list(range(10))) == 10
    assert slot_capacity(list(range(11))) == 15


def test_T4_A4_la_sesta_pedina_prende_lo_slot_5_e_le_prime_cinque_non_cambiano():
    tile = uuid4()
    occupied = [0, 1, 2, 3, 4]
    assert first_free_slot(tile, occupied) == 5
    assert occupied == [0, 1, 2, 3, 4]


def test_T4_A4_slot_fisso_nella_stessa_tile_e_primo_libero_dopo_un_buco():
    tile = uuid4()
    assert first_free_slot(tile, [0, 2, 3]) == 1


def test_T4_A1_la_panchina_non_ha_slot():
    assert first_free_slot(None, [0, 1]) is None
