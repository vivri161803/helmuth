import copy
import re
from datetime import UTC, date, datetime, timedelta
from functools import cache
from pathlib import Path
from typing import Any

import yaml

SCENARIO_PATH = Path(__file__).resolve().parent / "scenario.yaml"
PLACEHOLDER = re.compile(r"\{\{([^{}]+)\}\}")
DATE_KEYS = frozenset({"at", "created_at", "date"})
DEMO_END_DAYS_BEFORE_LOAD = 3


@cache
def load_scenario() -> dict[str, Any]:
    data: dict[str, Any] = yaml.safe_load(SCENARIO_PATH.read_text(encoding="utf-8"))
    return data


def fill(text: str, keys: dict[str, str]) -> str:
    return PLACEHOLDER.sub(lambda match: keys.get(match.group(1), match.group(0)), text)


def referenced_keys(text: str) -> list[str]:
    return [match.strip() for match in PLACEHOLDER.findall(text)]


def _parse(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _format(moment: datetime) -> str:
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _dated_fields(node: Any) -> list[tuple[dict[str, Any], str]]:
    found: list[tuple[dict[str, Any], str]] = []
    if isinstance(node, dict):
        for key, value in node.items():
            if key in DATE_KEYS and isinstance(value, str):
                found.append((node, key))
            else:
                found.extend(_dated_fields(value))
    elif isinstance(node, list):
        for item in node:
            found.extend(_dated_fields(item))
    return found


def shifted_to(scenario: dict[str, Any], load_day: date) -> dict[str, Any]:
    shifted = copy.deepcopy(scenario)
    fields = _dated_fields(shifted)
    if not fields:
        return shifted
    last_day = max(_parse(node[key]) for node, key in fields).date()
    end_day = load_day - timedelta(days=DEMO_END_DAYS_BEFORE_LOAD)
    offset = timedelta(days=(end_day - last_day).days)
    for node, key in fields:
        node[key] = _format(_parse(node[key]) + offset)
    return shifted
