import argparse
import asyncio
import json
import os
import time
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import metrics
from tune import NAMES, SpendLimitExceeded, budget_floor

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


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Evaluate the Helmuth pipeline on the scenario")
    parser.add_argument("--split", choices=("test", "tune", "all"), default="test")
    parser.add_argument("--thresholds", type=Path, default=None)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--max-usd", type=float, default=10.0)
    return parser.parse_args(list(argv) if argv is not None else None)


def build_report(measured: Mapping[str, Any], split: str = "test") -> dict[str, Any]:
    effective_split = None if split == "all" else split
    extraction_split = metrics.extraction_metrics(
        measured["extracted"], measured["annotated"], split=effective_split
    )
    extraction_all = metrics.extraction_metrics(
        measured["extracted"], measured["annotated"], split=None
    )
    extraction: dict[str, Any] = {
        **extraction_split,
        "precision_all": extraction_all["precision"],
    }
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
            "extraction_recall": extraction_split["recall"]["value"],
            "extraction_precision": extraction_split["precision"]["value"],
            "drift_recall": drifts_recall["value"],
            "false_drifts": drifts_false["value"],
            "cost_usd": cost_value,
            "duration_s": duration_seconds,
        }
    )
    report: dict[str, Any] = {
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
    if "thresholds" in measured:
        report["thresholds"] = {
            str(key): float(value) for key, value in measured["thresholds"].items()
        }
        report["thresholds_source"] = str(measured.get("thresholds_source") or "default")
    return report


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
    prec_all = extraction.get("precision_all")
    rec = extraction["recall"]
    rk = retrieval["recall_at_k"]
    acc = relations["accuracy"]
    d_rec = drifts["recall"]
    f_drifts = drifts["false_drifts"]

    extraction_lines = [
        f"- Precision ({split}): {prec['value']:.1%} ({prec['hits']}/{prec['total']})",
    ]
    if prec_all is not None:
        extraction_lines.append(
            f"- Precision (scenario completo): "
            f"{prec_all['value']:.1%} ({prec_all['hits']}/{prec_all['total']})"
        )
    extraction_lines.append(
        f"- Recall ({split}): {rec['value']:.1%} ({rec['hits']}/{rec['total']})"
    )

    lines.extend(
        [
            "",
            "## Estrazione",
            "",
            *extraction_lines,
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

    thresholds = report.get("thresholds")
    if thresholds:
        source = report.get("thresholds_source", "default")
        lines.extend(["## Soglie", "", f"- Origine: {source}"])
        ordered = [name for name in NAMES if name in thresholds]
        ordered.extend(name for name in thresholds if name not in ordered)
        for name in ordered:
            lines.append(f"- `{name}={thresholds[name]}`")
        lines.append("")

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


@contextmanager
def _instrument_pipeline(
    *,
    check_spend: Any,
    raw_refs: Mapping[UUID, str],
    planted_drifts: Sequence[Mapping[str, Any]],
    noise_refs: set[str],
    decision_to_annotated: Mapping[UUID, str],
    retrieval_cases: list[dict[str, Any]],
    relation_pairs: list[tuple[str, str]],
    counters: dict[str, int],
) -> Iterator[None]:
    from helmuth.domain import aggregation
    from helmuth.jobs import replay
    from helmuth.models import budget
    from helmuth.pipeline import classify, extraction, retrieval

    orig_check_current = budget.check_current
    orig_findings = replay._findings
    orig_extract_change = extraction.extract_from_change
    orig_candidates = retrieval.candidates
    orig_classify = classify.classify

    drifts_by_ref: dict[str, list[Mapping[str, Any]]] = {}
    for drift in planted_drifts:
        for ref in drift.get("evidence") or []:
            drifts_by_ref.setdefault(ref, []).append(drift)

    active: dict[str, Any] = {"prepared": None, "drifts": [], "is_noise": False}

    async def wrapped_check_current() -> None:
        await check_spend()
        await orig_check_current()

    async def wrapped_findings(run: Any, prepared: Any) -> Any:
        await check_spend()
        change_refs = {raw_refs[raw_id] for raw_id in prepared.raw_ids if raw_id in raw_refs}
        linked_drifts: list[Mapping[str, Any]] = []
        seen: set[str] = set()
        for ref in change_refs:
            for drift in drifts_by_ref.get(ref, []):
                drift_id = str(drift["id"])
                if drift_id not in seen:
                    seen.add(drift_id)
                    linked_drifts.append(drift)
        active["prepared"] = prepared
        active["drifts"] = linked_drifts
        active["is_noise"] = bool(change_refs) and change_refs.issubset(noise_refs)
        counters["events"] += len(prepared.raw_ids)
        try:
            return await orig_findings(run, prepared)
        finally:
            active["prepared"] = None
            active["drifts"] = []
            active["is_noise"] = False

    async def wrapped_extract_change(text: str) -> Any:
        await check_spend()
        return await orig_extract_change(text)

    async def wrapped_candidates(conn: Any, tenant_id: UUID, board_id: UUID, vector: Any) -> Any:
        found = await orig_candidates(conn, tenant_id, board_id, vector)
        ranked_ann = [
            decision_to_annotated.get(candidate.decision_id, str(candidate.decision_id))
            for candidate in found
        ]
        for drift in active["drifts"]:
            if drift.get("decision"):
                retrieval_cases.append({"expected": drift["decision"], "ranked": ranked_ann})
        return found

    async def wrapped_classify(statement: str, found: Any, change_text: str) -> Any:
        paired = await orig_classify(statement, found, change_text)
        prepared = active["prepared"]
        if prepared is None:
            return paired
        verdicts_by_ann: dict[str, str] = {}
        for candidate, verdict in paired:
            ann_id = decision_to_annotated.get(candidate.decision_id)
            if not ann_id:
                continue
            if verdict.nli == "neutral":
                verdicts_by_ann.setdefault(ann_id, "unrelated")
            else:
                ev = replay._evidence(prepared, verdict)
                verdicts_by_ann[ann_id] = _map_relation_label(aggregation.relation_for(ev))
        for drift in active["drifts"]:
            target_dec = drift.get("decision")
            expected_rel = metrics.DRIFT_EXPECTED_RELATION.get(str(drift.get("label") or ""))
            if target_dec and expected_rel:
                predicted = verdicts_by_ann.get(str(target_dec), "unrelated")
                relation_pairs.append((expected_rel, predicted))
        if active["is_noise"]:
            for predicted in verdicts_by_ann.values():
                relation_pairs.append(("unrelated", predicted))
        return paired

    budget.check_current = wrapped_check_current
    replay._findings = wrapped_findings
    extraction.extract_from_change = wrapped_extract_change
    retrieval.candidates = wrapped_candidates
    classify.classify = wrapped_classify
    try:
        yield
    finally:
        budget.check_current = orig_check_current
        replay._findings = orig_findings
        extraction.extract_from_change = orig_extract_change
        retrieval.candidates = orig_candidates
        classify.classify = orig_classify


async def _run_eval_async(args: argparse.Namespace) -> dict[str, Any]:
    import fake_ingest
    from sqlalchemy import select, update

    from helmuth import eventstore
    from helmuth.config import get_settings
    from helmuth.db.engine import connect, create_engine
    from helmuth.db.tables import (
        boards,
        chunks,
        decisions,
        draft_decisions,
        events,
        jobs,
        spec_documents,
    )
    from helmuth.demo.scenario import load_scenario
    from helmuth.domain.models import (
        BaselineConfirmed,
        Decision,
        DecisionCreated,
        DecisionState,
        Fact,
    )
    from helmuth.jobs import build_baseline, replay
    from helmuth.jobs.registry import JobRun
    from helmuth.models import budget, embeddings

    thresholds_path = args.thresholds
    if thresholds_path is None and DEFAULT_THRESHOLDS_PATH.is_file():
        thresholds_path = DEFAULT_THRESHOLDS_PATH
    thresholds_source = "default"
    if thresholds_path is not None and thresholds_path.is_file():
        _load_env_file(thresholds_path)
        thresholds_source = str(thresholds_path)

    scenario = load_scenario()
    annotated = scenario["decisions"]
    planted_drifts = scenario["drifts"]
    noise_refs = set(scenario.get("noise") or [])

    with budget_floor(args.max_usd), fake_ingest.postgres_database():
        settings = get_settings()
        used_thresholds = {
            "TILE_ASSIGN_HIGH": settings.tile_assign_high,
            "TILE_ASSIGN_LOW": settings.tile_assign_low,
            "DEDUPE_THRESHOLD": settings.dedupe_threshold,
            "NEW_DECISION_THRESHOLD": settings.new_decision_threshold,
        }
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
                chunk_rows = list(
                    (
                        await conn.execute(
                            select(chunks.c.id, chunks.c.text)
                            .join(spec_documents, spec_documents.c.id == chunks.c.document_id)
                            .where(spec_documents.c.board_id == ingested.board_id)
                        )
                    ).mappings()
                )

            chunk_splits: dict[UUID, list[str]] = {}
            for chunk_row in chunk_rows:
                splits = [
                    str(ann["split"])
                    for ann in annotated
                    if metrics.quote_matches(ann.get("quote"), chunk_row["text"])
                ]
                if splits:
                    chunk_splits[chunk_row["id"]] = splits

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

            async def check_spend() -> float:
                spent = await _total_spend(engine, ingested.tenant_id)
                if args.max_usd < 0 or spent > args.max_usd:
                    raise SpendLimitExceeded(
                        f"Spent {spent:.4f} USD exceeds --max-usd ({args.max_usd:.2f} USD)"
                    )
                return spent

            retrieval_cases: list[dict[str, Any]] = []
            relation_pairs: list[tuple[str, str]] = []
            counters = {"events": 0}
            decision_to_annotated: dict[UUID, str] = {}
            decision_tiles: dict[UUID, UUID | None] = {}

            async with budget.scope(engine, ingested.tenant_id):
                with _instrument_pipeline(
                    check_spend=check_spend,
                    raw_refs=ingested.raw_refs,
                    planted_drifts=planted_drifts,
                    noise_refs=noise_refs,
                    decision_to_annotated=decision_to_annotated,
                    retrieval_cases=retrieval_cases,
                    relation_pairs=relation_pairs,
                    counters=counters,
                ):
                    await check_spend()
                    await build_baseline.build_baseline(baseline_run)
                    await check_spend()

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

                    raw_extracted_eval: list[dict[str, Any]] = []
                    draft_to_annotated: dict[UUID, str] = {}
                    for draft in draft_rows:
                        payload = draft["decision"]
                        vec = (
                            [float(v) for v in draft["embedding"]]
                            if draft["embedding"] is not None
                            else None
                        )
                        matched_id: str | None = None
                        for ann, ann_vec in zip(annotated, ann_vectors, strict=True):
                            if metrics.decision_matches(
                                payload.get("quote"), vec, ann.get("quote"), ann_vec
                            ):
                                matched_id = ann["id"]
                                draft_to_annotated[draft["id"]] = matched_id
                                break
                        raw_extracted_eval.append(
                            {
                                "id": str(draft["id"]),
                                "match": matched_id,
                                "chunk_id": draft["chunk_id"],
                            }
                        )

                    extracted_eval = metrics.assign_unmatched_splits(
                        raw_extracted_eval, annotated, chunk_splits=chunk_splits
                    )

                    async with connect(engine) as conn:
                        accepted: list[tuple[Decision, Any]] = []
                        for draft in draft_rows:
                            payload = draft["decision"]
                            dec_id = uuid4()
                            if draft["id"] in draft_to_annotated:
                                decision_to_annotated[dec_id] = draft_to_annotated[draft["id"]]
                            decision_tiles[dec_id] = draft["tile_id"]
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

                    replay_spend_before = await check_spend()
                    replay_started = time.monotonic()
                    await replay.replay(replay_run)
                    replay_duration = time.monotonic() - replay_started
                    replay_spend_after = await _total_spend(engine, ingested.tenant_id)
                    replay_cost = max(0.0, replay_spend_after - replay_spend_before)

                async with connect(engine) as conn:
                    event_rows = [
                        dict(row)
                        for row in (
                            await conn.execute(
                                select(
                                    events.c.id,
                                    events.c.type,
                                    events.c.decision_id,
                                    events.c.actor,
                                    events.c.payload,
                                )
                                .where(
                                    events.c.tenant_id == ingested.tenant_id,
                                    events.c.board_id == ingested.board_id,
                                    events.c.type.in_(
                                        (
                                            "transition_proposed",
                                            "evidence_added",
                                            "transition_reviewed",
                                        )
                                    ),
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

                drift_eval = metrics.evaluate_drifts(
                    event_rows,
                    emerged_rows,
                    decision_to_annotated,
                    decision_tiles,
                    planted_drifts,
                    new_drift_vectors,
                )

            measured = {
                "annotated": annotated,
                "extracted": extracted_eval,
                "retrieval": {"k": settings.retrieval_top_k, "cases": retrieval_cases},
                "relations": {"labels": list(metrics.RELATION_LABELS), "pairs": relation_pairs},
                "drifts": {
                    "planted": planted_drifts,
                    "found": drift_eval["found"],
                    "produced": drift_eval["produced"],
                },
                "cost_usd": replay_cost,
                "duration_s": replay_duration,
                "events": counters["events"],
                "thresholds": used_thresholds,
                "thresholds_source": thresholds_source,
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
