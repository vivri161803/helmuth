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

STATE_TO_RELATION: dict[str, str] = {
    "superseded": "supersedes",
    "challenged": "challenges",
    "abandoned": "abandons",
    "new": "confirms",
}

DRIFT_EXPECTED_STATE: dict[str, str] = {
    "superseded": "superseded",
    "tile_change": "superseded",
    "challenged": "challenged",
    "abandoned": "abandoned",
}

DRIFT_EXPECTED_RELATION: dict[str, str] = {
    "superseded": "supersedes",
    "tile_change": "supersedes",
    "challenged": "challenges",
    "abandoned": "abandons",
}

CHANGING_RELATIONS: frozenset[str] = frozenset({"challenges", "supersedes", "abandons"})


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


def _proportional_splits(count: int, split_weights: Mapping[str, int]) -> list[str]:
    if count <= 0:
        return []
    positive = [(name, weight) for name, weight in split_weights.items() if weight > 0]
    if not positive:
        return ["test"] * count
    total_weight = sum(weight for _, weight in positive)
    quotas = [(name, count * weight / total_weight) for name, weight in positive]
    allocated = {name: int(quota) for name, quota in quotas}
    remainder = count - sum(allocated.values())
    ranked = sorted(
        quotas,
        key=lambda item: (item[1] - int(item[1]), split_weights[item[0]], item[0]),
        reverse=True,
    )
    for name, _ in ranked[:remainder]:
        allocated[name] += 1
    result: list[str] = []
    for name, _ in positive:
        result.extend([name] * allocated[name])
    return result


def assign_unmatched_splits(
    extracted: Sequence[Mapping[str, Any]],
    annotated: Sequence[Mapping[str, Any]],
    chunk_splits: Mapping[Any, Sequence[str]] | None = None,
) -> list[dict[str, Any]]:
    annotated_split_by_id = {item["id"]: str(item["split"]) for item in annotated}
    global_counts: dict[str, int] = {}
    for item in annotated:
        name = str(item["split"])
        global_counts[name] = global_counts.get(name, 0) + 1

    matched_chunk_splits: dict[Any, set[str]] = {}
    if chunk_splits:
        for key, splits in chunk_splits.items():
            matched_chunk_splits[key] = set(splits)
    for item in extracted:
        match_id = item.get("match")
        chunk_key = item.get("chunk_id")
        if match_id in annotated_split_by_id and chunk_key is not None:
            matched_chunk_splits.setdefault(chunk_key, set()).add(annotated_split_by_id[match_id])

    assigned: list[dict[str, Any]] = []
    deferred_indices: list[int] = []
    for item in extracted:
        record = dict(item)
        match_id = record.get("match")
        if match_id in annotated_split_by_id:
            record["split"] = annotated_split_by_id[match_id]
        else:
            chunk_key = record.get("chunk_id")
            candidate_splits = matched_chunk_splits.get(chunk_key, set())
            if len(candidate_splits) == 1:
                record["split"] = next(iter(candidate_splits))
            else:
                deferred_indices.append(len(assigned))
        assigned.append(record)

    distributed = _proportional_splits(len(deferred_indices), global_counts)
    for index, split_name in zip(deferred_indices, distributed, strict=True):
        assigned[index]["split"] = split_name
    return assigned


