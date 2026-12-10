import argparse
import asyncio
import hashlib
import itertools
import json
import os
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager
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


@contextmanager
def budget_floor(max_usd: float) -> Iterator[None]:
    from helmuth.config import get_settings

    previous_tenant = os.environ.get("TENANT_DAILY_BUDGET_USD")
    previous_global = os.environ.get("GLOBAL_DAILY_BUDGET_USD")
    current = get_settings()
    os.environ["TENANT_DAILY_BUDGET_USD"] = str(max(current.tenant_daily_budget_usd, max_usd))
    os.environ["GLOBAL_DAILY_BUDGET_USD"] = str(max(current.global_daily_budget_usd, max_usd))
    try:
        yield
    finally:
        if previous_tenant is None:
            os.environ.pop("TENANT_DAILY_BUDGET_USD", None)
        else:
            os.environ["TENANT_DAILY_BUDGET_USD"] = previous_tenant
        if previous_global is None:
            os.environ.pop("GLOBAL_DAILY_BUDGET_USD", None)
        else:
            os.environ["GLOBAL_DAILY_BUDGET_USD"] = previous_global


def default_grid() -> dict[str, list[float]]:
    return {
        "TILE_ASSIGN_HIGH": [0.45, 0.5, 0.55, 0.6, 0.65, 0.7],
        "TILE_ASSIGN_LOW": [0.1, 0.15, 0.2, 0.25, 0.3, 0.35, 0.4, 0.45],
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


def _dedupe_extracted(
    extracted_items: Sequence[dict[str, Any]],
    threshold: float,
    same_answers: Mapping[tuple[Any, ...], bool],
) -> list[dict[str, Any]]:
    from helmuth.pipeline.similarity import cosine

    kept: list[dict[str, Any]] = []
    for item in extracted_items:
        duplicate = False
        for existing in kept:
            if cosine(item["vector"], existing["vector"]) < threshold:
                continue
            key_a = ("same_decision", existing["statement"], item["statement"])
            key_b = ("same_decision", item["statement"], existing["statement"])
            if same_answers.get(key_a, same_answers.get(key_b, False)):
                duplicate = True
                break
        if not duplicate:
            kept.append(item)
    return kept


def _predict_tile(
    statement: str,
    best_tile_idx: int,
    best_tile_score: float,
    tile_titles: Sequence[str],
    high: float,
    low: float,
    answers: Mapping[Any, Any],
) -> str | None:
    if best_tile_score >= high:
        return tile_titles[best_tile_idx]
    if best_tile_score < low:
        return None
    area = int(answers.get(("tile_choice", statement), -1))
    return tile_titles[area] if 0 <= area < len(tile_titles) else None


async def _run_tuning_async(args: argparse.Namespace) -> dict[str, float]:
    import fake_ingest
    import metrics
    from sqlalchemy import select

    from helmuth.config import get_settings
    from helmuth.db.engine import connect, create_engine
    from helmuth.db.tables import boards, chunks, link_map, raw_events, spec_documents, tiles
    from helmuth.demo.scenario import load_scenario
    from helmuth.ingest.grouping import group
    from helmuth.ingest.normalize import normalize
    from helmuth.jobs import replay
    from helmuth.models import budget, embeddings, judge, prompts
    from helmuth.pipeline import classify, dedupe, extraction, quote_check, tile_assign
    from helmuth.pipeline.similarity import cosine

    grid = default_grid()
    min_low = min(grid["TILE_ASSIGN_LOW"])
    max_high = max(grid["TILE_ASSIGN_HIGH"])
    min_dedupe = min(grid["DEDUPE_THRESHOLD"])
    max_new = max(grid["NEW_DECISION_THRESHOLD"])
    cache_dir: Path = args.cache_dir
    scenario = load_scenario()
    annotated = scenario["decisions"]
    planted_drifts = scenario["drifts"]

    with budget_floor(args.max_usd), fake_ingest.postgres_database():
        settings = get_settings()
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
                    board_row = dict(
                        (await conn.execute(select(boards).where(boards.c.id == ingested.board_id)))
                        .mappings()
                        .one()
                    )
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
                                "idx": len(extracted_items),
                                "chunk_id": chunk_row["id"],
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

                time_zero = board_row["time_zero"]
                normalized = [
                    normalize(
                        raw_row["id"],
                        raw_row["source"],
                        raw_row["kind"],
                        raw_row["occurred_at"],
                        raw_row["payload"],
                    )
                    for raw_row in raw_rows
                    if time_zero is None or raw_row["occurred_at"] >= time_zero
                ]
                changes = group(normalized, edge_rows, settings.grouping_window_days)

                same_questions: list[tuple[Any, ...]] = []
                tile_questions: list[tuple[Any, ...]] = []
                for i in range(len(extracted_items)):
                    if min_low <= extracted_items[i]["best_tile_score"] < max_high:
                        tile_questions.append(("tile_choice", extracted_items[i]["statement"]))
                    for j in range(i + 1, len(extracted_items)):
                        if (
                            cosine(extracted_items[i]["vector"], extracted_items[j]["vector"])
                            >= min_dedupe
                        ):
                            same_questions.append(
                                (
                                    "same_decision",
                                    extracted_items[i]["statement"],
                                    extracted_items[j]["statement"],
                                )
                            )

                options = [(idx, target.text) for idx, target in enumerate(targets)]
                prefetched: dict[tuple[Any, ...], tuple[Any, float]] = {}

                async def prefetch_question(question: tuple[Any, ...]) -> Any:
                    if question in prefetched:
                        return prefetched[question][0]
                    kind = question[0]
                    if kind == "same_decision":
                        prompt = prompts.same_decision(question[1], question[2])
                        res, cost = await cached_judge("same_decision", dedupe.SameDecision, prompt)
                        answer: Any = res.same
                    elif kind == "tile_choice":
                        prompt = prompts.tile_choice(question[1], options)
                        res, cost = await cached_judge(
                            "tile_choice", tile_assign.TileChoice, prompt
                        )
                        answer = res.area
                    elif kind == "classify":
                        prompt = prompts.classification(question[1], list(question[2]), question[3])
                        res, cost = await cached_judge("classify", classify.Classification, prompt)
                        answer = res.verdicts
                    else:
                        prompt = prompts.confirm_new_decision(
                            question[1], list(question[2]), question[3]
                        )
                        res, cost = await cached_judge(
                            "confirm_new", classify.NewDecisionConfirmation, prompt
                        )
                        answer = res.adopted
                    await check_spend()
                    prefetched[question] = (answer, cost)
                    return answer

                same_answers: dict[tuple[Any, ...], bool] = {}
                for question in dict.fromkeys(same_questions):
                    same_answers[question] = bool(await prefetch_question(question))

                kept_by_dedupe: dict[float, list[dict[str, Any]]] = {}
                distinct_baselines: dict[tuple[int, ...], list[dict[str, Any]]] = {}
                for dedupe_t in grid["DEDUPE_THRESHOLD"]:
                    kept = _dedupe_extracted(extracted_items, dedupe_t, same_answers)
                    kept_by_dedupe[dedupe_t] = kept
                    key = tuple(item["idx"] for item in kept)
                    distinct_baselines.setdefault(key, kept)

                extracted_changes: list[tuple[replay.PreparedChange, list[dict[str, Any]]]] = []
                for change in changes:
                    prepared = replay._prepare(change, snapshots)
                    extract_prompt = prompts.change_extraction(prepared.text)
                    found_change, _ = await cached_judge(
                        "extract_change", extraction.Extraction, extract_prompt
                    )
                    await check_spend()
                    valid_decisions = [d for d in found_change.decisions if d.statement.strip()]
                    if not valid_decisions:
                        continue
                    dec_vectors = await cached_embed([d.statement for d in valid_decisions])
                    extracted_changes.append(
                        (
                            prepared,
                            [
                                {
                                    "statement": dec.statement,
                                    "quote": dec.quote,
                                    "vector": vec,
                                }
                                for dec, vec in zip(valid_decisions, dec_vectors, strict=True)
                            ],
                        )
                    )

                baseline_change_plan: dict[tuple[int, ...], list[list[dict[str, Any]]]] = {}
                new_statement_texts: set[str] = set()
                confirm_questions: list[tuple[Any, ...]] = []

                for baseline_key, baseline_items in distinct_baselines.items():
                    plan_for_baseline: list[list[dict[str, Any]]] = []
                    for prepared, dec_list in extracted_changes:
                        dec_entries: list[dict[str, Any]] = []
                        for dec in dec_list:
                            ranked = sorted(
                                (
                                    (
                                        item["idx"],
                                        item["statement"],
                                        cosine(dec["vector"], item["vector"]),
                                    )
                                    for item in baseline_items
                                ),
                                key=lambda pair: pair[2],
                                reverse=True,
                            )[: settings.retrieval_top_k]
                            cand_stmts = tuple(stmt for _, stmt, _ in ranked)
                            best_sim = max((sim for _, _, sim in ranked), default=0.0)
                            verdicts: list[classify.RelationVerdict] = []
                            if cand_stmts:
                                cls_q: tuple[Any, ...] = (
                                    "classify",
                                    dec["statement"],
                                    cand_stmts,
                                    prepared.text,
                                )
                                verdicts = list(await prefetch_question(cls_q))
                            paired: dict[int, classify.RelationVerdict] = {}
                            for verdict in verdicts:
                                if (
                                    0 <= verdict.candidate < len(ranked)
                                    and verdict.candidate not in paired
                                ):
                                    paired[verdict.candidate] = verdict
                            non_neutral: list[tuple[int, classify.RelationVerdict, Any]] = []
                            for pos in sorted(paired):
                                verdict = paired[pos]
                                if verdict.nli == "neutral":
                                    continue
                                if verdict.new_statement:
                                    new_statement_texts.add(verdict.new_statement)
                                non_neutral.append(
                                    (ranked[pos][0], verdict, replay._evidence(prepared, verdict))
                                )
                            related = bool(non_neutral)
                            confirm_q: tuple[Any, ...] | None = None
                            if not related and prepared.committed and best_sim < max_new:
                                confirm_q = (
                                    "confirm_new",
                                    dec["statement"],
                                    cand_stmts,
                                    prepared.text,
                                )
                                confirm_questions.append(confirm_q)
                            dec_entries.append(
                                {
                                    "statement": dec["statement"],
                                    "quote": dec["quote"],
                                    "vector": dec["vector"],
                                    "committed": prepared.committed,
                                    "best_sim": best_sim,
                                    "related": related,
                                    "non_neutral": non_neutral,
                                    "confirm_q": confirm_q,
                                }
                            )
                        plan_for_baseline.append(dec_entries)
                    baseline_change_plan[baseline_key] = plan_for_baseline

                new_stmt_tile_info: dict[str, tuple[int, float]] = {}
                if new_statement_texts:
                    ordered_new_stmts = sorted(new_statement_texts)
                    new_stmt_vecs = await cached_embed(ordered_new_stmts)
                    for stmt, vec in zip(ordered_new_stmts, new_stmt_vecs, strict=True):
                        scores = [cosine(vec, tv) for tv in tile_vectors]
                        best_idx = max(range(len(targets)), key=lambda i: scores[i])
                        best_score = scores[best_idx]
                        new_stmt_tile_info[stmt] = (best_idx, best_score)
                        if min_low <= best_score < max_high:
                            tile_questions.append(("tile_choice", stmt))

                all_questions = list(
                    dict.fromkeys([*same_questions, *tile_questions, *confirm_questions])
                )
                for question in all_questions:
                    await prefetch_question(question)

                spent_before_grid = await check_spend()
                remaining_usd = max(0.0, args.max_usd - spent_before_grid)

                def call_cached(question: tuple[Any, ...]) -> tuple[Any, float]:
                    return prefetched[question][0], 0.0

                expected_by_id = {item["id"]: item for item in annotated}
                tune_annotated = [item for item in annotated if item.get("split") == "tune"]
                tune_ann_ids = {item["id"] for item in tune_annotated}

                def evaluate_grid(thresholds: dict[str, float], answers: dict[Any, Any]) -> float:
                    high = thresholds["TILE_ASSIGN_HIGH"]
                    low = thresholds["TILE_ASSIGN_LOW"]
                    dedupe_t = thresholds["DEDUPE_THRESHOLD"]
                    new_t = thresholds["NEW_DECISION_THRESHOLD"]
                    if low > high:
                        return -1.0

                    kept = kept_by_dedupe[dedupe_t]
                    baseline_key = tuple(item["idx"] for item in kept)
                    kept_with_splits = metrics.assign_unmatched_splits(kept, annotated)
                    tune_kept = [item for item in kept_with_splits if item.get("split") == "tune"]
                    matched_kept = [item for item in kept if item["match"] in tune_ann_ids]
                    dedupe_prec = len(matched_kept) / len(tune_kept) if tune_kept else 0.0
                    dedupe_rec = (
                        len({item["match"] for item in matched_kept}) / len(tune_ann_ids)
                        if tune_ann_ids
                        else 0.0
                    )
                    dedupe_f1 = metrics.f1_score(dedupe_prec, dedupe_rec)

                    baseline_tiles: dict[int, str | None] = {}
                    decision_to_ann: dict[int, str] = {}
                    tile_hits = 0
                    for item in kept:
                        predicted_tile = _predict_tile(
                            item["statement"],
                            item["best_tile_idx"],
                            item["best_tile_score"],
                            tile_titles,
                            high,
                            low,
                            answers,
                        )
                        baseline_tiles[item["idx"]] = predicted_tile
                        if item["match"] is not None:
                            decision_to_ann[item["idx"]] = item["match"]
                        if item["match"] in tune_ann_ids:
                            ann = expected_by_id[item["match"]]
                            expected_tile = None if ann.get("tile") == "other" else ann.get("tile")
                            if predicted_tile == expected_tile:
                                tile_hits += 1
                    tile_acc = tile_hits / len(matched_kept) if matched_kept else 0.0

                    change_updates: list[dict[int, dict[str, Any]]] = []
                    emerged_rows: list[dict[str, Any]] = []
                    for dec_entries in baseline_change_plan[baseline_key]:
                        best_for_change: dict[int, tuple[float, dict[str, Any]]] = {}
                        for entry in dec_entries:
                            for dec_idx, verdict, evidence in entry["non_neutral"]:
                                new_tile: str | None = None
                                if (
                                    verdict.new_statement
                                    and verdict.new_statement in new_stmt_tile_info
                                ):
                                    idx_t, score_t = new_stmt_tile_info[verdict.new_statement]
                                    new_tile = _predict_tile(
                                        verdict.new_statement,
                                        idx_t,
                                        score_t,
                                        tile_titles,
                                        high,
                                        low,
                                        answers,
                                    )
                                current = best_for_change.get(dec_idx)
                                if current is None or verdict.confidence > current[0]:
                                    best_for_change[dec_idx] = (
                                        verdict.confidence,
                                        {"evidence": evidence, "new_tile_id": new_tile},
                                    )
                            if (
                                not entry["related"]
                                and entry["committed"]
                                and entry["best_sim"] < new_t
                                and entry["confirm_q"] is not None
                                and answers.get(entry["confirm_q"], False)
                            ):
                                emerged_rows.append(
                                    {
                                        "id": f"emerged-{len(emerged_rows)}",
                                        "quote": entry["quote"],
                                        "embedding": entry["vector"],
                                    }
                                )
                        if best_for_change:
                            change_updates.append(
                                {dec_idx: info for dec_idx, (_, info) in best_for_change.items()}
                            )

                    simulated = metrics.simulate_board_transitions(
                        change_updates, initial_tiles=baseline_tiles
                    )
                    synthetic_events = [
                        {
                            "type": "transition_proposed",
                            "id": item["transition_id"],
                            "decision_id": item["decision_id"],
                            "actor": "system",
                            "payload": {
                                "transition_id": item["transition_id"],
                                "from_state": item["from_state"],
                                "to_state": item["to_state"],
                                "relation": item["relation"],
                                "new_tile_id": item["new_tile_id"],
                            },
                        }
                        for item in simulated
                    ]
                    drift_eval = metrics.evaluate_drifts(
                        synthetic_events,
                        emerged_rows,
                        decision_to_ann,
                        baseline_tiles,
                        planted_drifts,
                        new_drift_vectors,
                    )
                    d_recall = metrics.drift_recall(
                        planted_drifts, drift_eval["found"], split="tune"
                    )["value"]
                    f_drifts = metrics.false_drifts(drift_eval["produced"])["value"]
                    matched_produced = [
                        item for item in drift_eval["produced"] if item["planted"] is not None
                    ]
                    d_prec = (
                        len(matched_produced) / len(drift_eval["produced"])
                        if drift_eval["produced"]
                        else 0.0
                    )
                    drift_f1 = metrics.f1_score(float(d_prec), float(d_recall))
                    penalty = (10.0 + f_drifts) if f_drifts > 3 else 0.0
                    return dedupe_f1 + tile_acc + drift_f1 - penalty

                return tune(
                    all_questions,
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
