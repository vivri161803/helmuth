import argparse
import asyncio
import hashlib
import itertools
import json
from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any
from uuid import UUID

NAMES: tuple[str, ...] = (
    "TILE_ASSIGN_HIGH",
    "TILE_ASSIGN_LOW",
    "DEDUPE_THRESHOLD",
    "NEW_DECISION_THRESHOLD",
)

EVAL_DIR = Path(__file__).resolve().parent
DEFAULT_OUT_PATH = EVAL_DIR / "results" / "thresholds.env"
DEFAULT_CACHE_DIR = EVAL_DIR / "results" / "cache"


class SpendLimitExceeded(RuntimeError):
    pass


def default_grid() -> dict[str, list[float]]:
    return {
        "TILE_ASSIGN_HIGH": [0.45, 0.5, 0.55, 0.6, 0.65, 0.7],
        "TILE_ASSIGN_LOW": [0.2, 0.25, 0.3, 0.35, 0.4, 0.45],
        "DEDUPE_THRESHOLD": [0.75, 0.8, 0.85, 0.9, 0.95],
        "NEW_DECISION_THRESHOLD": [0.2, 0.25, 0.3, 0.35, 0.4, 0.45, 0.5],
    }


def write_thresholds(thresholds: Mapping[str, float], out_path: Path | str) -> Path:
    target = Path(out_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    ordered = [name for name in NAMES if name in thresholds]
    ordered.extend(name for name in thresholds if name not in ordered)
    lines = [f"{name}={thresholds[name]:.2f}" for name in ordered]
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target


def tune(
    questions: Iterable[Any],
    call: Callable[[Any], tuple[Any, float]],
    evaluate: Callable[[dict[str, float], dict[Any, Any]], float],
    out_path: Path | str,
    max_usd: float = 10.0,
    grid: Mapping[str, Sequence[float]] | None = None,
) -> dict[str, float]:
    chosen_grid = dict(default_grid() if grid is None else grid)
    answers: dict[Any, Any] = {}
    spent = 0.0
    if max_usd < 0:
        raise SpendLimitExceeded(f"Spent {spent:.4f} USD exceeds --max-usd ({max_usd:.2f} USD)")
    for question in questions:
        if question in answers:
            continue
        answer, cost = call(question)
        spent += float(cost)
        if spent > max_usd:
            raise SpendLimitExceeded(f"Spent {spent:.4f} USD exceeds --max-usd ({max_usd:.2f} USD)")
        answers[question] = answer

    keys = list(chosen_grid)
    best_thresholds: dict[str, float] | None = None
    best_score = float("-inf")
    for combination in itertools.product(*(chosen_grid[key] for key in keys)):
        thresholds = {key: float(value) for key, value in zip(keys, combination, strict=True)}
        score = float(evaluate(thresholds, answers))
        if best_thresholds is None or score > best_score:
            best_score = score
            best_thresholds = thresholds

    if best_thresholds is None:
        raise ValueError("Grid produced no threshold combinations")
    write_thresholds(best_thresholds, out_path)
    return best_thresholds


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Tune Helmuth pipeline thresholds")
    parser.add_argument("--max-usd", type=float, default=10.0)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT_PATH)
    parser.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE_DIR)
    return parser.parse_args(list(argv) if argv is not None else None)


def _cache_key(kind: str, model: str, payload: Any) -> str:
    body = json.dumps({"kind": kind, "model": model, "payload": payload}, sort_keys=True)
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def _cache_read(cache_dir: Path, key: str) -> Any | None:
    path = cache_dir / f"{key}.json"
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def _cache_write(cache_dir: Path, key: str, value: Any) -> None:
    cache_dir.mkdir(parents=True, exist_ok=True)
    path = cache_dir / f"{key}.json"
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


async def _current_spend(engine: Any, tenant_id: UUID) -> float:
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


