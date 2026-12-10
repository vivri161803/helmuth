import argparse
import asyncio
import json
import os
import time
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import metrics

EVAL_DIR = Path(__file__).resolve().parent
DEFAULT_OUT_DIR = EVAL_DIR / "results"
DEFAULT_THRESHOLDS_PATH = DEFAULT_OUT_DIR / "thresholds.env"

GOAL_LABELS: dict[str, str] = {
    "extraction_recall": "Recall estrazione (G2)",
    "extraction_precision": "Precision estrazione (G2)",
    "drift_recall": "Recall drift (G3)",
    "false_drifts": "Falsi drift (G3)",
    "cost_usd": "Costo replay (USD)",
    "duration_s": "Durata replay (s)",
}

DRIFT_EXPECTED_RELATION: dict[str, str] = {
    "superseded": "supersedes",
    "tile_change": "supersedes",
    "challenged": "challenges",
    "abandoned": "abandons",
}


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Evaluate the Helmuth pipeline on the scenario")
    parser.add_argument("--split", choices=("test", "tune", "all"), default="test")
    parser.add_argument("--thresholds", type=Path, default=None)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    return parser.parse_args(list(argv) if argv is not None else None)


def build_report(measured: Mapping[str, Any], split: str = "test") -> dict[str, Any]:
    effective_split = None if split == "all" else split
    extraction = metrics.extraction_metrics(
        measured["extracted"], measured["annotated"], split=effective_split
    )
    retrieval_in = measured["retrieval"]
    k = int(retrieval_in["k"])
    retrieval = {
        "k": k,
        "recall_at_k": metrics.recall_at_k(retrieval_in["cases"], k),
    }
    relations_in = measured["relations"]
    relations = metrics.confusion_matrix(
        relations_in["pairs"],
        relations_in.get("labels", metrics.RELATION_LABELS),
    )
    drifts_in = measured["drifts"]
    drifts_recall = metrics.drift_recall(
        drifts_in["planted"], drifts_in["found"], split=effective_split
    )
    drifts_false = metrics.false_drifts(drifts_in["produced"])
    drifts: dict[str, Any] = {
        "recall": drifts_recall,
        "false_drifts": drifts_false,
    }
    cost_value = float(measured["cost_usd"])
    duration_seconds = float(measured["duration_s"])
    events_count = int(measured.get("events", 0))
    goals = metrics.check_goals(
        {
            "extraction_recall": extraction["recall"]["value"],
            "extraction_precision": extraction["precision"]["value"],
            "drift_recall": drifts_recall["value"],
            "false_drifts": drifts_false["value"],
            "cost_usd": cost_value,
            "duration_s": duration_seconds,
        }
    )
    return {
        "split": split,
        "extraction": extraction,
        "retrieval": retrieval,
        "relations": relations,
        "drifts": drifts,
        "cost_usd": {
            "value": cost_value,
            "events": events_count,
            "per_event": cost_value / events_count if events_count else 0.0,
        },
        "duration": {
            "seconds": duration_seconds,
            "events": events_count,
            "per_event_seconds": duration_seconds / events_count if events_count else 0.0,
        },
        "goals": goals,
    }


def _format_goal_value(name: str, value: float | int) -> str:
    if name in ("extraction_recall", "extraction_precision", "drift_recall"):
        return f"{float(value):.1%}"
    if name == "false_drifts":
        return str(int(value))
    if name == "cost_usd":
        return f"${float(value):.4f}"
    return f"{float(value):.1f}s"


def _format_goal_target(name: str, operator: str, threshold: float) -> str:
    if name in ("extraction_recall", "extraction_precision", "drift_recall"):
        return f"{operator} {threshold:.0%}"
    if name == "false_drifts":
        return f"{operator} {int(threshold)}"
    if name == "cost_usd":
        return f"{operator} ${threshold:.2f}"
    return f"{operator} {threshold:.0f}s"


