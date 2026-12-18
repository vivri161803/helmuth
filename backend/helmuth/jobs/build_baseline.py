import asyncio
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncConnection

from helmuth.config import get_settings
from helmuth.crypto import decrypt_token
from helmuth.db.engine import connect
from helmuth.db.tables import boards, chunks, draft_decisions, spec_documents, tenants, tiles
from helmuth.demo.scenario import load_scenario
from helmuth.ingest import bitbucket, confluence
from helmuth.ingest.atlassian import (
    AtlassianError,
    AtlassianTokenRejected,
    cloud_id_from_api_base_url,
)
from helmuth.jobs import queue
from helmuth.jobs.registry import JobFailed, JobRun, job_handler
from helmuth.models import budget, embeddings
from helmuth.pipeline import chunking, dedupe, extraction, quote_check, tile_assign

DOWNLOAD_DONE_PROGRESS = 30
DEMO_DATE_PROPERTY = "helmuth.demo_date"
EXTRACTION_DONE_PROGRESS = 80


def _parse_iso(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


@dataclass(frozen=True)
class StoredChunk:
    id: UUID
    section_path: str
    text: str
    kind: str
    ref: str
    version: str | None


@dataclass(frozen=True)
class Downloaded:
    title: str
    version: str | None
    version_date: datetime | None
    chunks: list[chunking.Chunk]


async def _board(conn: AsyncConnection, run: JobRun) -> dict[str, Any]:
    row = (
        (
            await conn.execute(
                select(boards).where(
                    boards.c.id == run.board_id, boards.c.tenant_id == run.tenant_id
                )
            )
        )
        .mappings()
        .first()
    )
    if row is None:
        raise JobFailed("no_board")
    return dict(row)


async def _api_base_url(conn: AsyncConnection, tenant_id: UUID) -> str:
    value: str = (
        await conn.execute(select(tenants.c.api_base_url).where(tenants.c.id == tenant_id))
    ).scalar_one()
    return value


async def _simulated_date(cloud_id: str, ref: str, token: str, is_demo: bool) -> Any:
    client = confluence.ConfluenceClient(cloud_id, token)
    if is_demo:
        return await client.get_property(ref, DEMO_DATE_PROPERTY)
    try:
        return await client.get_property(ref, DEMO_DATE_PROPERTY)
    except AtlassianTokenRejected:
        raise
    except AtlassianError:
        return None


async def _download_confluence(
    cloud_id: str, ref: str, token: str | None, is_demo: bool
) -> Downloaded:
    if not token:
        raise JobFailed("token_expired")
    try:
        page = await confluence.get_page(cloud_id, ref, token)
        version_date = page.version_date
        simulated = await _simulated_date(cloud_id, ref, token, is_demo)
        if simulated:
            version_date = _parse_iso(str(simulated))
    except AtlassianTokenRejected as error:
        raise JobFailed("token_expired") from error
    except AtlassianError as error:
        raise JobFailed("upstream_error") from error
    return Downloaded(
        title=page.title,
        version=str(page.version),
        version_date=version_date,
        chunks=chunking.chunk_storage_html(page.storage_html, page.title),
    )


async def _download(run: JobRun) -> None:
    await run.report(phase="download", progress=0)
    async with connect(run.engine) as conn:
        board = await _board(conn, run)
        await conn.execute(
            delete(draft_decisions).where(
                draft_decisions.c.board_id == board["id"],
                draft_decisions.c.tenant_id == run.tenant_id,
            )
        )
        document_ids = select(spec_documents.c.id).where(
            spec_documents.c.board_id == board["id"], spec_documents.c.tenant_id == run.tenant_id
        )
        await conn.execute(delete(chunks).where(chunks.c.document_id.in_(document_ids)))
        cloud_id = cloud_id_from_api_base_url(await _api_base_url(conn, run.tenant_id))
        documents = [
            dict(row)
            for row in (
                await conn.execute(
                    select(spec_documents).where(
                        spec_documents.c.board_id == board["id"],
                        spec_documents.c.tenant_id == run.tenant_id,
                    )
                )
            ).mappings()
        ]

    repo_token = (
        decrypt_token(board["repo_token_encrypted"]) if board["repo_token_encrypted"] else None
    )
    workspace, slug = board["repo_workspace"], board["repo_slug"]
    head: bitbucket.RepositoryHead | None = None
    warnings: list[str] = []
    try:
        if repo_token and workspace and slug:
            head = await bitbucket.repository_head(workspace, slug, repo_token)
            listed = {doc["ref"] for doc in documents if doc["kind"] == "repo_file"}
            for path in await bitbucket.spec_file_paths(workspace, slug, head.commit, repo_token):
                if path not in listed:
                    async with connect(run.engine) as conn:
                        row = (
                            (
                                await conn.execute(
                                    spec_documents.insert()
                                    .values(
                                        tenant_id=run.tenant_id,
                                        board_id=board["id"],
                                        kind="repo_file",
                                        ref=path,
                                    )
                                    .returning(spec_documents)
                                )
                            )
                            .mappings()
                            .one()
                        )
                    documents.append(dict(row))
                    listed.add(path)

        for index, document in enumerate(documents):
            if document["kind"] == "confluence":
                downloaded = await _download_confluence(
                    cloud_id, document["ref"], run.tokens.get("system"), board["is_demo"]
                )
            elif board["is_demo"]:
                readme = load_scenario()["spec"]["readme"]
                if document["ref"] != (readme.get("path") or "README.md"):
                    warnings.append(f"missing repository file: {document['ref']}")
                    continue
                downloaded = Downloaded(
                    title=document["ref"],
                    version="demo",
                    version_date=_parse_iso(str(readme["date"])),
                    chunks=chunking.chunk_markdown(readme["body"], document["ref"]),
                )
            elif head is not None and repo_token and workspace and slug:
                try:
                    text = await bitbucket.read_file(
                        workspace, slug, head.commit, document["ref"], repo_token
                    )
                except bitbucket.RepositoryFileMissing:
                    warnings.append(f"missing repository file: {document['ref']}")
                    continue
                changed_at = await bitbucket.file_changed_at(
                    workspace, slug, head.commit, document["ref"], repo_token
                )
                downloaded = Downloaded(
                    title=document["ref"],
                    version=head.commit,
                    version_date=changed_at or head.date,
                    chunks=chunking.chunk_markdown(text, document["ref"]),
                )
            else:
                continue
            async with connect(run.engine) as conn:
                await conn.execute(
                    update(spec_documents)
                    .where(spec_documents.c.id == document["id"])
                    .values(
                        title=downloaded.title,
                        version=downloaded.version,
                        version_date=downloaded.version_date,
                        fetched_at=datetime.now(UTC),
                    )
                )
                for piece in downloaded.chunks:
                    await conn.execute(
                        chunks.insert().values(
                            tenant_id=run.tenant_id,
                            document_id=document["id"],
                            section_path=piece.section_path,
                            text=piece.text,
                            version=downloaded.version,
                        )
                    )
            progress = DOWNLOAD_DONE_PROGRESS * (index + 1) // max(len(documents), 1)
            await run.report(progress=progress)
    except bitbucket.RepositoryAccessDenied as error:
        raise JobFailed("invalid_repo_token") from error
    except bitbucket.BitbucketUnavailable as error:
        raise JobFailed("upstream_error") from error

    async with connect(run.engine) as conn:
        latest = (
            await conn.execute(
                select(spec_documents.c.version_date)
                .where(
                    spec_documents.c.board_id == board["id"],
                    spec_documents.c.tenant_id == run.tenant_id,
                    spec_documents.c.version_date.is_not(None),
                )
                .order_by(spec_documents.c.version_date.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        await conn.execute(
            update(boards).where(boards.c.id == board["id"]).values(time_zero=latest)
        )
    run.params["warnings"] = warnings
    queue.forget_tokens(run.job_id)
    run.tokens.clear()
    await run.report(phase="process", progress=DOWNLOAD_DONE_PROGRESS)


async def _stored_chunks(conn: AsyncConnection, run: JobRun) -> list[StoredChunk]:
    rows = await conn.execute(
        select(
            chunks.c.id,
            chunks.c.section_path,
            chunks.c.text,
            chunks.c.version,
            spec_documents.c.kind,
            spec_documents.c.ref,
        )
        .join(spec_documents, spec_documents.c.id == chunks.c.document_id)
        .where(spec_documents.c.board_id == run.board_id, chunks.c.tenant_id == run.tenant_id)
        .order_by(spec_documents.c.created_at, chunks.c.created_at, chunks.c.id)
    )
    return [
        StoredChunk(
            id=row.id,
            section_path=row.section_path,
            text=row.text,
            kind=row.kind,
            ref=row.ref,
            version=row.version,
        )
        for row in rows
    ]


async def _extract_all(run: JobRun, stored: list[StoredChunk]) -> list[dedupe.Candidate]:
    semaphore = asyncio.Semaphore(get_settings().model_concurrency)
    results: list[list[dedupe.Candidate]] = [[] for _ in stored]
    finished = 0

    async def extract_one(position: int, piece: StoredChunk) -> None:
        nonlocal finished
        async with semaphore:
            await budget.check_current()
            found = await extraction.extract(chunking.Chunk(piece.section_path, piece.text))
        for decision in found:
            located = quote_check.locate(decision.quote, piece.text)
            if located is None:
                continue
            start, end = located
            quote = piece.text[start:end]
            payload = {
                "statement": decision.statement,
                "rationale": decision.rationale,
                "alternatives": decision.alternatives,
                "entities": decision.entities,
                "quote": quote,
                "source": {
                    "kind": piece.kind,
                    "ref": piece.ref,
                    "version": piece.version,
                    "section": piece.section_path,
                },
            }
            results[position].append(
                dedupe.Candidate(
                    statement=decision.statement,
                    quote=quote,
                    vector=[],
                    payload={"chunk_id": piece.id, "start": start, "end": end, "decision": payload},
                )
            )
        finished += 1
        span = EXTRACTION_DONE_PROGRESS - DOWNLOAD_DONE_PROGRESS
        await run.report(progress=DOWNLOAD_DONE_PROGRESS + span * finished // len(stored))

    try:
        async with asyncio.TaskGroup() as group:
            for position, piece in enumerate(stored):
                group.create_task(extract_one(position, piece))
    except BaseExceptionGroup as failures:
        raise failures.exceptions[0] from None
    return [candidate for found in results for candidate in found]


async def _process(run: JobRun) -> dict[str, Any]:
    async with connect(run.engine) as conn:
        await conn.execute(
            delete(draft_decisions).where(
                draft_decisions.c.board_id == run.board_id,
                draft_decisions.c.tenant_id == run.tenant_id,
            )
        )
        stored = await _stored_chunks(conn, run)
        tile_rows = [
            dict(row)
            for row in (
                await conn.execute(
                    select(tiles)
                    .where(
                        tiles.c.board_id == run.board_id,
                        tiles.c.tenant_id == run.tenant_id,
                        tiles.c.deleted_at.is_(None),
                    )
                    .order_by(tiles.c.created_at, tiles.c.id)
                )
            ).mappings()
        ]
    candidates = await _extract_all(run, stored) if stored else []
    if candidates:
        targets = [
            tile_assign.TileTarget(id=row["id"], text=tile_assign.tile_text(row))
            for row in tile_rows
        ]
        vectors = await embeddings.embed(
            [target.text for target in targets] + [candidate.statement for candidate in candidates]
        )
        tile_vectors = vectors[: len(targets)]
        for candidate, vector in zip(candidates, vectors[len(targets) :], strict=True):
            candidate.vector = vector
        kept = await dedupe.dedupe(candidates)
        rows = []
        for candidate in kept:
            tile_id = await tile_assign.assign(
                candidate.statement, candidate.vector, targets, tile_vectors
            )
            decision = {**candidate.payload["decision"], "merged_quotes": candidate.merged_quotes}
            rows.append(
                {
                    "tenant_id": run.tenant_id,
                    "board_id": run.board_id,
                    "chunk_id": candidate.payload["chunk_id"],
                    "decision": decision,
                    "quote_start": candidate.payload["start"],
                    "quote_end": candidate.payload["end"],
                    "status": "pending",
                    "tile_id": tile_id,
                    "embedding": list(candidate.vector),
                }
            )
        async with connect(run.engine) as conn:
            if rows:
                await conn.execute(draft_decisions.insert(), rows)
    else:
        kept = []
    return {
        "chunks": len(stored),
        "decisions": len(kept),
        "warnings": run.params.get("warnings", []),
    }


@job_handler("build_baseline")
async def build_baseline(run: JobRun) -> dict[str, Any]:
    if run.phase != "process":
        await _download(run)
    return await _process(run)
