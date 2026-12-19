import datetime as dt

from helmuth.demo.scenario import DEMO_END_DAYS_BEFORE_LOAD, load_scenario, shifted_to

LOAD_DAY = dt.date(2026, 12, 10)


def _moments(value, key=""):
    if isinstance(value, dict):
        for child_key, child in value.items():
            yield from _moments(child, child_key)
    elif isinstance(value, list):
        for child in value:
            yield from _moments(child, key)
    elif key in {"at", "created_at", "date"} and isinstance(value, str):
        yield dt.datetime.fromisoformat(value.replace("Z", "+00:00"))


def test_demo_story_ends_a_few_days_before_loading():
    shifted = shifted_to(load_scenario(), LOAD_DAY)

    last = max(_moments(shifted))

    assert last.date() == LOAD_DAY - dt.timedelta(days=DEMO_END_DAYS_BEFORE_LOAD)


def test_shift_keeps_order_distances_and_time_of_day():
    original = list(_moments(load_scenario()))
    shifted = list(_moments(shifted_to(load_scenario(), LOAD_DAY)))

    offsets = {after - before for before, after in zip(original, shifted, strict=True)}

    assert len(offsets) == 1
    assert next(iter(offsets)) % dt.timedelta(days=1) == dt.timedelta(0)


def test_shift_does_not_change_original_scenario():
    before = load_scenario()["issues"][0]["created_at"]

    shifted_to(load_scenario(), LOAD_DAY)

    assert load_scenario()["issues"][0]["created_at"] == before