def render_markdown(report: Mapping[str, Any]) -> str:
    split = report["split"]
    extraction = report["extraction"]
    retrieval = report["retrieval"]
    relations = report["relations"]
    drifts = report["drifts"]
    cost = report["cost_usd"]
    duration = report["duration"]
    goals = report["goals"]

    lines = [
        f"# Report di valutazione ({split})",
        "",
        "## Obiettivi",
        "",
        "| Obiettivo | Valore | Soglia | Esito |",
        "| --- | --- | --- | --- |",
    ]
    for name, goal in goals.items():
        label = GOAL_LABELS.get(name, name)
        value_str = _format_goal_value(name, goal["value"])
        target_str = _format_goal_target(name, goal["operator"], float(goal["threshold"]))
        lines.append(f"| {label} | {value_str} | {target_str} | {goal['status']} |")

    prec = extraction["precision"]
    rec = extraction["recall"]
    rk = retrieval["recall_at_k"]
    acc = relations["accuracy"]
    d_rec = drifts["recall"]
    f_drifts = drifts["false_drifts"]

    lines.extend(
        [
            "",
            "## Estrazione",
            "",
            f"- Precision ({split}): {prec['value']:.1%} ({prec['hits']}/{prec['total']})",
            f"- Recall ({split}): {rec['value']:.1%} ({rec['hits']}/{rec['total']})",
            "",
            "## Retrieval",
            "",
            f"- Recall@{retrieval['k']}: {rk['value']:.1%} ({rk['hits']}/{rk['total']})",
            "",
            "## Relazioni",
            "",
            f"- Accuratezza: {acc['value']:.1%} ({acc['hits']}/{acc['total']})",
            "",
        ]
    )

    labels = relations["labels"]
    matrix = relations["matrix"]
    lines.append("| Attesa \\ Predetta | " + " | ".join(labels) + " |")
    lines.append("| --- | " + " | ".join("---" for _ in labels) + " |")
    for expected in labels:
        row = [str(matrix[expected][predicted]) for predicted in labels]
        lines.append(f"| {expected} | " + " | ".join(row) + " |")

    lines.extend(
        [
            "",
            "## Drift",
            "",
            f"- Recall ({split}): {d_rec['value']:.1%} ({d_rec['hits']}/{d_rec['total']})",
            (
                f"- Falsi drift (scenario completo): {f_drifts['value']} "
                f"({f_drifts['hits']}/{f_drifts['total']})"
            ),
            "",
            "## Costo e durata",
            "",
            (
                f"- Costo: ${cost['value']:.4f} su {cost['events']} eventi "
                f"(${cost['per_event']:.5f}/evento)"
            ),
            (
                f"- Durata: {duration['seconds']:.1f}s su {duration['events']} eventi "
                f"({duration['per_event_seconds']:.2f}s/evento)"
            ),
            "",
        ]
    )
    return "\n".join(lines)