async def _run_tuning_async(args: argparse.Namespace) -> dict[str, float]:
    import fake_ingest
    import metrics
    from sqlalchemy import select

    from helmuth.config import get_settings
    from helmuth.db.engine import connect, create_engine
    from helmuth.db.tables import chunks, link_map, raw_events, spec_documents, tiles
    from helmuth.demo.scenario import load_scenario
    from helmuth.domain import aggregation
    from helmuth.ingest.grouping import group
    from helmuth.ingest.normalize import normalize
    from helmuth.jobs import replay
    from helmuth.models import budget, embeddings, judge, prompts
    from helmuth.pipeline import classify, dedupe, extraction, quote_check, tile_assign
    from helmuth.pipeline.retrieval import Candidate as RetrievalCandidate
    from helmuth.pipeline.similarity import cosine

    settings = get_settings()
    grid = default_grid()
    min_low = min(grid["TILE_ASSIGN_LOW"])
    max_high = max(grid["TILE_ASSIGN_HIGH"])
    min_dedupe = min(grid["DEDUPE_THRESHOLD"])
    max_new = max(grid["NEW_DECISION_THRESHOLD"])
    cache_dir: Path = args.cache_dir
    scenario = load_scenario()
    annotated = scenario["decisions"]
    planted_drifts = scenario["drifts"]

    with fake_ingest.postgres_database():
        engine = create_engine()
        try:
            ingested = await fake_ingest.ingest_scenario(engine, scenario)
            async with budget.scope(engine, ingested.tenant_id):

                async def check_spend() -> float:
                    spent = await _current_spend(engine, ingested.tenant_id)
                    if spent > args.max_usd:
                        raise SpendLimitExceeded(
                            f"Spent {spent:.4f} USD exceeds --max-usd ({args.max_usd:.2f} USD)"
                        )
                    return spent

                async def cached_embed(texts: list[str]) -> list[list[float]]:
                    vectors: list[list[float] | None] = [None] * len(texts)
                    missing: list[tuple[int, str, str]] = []
                    for index, text in enumerate(texts):
                        key = _cache_key("embed", settings.embed_model, text)
                        cached = _cache_read(cache_dir, key)
                        if cached is not None:
                            vectors[index] = cached["vector"]
                        else:
                            missing.append((index, text, key))
                    if missing:
                        await check_spend()
                        fresh = await embeddings.embed([item[1] for item in missing])
                        await check_spend()
                        for (index, _, key), vector in zip(missing, fresh, strict=True):
                            vectors[index] = vector
                            _cache_write(cache_dir, key, {"vector": vector})
                    return [vec for vec in vectors if vec is not None]

                async def cached_judge(kind: str, schema: Any, prompt: str) -> tuple[Any, float]:
                    key = _cache_key(kind, settings.judge_model, prompt)
                    cached = _cache_read(cache_dir, key)
                    if cached is not None:
                        return schema.model_validate(cached["result"]), 0.0
                    before = await check_spend()
                    result = await judge.call(schema, prompt)
                    after = await _current_spend(engine, ingested.tenant_id)
                    _cache_write(cache_dir, key, {"result": result.model_dump(mode="json")})
                    return result, max(0.0, after - before)

                async with connect(engine) as conn:
                    chunk_rows = list(
                        (
                            await conn.execute(
                                select(chunks.c.id, chunks.c.section_path, chunks.c.text)
                                .join(spec_documents, spec_documents.c.id == chunks.c.document_id)
                                .where(spec_documents.c.board_id == ingested.board_id)
                                .order_by(spec_documents.c.created_at, chunks.c.created_at)
                            )
                        ).mappings()
                    )
                    tile_rows = [
                        dict(row)
                        for row in (
                            await conn.execute(
                                select(tiles)
                                .where(
                                    tiles.c.board_id == ingested.board_id,
                                    tiles.c.deleted_at.is_(None),
                                )
                                .order_by(tiles.c.created_at, tiles.c.id)
                            )
                        ).mappings()
                    ]
                    raw_rows = [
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
                                .where(raw_events.c.board_id == ingested.board_id)
                                .order_by(raw_events.c.occurred_at, raw_events.c.id)
                            )
                        ).mappings()
                    ]
                    edge_rows = [
                        (row.from_ref, row.to_ref, row.relation)
                        for row in await conn.execute(
                            select(
                                link_map.c.from_ref, link_map.c.to_ref, link_map.c.relation
                            ).where(link_map.c.board_id == ingested.board_id)
                        )
                    ]

                extracted_items: list[dict[str, Any]] = []
                for chunk_row in chunk_rows:
                    prompt = prompts.extraction(chunk_row["section_path"], chunk_row["text"])
                    found, _ = await cached_judge("extract_spec", extraction.Extraction, prompt)
                    await check_spend()
                    for item in found.decisions:
                        if not item.statement.strip():
                            continue
                        located = quote_check.locate(item.quote, chunk_row["text"])
                        if located is None:
                            continue
                        start, end = located
                        extracted_items.append(
                            {
                                "statement": item.statement,
                                "quote": chunk_row["text"][start:end],
                            }
                        )

                targets = [
                    tile_assign.TileTarget(id=row["id"], text=tile_assign.tile_text(row))
                    for row in tile_rows
                ]
                tile_titles = [str(row["title"]) for row in tile_rows]
                embed_inputs = (
                    [target.text for target in targets]
                    + [item["statement"] for item in extracted_items]
                    + [item["statement"] for item in annotated]
                    + [
                        item["statement"]
                        for item in planted_drifts
                        if item.get("label") == "new" and item.get("statement")
                    ]
                )
                all_vectors = await cached_embed(embed_inputs)
                offset = 0
                tile_vectors = all_vectors[offset : offset + len(targets)]
                offset += len(targets)
                cand_vectors = all_vectors[offset : offset + len(extracted_items)]
                offset += len(extracted_items)
                ann_vectors = all_vectors[offset : offset + len(annotated)]
                offset += len(annotated)
                new_drift_ids = [
                    item["id"]
                    for item in planted_drifts
                    if item.get("label") == "new" and item.get("statement")
                ]
                new_drift_vectors = dict(zip(new_drift_ids, all_vectors[offset:], strict=True))

                for item, vector in zip(extracted_items, cand_vectors, strict=True):
                    item["vector"] = vector
                    scores = [cosine(vector, tv) for tv in tile_vectors]
                    best_tile_idx = max(range(len(targets)), key=lambda i: scores[i])
                    item["best_tile_idx"] = best_tile_idx
                    item["best_tile_score"] = scores[best_tile_idx]
                    item["match"] = None
                    for ann, ann_vec in zip(annotated, ann_vectors, strict=True):
                        if metrics.decision_matches(
                            item["quote"], vector, ann.get("quote"), ann_vec
                        ):
                            item["match"] = ann["id"]
                            break

                snapshots: dict[str, dict[str, Any]] = {}
                for raw_row in raw_rows:
                    payload = raw_row["payload"] or {}
                    if raw_row["source"] == "bitbucket" and raw_row["kind"] == "pull_request":
                        snapshots[f"bitbucket:pr:{payload['id']}"] = {
                            "pr_state": payload.get("state"),
                            "url": payload.get("url"),
                        }
                    elif raw_row["source"] == "jira":
                        snap = payload.get("issue") or {}
                        if snap.get("key"):
                            snapshots[f"jira:issue:{snap['key']}"] = snap

                normalized = [
                    normalize(
                        raw_row["id"],
                        raw_row["source"],
                        raw_row["kind"],
                        raw_row["occurred_at"],
                        raw_row["payload"],
                    )
                    for raw_row in raw_rows
                ]
                changes = group(normalized, edge_rows, settings.grouping_window_days)

                baseline_pairs = [
                    (ann["id"], ann["statement"], ann_vec)
                    for ann, ann_vec in zip(annotated, ann_vectors, strict=True)
                ]
                change_records: list[dict[str, Any]] = []
                questions: list[tuple[Any, ...]] = []
                options = [(idx, target.text) for idx, target in enumerate(targets)]

                for i in range(len(extracted_items)):
                    if min_low <= extracted_items[i]["best_tile_score"] < max_high:
                        questions.append(("tile_choice", extracted_items[i]["statement"]))
                    for j in range(i + 1, len(extracted_items)):
                        if (
                            cosine(extracted_items[i]["vector"], extracted_items[j]["vector"])
                            >= min_dedupe
                        ):
                            questions.append(
                                (
                                    "same_decision",
                                    extracted_items[i]["statement"],
                                    extracted_items[j]["statement"],
                                )
                            )

                for change in changes:
                    prepared = replay._prepare(change, snapshots)
                    extract_prompt = prompts.change_extraction(prepared.text)
                    found_change, _ = await cached_judge(
                        "extract_change", extraction.Extraction, extract_prompt
                    )
                    await check_spend()
                    for dec in found_change.decisions:
                        if not dec.statement.strip():
                            continue
                        vec = (await cached_embed([dec.statement]))[0]
                        ranked = sorted(
                            (
                                (ann_id, stmt, cosine(vec, ann_vec))
                                for ann_id, stmt, ann_vec in baseline_pairs
                            ),
                            key=lambda item: item[2],
                            reverse=True,
                        )[: settings.retrieval_top_k]
                        cand_objs = [
                            RetrievalCandidate(
                                decision_id=UUID(int=idx), statement=stmt, similarity=sim
                            )
                            for idx, (_, stmt, sim) in enumerate(ranked)
                        ]
                        idx_to_ann = {
                            UUID(int=idx): ann_id for idx, (ann_id, _, _) in enumerate(ranked)
                        }
                        best_sim = max((c.similarity for c in cand_objs), default=0.0)
                        cls_prompt = prompts.classification(
                            dec.statement, [c.statement for c in cand_objs], prepared.text
                        )
                        cls_result, _ = await cached_judge(
                            "classify", classify.Classification, cls_prompt
                        )
                        await check_spend()
                        transitions: list[tuple[str, str]] = []
                        related = False
                        for verdict in cls_result.verdicts:
                            if not (0 <= verdict.candidate < len(cand_objs)):
                                continue
                            if verdict.nli == "neutral":
                                continue
                            related = True
                            ev = replay._evidence(prepared, verdict)
                            rel = aggregation.relation_for(ev)
                            if rel in replay.CHANGING_RELATIONS:
                                ann_id = idx_to_ann[cand_objs[verdict.candidate].decision_id]
                                transitions.append((ann_id, rel))
                        confirm_q: tuple[Any, ...] | None = None
                        if not related and prepared.committed and best_sim < max_new:
                            confirm_q = (
                                "confirm_new",
                                dec.statement,
                                tuple(c.statement for c in cand_objs),
                                prepared.text,
                            )
                            questions.append(confirm_q)
                        change_records.append(
                            {
                                "statement": dec.statement,
                                "quote": dec.quote,
                                "vector": vec,
                                "transitions": transitions,
                                "related": related,
                                "committed": prepared.committed,
                                "best_sim": best_sim,
                                "confirm_q": confirm_q,
                            }
                        )

                spent_so_far = await check_spend()
                remaining_usd = max(0.0, args.max_usd - spent_so_far)

                async def _ask_async(question: tuple[Any, ...]) -> tuple[Any, float]:
                    kind = question[0]
                    if kind == "tile_choice":
                        prompt = prompts.tile_choice(question[1], options)
                        res, cost = await cached_judge(
                            "tile_choice", tile_assign.TileChoice, prompt
                        )
                        return res.area, cost
                    if kind == "same_decision":
                        prompt = prompts.same_decision(question[1], question[2])
                        res, cost = await cached_judge("same_decision", dedupe.SameDecision, prompt)
                        return res.same, cost
                    prompt = prompts.confirm_new_decision(
                        question[1], list(question[2]), question[3]
                    )
                    res, cost = await cached_judge(
                        "confirm_new", classify.NewDecisionConfirmation, prompt
                    )
                    return res.adopted, cost

                prefetched: dict[tuple[Any, ...], tuple[Any, float]] = {}
                running_spend = spent_so_far
                for question in dict.fromkeys(questions):
                    answer, cost = await _ask_async(question)
                    running_spend += cost
                    if running_spend > args.max_usd:
                        raise SpendLimitExceeded(
                            f"Spent {running_spend:.4f} USD exceeds "
                            f"--max-usd ({args.max_usd:.2f} USD)"
                        )
                    prefetched[question] = (answer, cost)

                def call_cached(question: tuple[Any, ...]) -> tuple[Any, float]:
                    return prefetched[question]

                expected_by_id = {item["id"]: item for item in annotated}
                expected_relation_map = {
                    "superseded": "supersedes",
                    "tile_change": "supersedes",
                    "challenged": "challenges",
                    "abandoned": "abandons",
                }
                tune_annotated = [item for item in annotated if item.get("split") == "tune"]
                tune_ann_ids = {item["id"] for item in tune_annotated}

                def evaluate_grid(thresholds: dict[str, float], answers: dict[Any, Any]) -> float:
                    high = thresholds["TILE_ASSIGN_HIGH"]
                    low = thresholds["TILE_ASSIGN_LOW"]
                    dedupe_t = thresholds["DEDUPE_THRESHOLD"]
                    new_t = thresholds["NEW_DECISION_THRESHOLD"]
                    if low > high:
                        return -1.0

                    kept: list[dict[str, Any]] = []
                    for item in extracted_items:
                        duplicate = False
                        for existing in kept:
                            if cosine(item["vector"], existing["vector"]) < dedupe_t:
                                continue
                            key_a = ("same_decision", existing["statement"], item["statement"])
                            key_b = ("same_decision", item["statement"], existing["statement"])
                            same = answers.get(key_a, answers.get(key_b, False))
                            if same:
                                duplicate = True
                                break
                        if not duplicate:
                            kept.append(item)

                    tune_kept = [
                        item
                        for item in kept
                        if item["match"] is None or item["match"] in tune_ann_ids
                    ]
                    matched_kept = [item for item in kept if item["match"] in tune_ann_ids]
                    dedupe_prec = len(matched_kept) / len(tune_kept) if tune_kept else 0.0
                    dedupe_rec = (
                        len({item["match"] for item in matched_kept}) / len(tune_ann_ids)
                        if tune_ann_ids
                        else 0.0
                    )
                    dedupe_f1 = metrics.f1_score(dedupe_prec, dedupe_rec)

                    tile_hits = 0
                    for item in matched_kept:
                        ann = expected_by_id[item["match"]]
                        expected_tile = None if ann.get("tile") == "other" else ann.get("tile")
                        score = item["best_tile_score"]
                        if score >= high:
                            predicted_tile: str | None = tile_titles[item["best_tile_idx"]]
                        elif score < low:
                            predicted_tile = None
                        else:
                            area = answers.get(("tile_choice", item["statement"]), -1)
                            predicted_tile = (
                                tile_titles[area] if 0 <= area < len(tile_titles) else None
                            )
                        if predicted_tile == expected_tile:
                            tile_hits += 1
                    tile_acc = tile_hits / len(matched_kept) if matched_kept else 0.0

                    found_drifts: set[str] = set()
                    produced: list[dict[str, Any]] = []
                    for rec in change_records:
                        for ann_id, rel in rec["transitions"]:
                            matched_drift = None
                            for drift in planted_drifts:
                                expected_rel = expected_relation_map.get(drift.get("label", ""))
                                if drift.get("decision") == ann_id and expected_rel == rel:
                                    matched_drift = drift["id"]
                                    found_drifts.add(drift["id"])
                                    break
                            produced.append({"planted": matched_drift})
                        if (
                            not rec["related"]
                            and rec["committed"]
                            and rec["best_sim"] < new_t
                            and rec["confirm_q"] is not None
                            and answers.get(rec["confirm_q"], False)
                        ):
                            matched_new = None
                            for drift in planted_drifts:
                                if drift.get("label") != "new":
                                    continue
                                d_vec = new_drift_vectors.get(drift["id"])
                                if metrics.decision_matches(
                                    rec["quote"], rec["vector"], None, d_vec
                                ):
                                    matched_new = drift["id"]
                                    found_drifts.add(drift["id"])
                                    break
                            produced.append({"planted": matched_new})

                    d_recall = metrics.drift_recall(planted_drifts, found_drifts, split="tune")[
                        "value"
                    ]
                    f_drifts = metrics.false_drifts(produced)["value"]
                    tune_produced = [item for item in produced if item["planted"] is not None]
                    d_prec = len(tune_produced) / len(produced) if produced else 0.0
                    drift_f1 = metrics.f1_score(float(d_prec), float(d_recall))
                    penalty = (10.0 + f_drifts) if f_drifts > 3 else 0.0
                    return dedupe_f1 + tile_acc + drift_f1 - penalty

                return tune(
                    questions,
                    call_cached,
                    evaluate_grid,
                    args.out,
                    max_usd=remaining_usd,
                    grid=grid,
                )
        finally:
            await engine.dispose()


def main(argv: Sequence[str] | None = None) -> dict[str, float]:
    args = parse_args(argv)
    return asyncio.run(_run_tuning_async(args))


if __name__ == "__main__":
    main()