def summarize_transitions(event_rows: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    transitions: dict[str, dict[str, Any]] = {}
    for row in event_rows:
        kind = row.get("type")
        payload = row.get("payload") or {}
        if kind == "transition_proposed":
            tid = str(payload.get("transition_id") or row.get("id"))
            to_state = payload.get("to_state")
            relation = payload.get("relation")
            transitions[tid] = {
                "transition_id": tid,
                "decision_id": row.get("decision_id"),
                "from_state": payload.get("from_state"),
                "to_state": to_state,
                "relation": STATE_TO_RELATION.get(str(to_state), relation),
                "new_tile_id": payload.get("new_tile_id"),
                "new_statement": payload.get("new_statement"),
                "system_noop": False,
            }
        elif kind == "evidence_added":
            tid = str(payload.get("transition_id"))
            entry = transitions.get(tid)
            if entry is None:
                continue
            to_state = payload.get("to_state")
            relation = payload.get("relation")
            entry["to_state"] = to_state
            entry["relation"] = STATE_TO_RELATION.get(str(to_state), relation)
            if str(to_state) == "superseded":
                if payload.get("new_tile_id") is not None:
                    entry["new_tile_id"] = payload.get("new_tile_id")
            else:
                entry["new_tile_id"] = None
            if payload.get("new_statement") is not None:
                entry["new_statement"] = payload.get("new_statement")
            entry["system_noop"] = False
        elif kind == "transition_reviewed":
            tid = str(payload.get("transition_id"))
            entry = transitions.get(tid)
            if entry is None:
                continue
            if (
                row.get("actor") == "system"
                and payload.get("outcome") == "confirmed"
                and entry["to_state"] == entry["from_state"]
                and entry["new_tile_id"] is None
            ):
                entry["system_noop"] = True
    return [entry for entry in transitions.values() if not entry["system_noop"]]


def _transition_matches_drift(
    transition: Mapping[str, Any],
    annotated_id: str | None,
    original_tile_id: Any,
    drift: Mapping[str, Any],
) -> bool:
    label = str(drift.get("label") or "")
    expected_state = DRIFT_EXPECTED_STATE.get(label)
    expected_relation = DRIFT_EXPECTED_RELATION.get(label)
    if not annotated_id or drift.get("decision") != annotated_id or not expected_state:
        return False
    final_state = transition.get("to_state")
    final_relation = transition.get("relation")
    if final_state != expected_state and final_relation != expected_relation:
        return False
    if label == "tile_change":
        new_tile = transition.get("new_tile_id")
        if new_tile is None:
            return False
        if original_tile_id is not None and str(new_tile) == str(original_tile_id):
            return False
    return True


def evaluate_drifts(
    event_rows: Sequence[Mapping[str, Any]],
    emerged_rows: Sequence[Mapping[str, Any]],
    decision_to_annotated: Mapping[Any, str],
    decision_tiles: Mapping[Any, Any],
    planted_drifts: Sequence[Mapping[str, Any]],
    new_drift_vectors: Mapping[str, Sequence[float]],
) -> dict[str, Any]:
    emerged_ids = {str(row["id"]) for row in emerged_rows}
    new_drifts = [drift for drift in planted_drifts if drift.get("label") == "new"]
    found_drift_ids: set[str] = set()
    produced: list[dict[str, Any]] = []

    for transition in summarize_transitions(event_rows):
        dec_id = transition["decision_id"]
        if str(dec_id) in emerged_ids and (
            transition.get("to_state") == "new" or transition.get("relation") == "confirms"
        ):
            continue
        ann_id = decision_to_annotated.get(dec_id)
        if ann_id is None:
            ann_id = decision_to_annotated.get(str(dec_id))
        original_tile = decision_tiles.get(dec_id, decision_tiles.get(str(dec_id)))
        matched_drift: str | None = None
        for drift in planted_drifts:
            if _transition_matches_drift(transition, ann_id, original_tile, drift):
                matched_drift = str(drift["id"])
                found_drift_ids.add(matched_drift)
                break
        produced.append({"id": transition["transition_id"], "planted": matched_drift})

    for row in emerged_rows:
        raw_embedding = row.get("embedding")
        vec = [float(v) for v in raw_embedding] if raw_embedding is not None else None
        matched_new: str | None = None
        for drift in new_drifts:
            d_vec = new_drift_vectors.get(str(drift["id"]))
            if decision_matches(row.get("quote"), vec, None, d_vec):
                matched_new = str(drift["id"])
                found_drift_ids.add(matched_new)
                break
        produced.append({"id": str(row["id"]), "planted": matched_new})

    return {"found": sorted(found_drift_ids), "produced": produced}


def simulate_board_transitions(
    change_updates: Sequence[Mapping[Any, Mapping[str, Any]]],
    initial_tiles: Mapping[Any, Any] | None = None,
) -> list[dict[str, Any]]:
    from helmuth.domain import aggregation
    from helmuth.domain.models import DecisionState

    tiles_by_decision = dict(initial_tiles or {})
    open_transitions: dict[Any, dict[str, Any]] = {}
    decision_states: dict[Any, DecisionState] = {}
    transition_counter = 0

    for updates in change_updates:
        for dec_id, update_info in updates.items():
            evidence = update_info["evidence"]
            relation = aggregation.relation_for(evidence)
            new_tile = update_info.get("new_tile_id")
            original_tile = tiles_by_decision.get(dec_id)
            if new_tile is not None and original_tile is not None and new_tile == original_tile:
                new_tile = None

            active = open_transitions.get(dec_id)
            if active is not None:
                active["evidence"].append(evidence)
                from_state = active["from_state"]
                to_state = aggregation.next_state(from_state, active["evidence"])
                active["to_state"] = to_state
                active["relation"] = STATE_TO_RELATION.get(str(to_state), relation)
                if to_state == DecisionState.SUPERSEDED:
                    if new_tile is not None:
                        active["new_tile_id"] = new_tile
                else:
                    active["new_tile_id"] = None
                if to_state == from_state and active["new_tile_id"] is None:
                    decision_states[dec_id] = to_state
                    del open_transitions[dec_id]
                continue

            if relation not in CHANGING_RELATIONS:
                continue
            current_state = decision_states.get(dec_id, DecisionState.CONFIRMED)
            to_state = aggregation.next_state(current_state, [evidence])
            chosen_tile = new_tile if relation == "supersedes" else None
            if to_state == current_state and chosen_tile is None:
                continue
            transition_counter += 1
            open_transitions[dec_id] = {
                "transition_id": f"sim-{transition_counter}",
                "decision_id": dec_id,
                "from_state": current_state,
                "to_state": to_state,
                "relation": STATE_TO_RELATION.get(str(to_state), relation),
                "new_tile_id": chosen_tile,
                "evidence": [evidence],
            }

    return [
        {
            "transition_id": item["transition_id"],
            "decision_id": item["decision_id"],
            "from_state": str(item["from_state"]),
            "to_state": str(item["to_state"]),
            "relation": item["relation"],
            "new_tile_id": item["new_tile_id"],
        }
        for item in open_transitions.values()
    ]
