from collections.abc import Iterable, Mapping, Sequence
from typing import Any

RELATION_LABELS: tuple[str, ...] = (
    "supports",
    "challenges",
    "supersedes",
    "abandons",
    "unrelated",
    "unclear",
)

GOAL_RULES: dict[str, tuple[str, float]] = {
    "extraction_recall": (">=", 0.8),
    "extraction_precision": (">=", 0.7),
    "drift_recall": (">=", 0.7),
    "false_drifts": ("<=", 3.0),
    "cost_usd": ("<", 2.0),
    "duration_s": ("<", 600.0),
}


def _ratio(hits: int, total: int) -> dict[str, float | int]:
    return {"value": hits / total if total else 0.0, "hits": hits, "total": total}


def _meets(value: float, operator: str, threshold: float) -> bool:
    if operator == ">=":
        return value >= threshold
    if operator == "<=":
        return value <= threshold
    return value < threshold


def extraction_metrics(
    extracted: Sequence[Mapping[str, Any]],
    annotated: Sequence[Mapping[str, Any]],
    split: str | None = "test",
) -> dict[str, dict[str, float | int]]:
    target_annotated = [item for item in annotated if split is None or item.get("split") == split]
    expected_ids = {item["id"] for item in target_annotated}
    target_extracted = [
        item for item in extracted if split is None or item.get("split", split) == split
    ]
    precision_hits = sum(1 for item in target_extracted if item.get("match") in expected_ids)
    matched_expected = {
        item["match"] for item in target_extracted if item.get("match") in expected_ids
    }
    return {
        "precision": _ratio(precision_hits, len(target_extracted)),
        "recall": _ratio(len(matched_expected), len(expected_ids)),
    }


def recall_at_k(cases: Sequence[Mapping[str, Any]], k: int) -> dict[str, float | int]:
    limit = max(k, 0)
    hits = sum(1 for case in cases if case["expected"] in list(case["ranked"])[:limit])
    return _ratio(hits, len(cases))


def confusion_matrix(
    pairs: Iterable[tuple[str, str]],
    labels: Sequence[str] = RELATION_LABELS,
) -> dict[str, Any]:
    ordered = list(labels)
    matrix = {expected: {predicted: 0 for predicted in ordered} for expected in ordered}
    hits = 0
    total = 0
    for expected, predicted in pairs:
        total += 1
        if expected == predicted:
            hits += 1
        if expected in matrix and predicted in matrix[expected]:
            matrix[expected][predicted] += 1
    return {"labels": ordered, "matrix": matrix, "accuracy": _ratio(hits, total)}


def drift_recall(
    planted: Sequence[Mapping[str, Any]],
    found_ids: Iterable[str],
    split: str | None = "test",
) -> dict[str, float | int]:
    found = set(found_ids)
    target = [item for item in planted if split is None or item.get("split") == split]
    hits = sum(1 for item in target if item["id"] in found)
    return _ratio(hits, len(target))


def false_drifts(produced: Sequence[Mapping[str, Any]]) -> dict[str, int]:
    misses = sum(1 for item in produced if not item.get("planted"))
    return {"value": misses, "hits": misses, "total": len(produced)}


def check_goals(values: Mapping[str, float | int]) -> dict[str, dict[str, Any]]:
    results: dict[str, dict[str, Any]] = {}
    for name, (operator, threshold) in GOAL_RULES.items():
        if name not in values:
            continue
        actual = values[name]
        reached = _meets(float(actual), operator, threshold)
        results[name] = {
            "value": actual,
            "threshold": threshold,
            "operator": operator,
            "reached": reached,
            "status": "raggiunto" if reached else "non raggiunto",
        }
    return results


def f1_score(precision: float, recall: float) -> float:
    total = precision + recall
    return (2.0 * precision * recall / total) if total else 0.0


def quote_matches(first: str | None, second: str | None) -> bool:
    if not first or not second:
        return False
    from helmuth.pipeline.quote_check import locate

    return locate(first, second) is not None or locate(second, first) is not None


def decision_matches(
    extracted_quote: str | None,
    extracted_vector: Sequence[float] | None,
    annotated_quote: str | None,
    annotated_vector: Sequence[float] | None,
    cosine_threshold: float = 0.85,
) -> bool:
    if quote_matches(extracted_quote, annotated_quote):
        return True
    if extracted_vector is None or annotated_vector is None:
        return False
    from helmuth.pipeline.similarity import cosine

    return cosine(extracted_vector, annotated_vector) >= cosine_threshold
