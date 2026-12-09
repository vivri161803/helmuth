import re
from functools import cache
from pathlib import Path
from typing import Any

import yaml

SCENARIO_PATH = Path(__file__).resolve().parent / "scenario.yaml"
PLACEHOLDER = re.compile(r"\{\{([^{}]+)\}\}")


@cache
def load_scenario() -> dict[str, Any]:
    data: dict[str, Any] = yaml.safe_load(SCENARIO_PATH.read_text(encoding="utf-8"))
    return data


def fill(text: str, keys: dict[str, str]) -> str:
    return PLACEHOLDER.sub(lambda match: keys.get(match.group(1), match.group(0)), text)


def referenced_keys(text: str) -> list[str]:
    return [match.strip() for match in PLACEHOLDER.findall(text)]
