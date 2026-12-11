from typing import Any, Literal
from uuid import UUID, uuid4

from sqlalchemy import select

from helmuth import eventstore
from helmuth.db.engine import connect
from helmuth.db.tables import boards, decisions
from helmuth.domain.models import Decision, DecisionMoved, Fact, TransitionProposed
from helmuth.jobs.registry import JobRun, job_handler
from helmuth.jobs.replay import choose_tile, tile_targets

SYSTEM_ACTOR = "system"


def _waiting(decision: Decision) -> bool:
    return (
        decision.needs_reassign
        and decision.open_transition_id is None
        and decision.dismissed_at is None
    )


async def _waiting_decisions(run: JobRun) -> list[Decision]:
    async with connect(run.engine) as conn:
        rows = (
            await conn.execute(
                select(*eventstore.DECISION_COLUMNS)
                .where(
                    decisions.c.board_id == run.board_id,
                    decisions.c.tenant_id == run.tenant_id,
                    decisions.c.needs_reassign.is_(True),
                    decisions.c.open_transition_id.is_(None),
                    decisions.c.dismissed_at.is_(None),
                )
                .order_by(decisions.c.created_at)
            )
        ).mappings()
        return [eventstore.decision_from_row(row) for row in rows]


def _reassign_fact(decision: Decision, tile_id: UUID | None) -> Fact:
    if tile_id is None:
        return DecisionMoved(
            decision_id=decision.id,
            from_tile=None,
            to_tile=None,
            manual=False,
        )
    return TransitionProposed(
        transition_id=uuid4(),
        decision_id=decision.id,
        from_state=decision.state,
        to_state=decision.state,
        relation="confirms",
        new_tile_id=tile_id,
        evidence=[],
        rationale="The tile of this decision was deleted",
        reassign=True,
    )


Outcome = Literal["proposed", "kept_in_other", "skipped"]


async def _write(run: JobRun, decision_id: UUID, tile_id: UUID | None) -> Outcome:
    assert run.board_id is not None
    async with connect(run.engine) as conn:
        board_status = (
            await conn.execute(
                select(boards.c.status)
                .where(boards.c.id == run.board_id, boards.c.tenant_id == run.tenant_id)
                .with_for_update()
            )
        ).scalar_one_or_none()
        if board_status != "active":
            return "skipped"
        row = (
            (
                await conn.execute(
                    select(*eventstore.DECISION_COLUMNS).where(
                        decisions.c.id == decision_id,
                        decisions.c.tenant_id == run.tenant_id,
                    )
                )
            )
            .mappings()
            .first()
        )
        if row is None:
            return "skipped"
        current = eventstore.decision_from_row(row)
        if not _waiting(current):
            return "skipped"
        live_targets = {target.id for target in await tile_targets(conn, run)}
        chosen = tile_id if tile_id in live_targets else None
        await eventstore.append(
            conn,
            run.tenant_id,
            run.board_id,
            [_reassign_fact(current, chosen)],
            SYSTEM_ACTOR,
        )
        return "proposed" if chosen is not None else "kept_in_other"


@job_handler("reassign_tiles")
async def reassign_tiles(run: JobRun) -> dict[str, Any]:
    await run.report(phase="process", progress=0)
    waiting = await _waiting_decisions(run)
    async with connect(run.engine) as conn:
        targets = await tile_targets(conn, run)
    counts: dict[Outcome, int] = {"proposed": 0, "kept_in_other": 0, "skipped": 0}
    for index, decision in enumerate(waiting, start=1):
        tile_id = await choose_tile(targets, decision.statement)
        counts[await _write(run, decision.id, tile_id)] += 1
        await run.report(progress=index * 100 // len(waiting))
    return {str(outcome): count for outcome, count in counts.items()}
