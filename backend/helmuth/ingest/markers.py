from typing import Any

MARKER_KEY = "helmuth:generated"


def is_generated(properties: dict[str, Any] | None) -> bool:
    return bool(properties) and MARKER_KEY in (properties or {})