def write_report(report: Mapping[str, Any], out_dir: Path | str) -> None:
    target = Path(out_dir)
    target.mkdir(parents=True, exist_ok=True)
    (target / "report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (target / "report.md").write_text(render_markdown(report), encoding="utf-8")


def _load_env_file(path: Path) -> None:
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, _, value = stripped.partition("=")
        os.environ[key.strip()] = value.strip()


def _map_relation_label(relation: str) -> str:
    if relation in ("confirms", "details"):
        return "supports"
    if relation in ("challenges", "supersedes", "abandons", "unrelated"):
        return relation
    return "unclear"


async def _total_spend(engine: Any, tenant_id: UUID) -> float:
    from sqlalchemy import func, select

    from helmuth.db.engine import connect
    from helmuth.db.tables import spend

    async with connect(engine) as conn:
        total = (
            await conn.execute(
                select(func.coalesce(func.sum(spend.c.usd), 0)).where(
                    spend.c.tenant_id == tenant_id
                )
            )
        ).scalar_one()
    return float(total)


async def _run_eval_async(args: argparse.Namespace) -> dict[str, Any]:
    import fake_ingest
    from sqlalchemy import select, update

    from helmuth import eventstore
    from helmuth.config import get_settings
    from helmuth.db.engine import connect, create_engine
    from helmuth.db.tables import (
        boards,
        decisions,
        draft_decisions,
        events,
        jobs,
        link_map,
        raw_events,
    )
    from helmuth.demo.scenario import load_scenario
    from helmuth.domain import aggregation
    from helmuth.domain.models import (
        BaselineConfirmed,
        Decision,
        DecisionCreated,
        DecisionState,
        Fact,
    )
    from helmuth.ingest.grouping import group
    from helmuth.ingest.normalize import normalize
    from helmuth.jobs import build_baseline, replay
    from helmuth.jobs.registry import JobRun
    from helmuth.models import budget, embeddings
    from helmuth.pipeline import classify, extraction, retrieval

    thresholds_path = args.thresholds
    if thresholds_path is None and DEFAULT_THRESHOLDS_PATH.is_file():
        thresholds_path = DEFAULT_THRESHOLDS_PATH
    if thresholds_path is not None and thresholds_path.is_file():
        _load_env_file(thresholds_path)

    settings = get_settings()
    scenario = load_scenario()
    annotated = scenario["decisions"]
    planted_drifts = scenario["drifts"]
    noise_refs = set(scenario.get("noise") or [])

    with fake_ingest.postgres_database():
        engine = create_engine()
        try:
            ingested = await fake_ingest.ingest_scenario(engine, scenario)
            async with connect(engine) as conn:
                baseline_job_id: UUID = (
                    await conn.execute(
                        jobs.insert()
                        .values(
                            tenant_id=ingested.tenant_id,
                            board_id=ingested.board_id,
                            type="build_baseline",
                            status="running",
                            phase="process",
                        )
                        .returning(jobs.c.id)
                    )
                ).scalar_one()
                replay_job_id: UUID = (
                    await conn.execute(
                        jobs.insert()
                        .values(
                            tenant_id=ingested.tenant_id,
                            board_id=ingested.board_id,
                            type="replay",
                            status="running",
                            phase="process",
                        )
                        .returning(jobs.c.id)
                    )
                ).scalar_one()
                board_row = dict(
                    (await conn.execute(select(boards).where(boards.c.id == ingested.board_id)))
                    .mappings()
                    .one()
                )

            baseline_run = JobRun(
                engine=engine,
                job_id=baseline_job_id,
                tenant_id=ingested.tenant_id,
                board_id=ingested.board_id,
                type="build_baseline",
                phase="process",
                params={},
            )
            replay_run = JobRun(
                engine=engine,
                job_id=replay_job_id,
                tenant_id=ingested.tenant_id,
                board_id=ingested.board_id,
                type="replay",
                phase="process",
                params={},
            )

            async with budget.scope(engine, ingested.tenant_id):
                await build_baseline.build_baseline(baseline_run)

                async with connect(engine) as conn:
                    draft_rows = [
                        dict(row)
                        for row in (
                            await conn.execute(
                                select(draft_decisions)
                                .where(
                                    draft_decisions.c.board_id == ingested.board_id,
                                    draft_decisions.c.tenant_id == ingested.tenant_id,
                                )
                                .order_by(draft_decisions.c.created_at, draft_decisions.c.id)
                            )
                        ).mappings()
                    ]

                ann_vectors = await embeddings.embed([item["statement"] for item in annotated])
                new_drifts = [
                    item
                    for item in planted_drifts
                    if item.get("label") == "new" and item.get("statement")
                ]
                new_drift_vectors = (
                    dict(
                        zip(
                            [item["id"] for item in new_drifts],
                            await embeddings.embed([item["statement"] for item in new_drifts]),
                            strict=True,
                        )
                    )
                    if new_drifts
                    else {}
                )

                default_unmatched_split = "test" if args.split == "all" else args.split
                extracted_eval: list[dict[str, Any]] = []
                draft_to_annotated: dict[UUID, str] = {}
                for draft in draft_rows:
                    payload = draft["decision"]
                    vec = (
                        [float(v) for v in draft["embedding"]]
                        if draft["embedding"] is not None
                        else None
                    )
                    matched_id: str | None = None
                    matched_split = default_unmatched_split
                    for ann, ann_vec in zip(annotated, ann_vectors, strict=True):
                        if metrics.decision_matches(
                            payload.get("quote"), vec, ann.get("quote"), ann_vec
                        ):
                            matched_id = ann["id"]
                            matched_split = ann["split"]
                            draft_to_annotated[draft["id"]] = matched_id
                            break
                    extracted_eval.append(
                        {
                            "id": str(draft["id"]),
                            "match": matched_id,
                            "split": matched_split,
                        }
                    )

                decision_to_annotated: dict[UUID, str] = {}
                async with connect(engine) as conn:
                    accepted: list[tuple[Decision, Any]] = []
                    for draft in draft_rows:
                        payload = draft["decision"]
                        dec_id = uuid4()
                        if draft["id"] in draft_to_annotated:
                            decision_to_annotated[dec_id] = draft_to_annotated[draft["id"]]
                        accepted.append(
                            (
                                Decision(
                                    id=dec_id,
                                    statement=payload["statement"],
                                    spec_statement=payload["statement"],
                                    tile_id=draft["tile_id"],
                                    state=DecisionState.CONFIRMED,
                                    origin="baseline",
                                    quote=payload.get("quote"),
                                    merged_quotes=payload.get("merged_quotes") or [],
                                    source=payload.get("source"),
                                    entities=payload.get("entities") or [],
                                ),
                                draft["embedding"],
                            )
                        )
                    time_zero: datetime = board_row["time_zero"] or datetime.now(UTC)
                    facts: list[Fact] = [DecisionCreated(decision=dec) for dec, _ in accepted]
                    facts.append(
                        BaselineConfirmed(decision_count=len(accepted), time_zero=time_zero)
                    )
                    await eventstore.append(
                        conn,
                        ingested.tenant_id,
                        ingested.board_id,
                        facts,
                        "system",
                        occurred_at=time_zero,
                    )
                    for dec, embedding in accepted:
                        if embedding is not None:
                            await conn.execute(
                                update(decisions)
                                .where(
                                    decisions.c.id == dec.id,
                                    decisions.c.tenant_id == ingested.tenant_id,
                                )
                                .values(embedding=[float(value) for value in embedding])
                            )

                replay_spend_before = await _total_spend(engine, ingested.tenant_id)
                replay_started = time.monotonic()

                async with connect(engine) as conn:
                    pending = [
                        dict(row)
                        for row in (
                            await conn.execute(
                                select(
                                    raw_events.c.id,
                                    raw_events.c.source,
                                    raw_events.c.kind,
                                    raw_events.c.occurred_at,
                                    raw_events.c.payload,
                                )
                                .where(
                                    raw_events.c.tenant_id == ingested.tenant_id,
                                    raw_events.c.board_id == ingested.board_id,
                                    raw_events.c.processed_at.is_(None),
                                )
                                .order_by(raw_events.c.occurred_at, raw_events.c.id)
                            )
                        ).mappings()
                    ]
                    time_zero_dt = board_row["time_zero"]
                    skipped = [
                        row["id"]
                        for row in pending
                        if time_zero_dt is not None and row["occurred_at"] < time_zero_dt
                    ]
                    await replay._mark_processed(conn, replay_run, skipped)
                    snapshots = await replay._snapshots(conn, replay_run)
                    edges = [
                        (row.from_ref, row.to_ref, row.relation)
                        for row in await conn.execute(
                            select(
                                link_map.c.from_ref, link_map.c.to_ref, link_map.c.relation
                            ).where(
                                link_map.c.tenant_id == ingested.tenant_id,
                                link_map.c.board_id == ingested.board_id,
                            )
                        )
                    ]

                skipped_ids = set(skipped)
                normalized = [
                    normalize(
                        row["id"],
                        row["source"],
                        row["kind"],
                        row["occurred_at"],
                        row["payload"] or {},
                    )
                    for row in pending
                    if row["id"] not in skipped_ids
                ]
                changes = group(normalized, edges, settings.grouping_window_days)

                retrieval_cases: list[dict[str, Any]] = []
                relation_pairs: list[tuple[str, str]] = []
                drifts_by_ref: dict[str, list[dict[str, Any]]] = {}
                for drift in planted_drifts:
                    for ref in drift.get("evidence") or []:
                        drifts_by_ref.setdefault(ref, []).append(drift)

                for change in changes:
                    prepared = replay._prepare(change, snapshots)
                    change_refs = {
                        ingested.raw_refs[raw_id]
                        for raw_id in prepared.raw_ids
                        if raw_id in ingested.raw_refs
                    }
                    linked_drifts: list[dict[str, Any]] = []
                    seen_drift_ids: set[str] = set()
                    for ref in change_refs:
                        for drift in drifts_by_ref.get(ref, []):
                            if drift["id"] not in seen_drift_ids:
                                seen_drift_ids.add(drift["id"])
                                linked_drifts.append(drift)
                    is_noise = bool(change_refs) and change_refs.issubset(noise_refs)

                    await budget.check_current()
                    extracted_change = await extraction.extract_from_change(prepared.text)
                    best: dict[UUID, replay.Finding] = {}
                    emerged: list[replay.EmergedDecision] = []
                    threshold = settings.new_decision_threshold

                    for item in extracted_change:
                        vector = (await embeddings.embed([item.statement]))[0]
                        async with connect(engine) as conn:
                            found = await retrieval.candidates(
                                conn, ingested.tenant_id, ingested.board_id, vector
                            )
                        ranked_ann = [
                            decision_to_annotated.get(
                                candidate.decision_id, str(candidate.decision_id)
                            )
                            for candidate in found
                        ]
                        for drift in linked_drifts:
                            if drift.get("decision"):
                                retrieval_cases.append(
                                    {"expected": drift["decision"], "ranked": ranked_ann}
                                )
                        best_similarity = max(
                            (candidate.similarity for candidate in found), default=0.0
                        )
                        related = False
                        verdicts_by_ann: dict[str, str] = {}
                        for candidate, verdict in await classify.classify(
                            item.statement, found, prepared.text
                        ):
                            ann_id = decision_to_annotated.get(candidate.decision_id)
                            if verdict.nli == "neutral":
                                if ann_id:
                                    verdicts_by_ann.setdefault(ann_id, "unrelated")
                                continue
                            related = True
                            ev = replay._evidence(prepared, verdict)
                            pred_label = _map_relation_label(aggregation.relation_for(ev))
                            if ann_id:
                                verdicts_by_ann[ann_id] = pred_label
                            finding = replay.Finding(evidence=ev, verdict=verdict)
                            current = best.get(candidate.decision_id)
                            if current is None or verdict.confidence > current.verdict.confidence:
                                best[candidate.decision_id] = finding
                        for drift in linked_drifts:
                            target_dec = drift.get("decision")
                            expected_rel = DRIFT_EXPECTED_RELATION.get(drift.get("label", ""))
                            if target_dec and expected_rel:
                                predicted = verdicts_by_ann.get(target_dec, "unrelated")
                                relation_pairs.append((expected_rel, predicted))
                        if is_noise:
                            for predicted in verdicts_by_ann.values():
                                relation_pairs.append(("unrelated", predicted))
                        if related or best_similarity >= threshold or not prepared.committed:
                            continue
                        confirmation = await classify.confirm_new_decision(
                            item.statement, found, prepared.text
                        )
                        if not confirmation.adopted:
                            continue
                        async with connect(engine) as conn:
                            targets = await replay._tile_targets(conn, replay_run)
                        tile_id = await replay._choose_tile(targets, item.statement, vector)
                        emerged.append(
                            replay.EmergedDecision(
                                statement=item.statement,
                                quote=item.quote or None,
                                entities=list(item.entities),
                                vector=vector,
                                tile_id=tile_id,
                                evidence=replay._emerged_evidence(
                                    prepared, confirmation.confidence
                                ),
                                rationale=confirmation.rationale,
                                confidence=confirmation.confidence,
                            )
                        )
                    await replay._write_change(
                        replay_run,
                        prepared,
                        replay.ChangeFindings(updates=best, emerged=emerged),
                    )
                await replay._record_first_contacts(replay_run)

                replay_duration = time.monotonic() - replay_started
                replay_spend_after = await _total_spend(engine, ingested.tenant_id)
                replay_cost = max(0.0, replay_spend_after - replay_spend_before)

                async with connect(engine) as conn:
                    transition_rows = [
                        dict(row)
                        for row in (
                            await conn.execute(
                                select(events.c.id, events.c.decision_id, events.c.payload)
                                .where(
                                    events.c.tenant_id == ingested.tenant_id,
                                    events.c.board_id == ingested.board_id,
                                    events.c.type == "transition_proposed",
                                )
                                .order_by(events.c.seq)
                            )
                        ).mappings()
                    ]
                    emerged_rows = [
                        dict(row)
                        for row in (
                            await conn.execute(
                                select(
                                    decisions.c.id,
                                    decisions.c.statement,
                                    decisions.c.quote,
                                    decisions.c.embedding,
                                ).where(
                                    decisions.c.tenant_id == ingested.tenant_id,
                                    decisions.c.board_id == ingested.board_id,
                                    decisions.c.origin == "emerged",
                                )
                            )
                        ).mappings()
                    ]

                emerged_ids = {row["id"] for row in emerged_rows}
                found_drift_ids: set[str] = set()
                produced_drifts: list[dict[str, Any]] = []

                for row in transition_rows:
                    payload = row["payload"] or {}
                    dec_id = row["decision_id"]
                    if dec_id in emerged_ids and payload.get("relation") == "confirms":
                        continue
                    ann_id = decision_to_annotated.get(dec_id)
                    relation = payload.get("relation")
                    matched_drift: str | None = None
                    for drift in planted_drifts:
                        expected_rel = DRIFT_EXPECTED_RELATION.get(drift.get("label", ""))
                        if ann_id and drift.get("decision") == ann_id and expected_rel == relation:
                            matched_drift = drift["id"]
                            found_drift_ids.add(drift["id"])
                            break
                    produced_drifts.append({"id": str(row["id"]), "planted": matched_drift})

                for row in emerged_rows:
                    vec = (
                        [float(v) for v in row["embedding"]]
                        if row["embedding"] is not None
                        else None
                    )
                    matched_new: str | None = None
                    for drift in new_drifts:
                        d_vec = new_drift_vectors.get(drift["id"])
                        if metrics.decision_matches(row["quote"], vec, None, d_vec):
                            matched_new = drift["id"]
                            found_drift_ids.add(drift["id"])
                            break
                    produced_drifts.append({"id": str(row["id"]), "planted": matched_new})

            measured = {
                "annotated": annotated,
                "extracted": extracted_eval,
                "retrieval": {"k": settings.retrieval_top_k, "cases": retrieval_cases},
                "relations": {"labels": list(metrics.RELATION_LABELS), "pairs": relation_pairs},
                "drifts": {
                    "planted": planted_drifts,
                    "found": sorted(found_drift_ids),
                    "produced": produced_drifts,
                },
                "cost_usd": replay_cost,
                "duration_s": replay_duration,
                "events": len(normalized),
            }
            report = build_report(measured, split=args.split)
            write_report(report, args.out_dir)
            return report
        finally:
            await engine.dispose()


def main(argv: Sequence[str] | None = None) -> dict[str, Any]:
    args = parse_args(argv)
    return asyncio.run(_run_eval_async(args))


if __name__ == "__main__":
    main()
