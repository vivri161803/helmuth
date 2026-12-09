from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncConnection

from helmuth import eventstore
from helmuth.api.errors import ApiError
from helmuth.db.tables import boards, decisions, events, tenants, tiles


def _board_url(
    site_url: str | None,
    jira_project_key: str | None,
    app_id: str | None,
    environment_id: str | None,
    decision_id: UUID,
) -> str | None:
    if not (site_url and jira_project_key and app_id and environment_id):
        return None
    base = site_url.rstrip("/")
    return (
        f"{base}/jira/software/projects/{jira_project_key}"
        f"/apps/{app_id}/{environment_id}?decision={decision_id}"
    )


def _summarize_fact(event_type: str, payload: dict[str, Any], tile_titles: dict[str, str]) -> str:
    if event_type == "decision_created":
        decision_data = payload.get("decision")
        if isinstance(decision_data, dict) and decision_data.get("origin") == "emerged":
            return "New decision emerged from project activity."
        return "Decision created from the specification."
    if event_type == "decision_moved":
        to_tile = payload.get("to_tile")
        target = tile_titles.get(str(to_tile), "another tile") if to_tile else "Other"
        if payload.get("manual"):
            return f"Moved to {target} by a person."
        return f"Moved to {target}."
    return f"{event_type.replace('_', ' ').capitalize()}."


def _extract_evidence(
    event_type: str, payload: dict[str, Any], occurred_at: datetime
) -> list[dict[str, Any]]:
    raw_evidence = payload.get("evidence")
    if isinstance(raw_evidence, list):
        items: list[dict[str, Any]] = []
        for entry in raw_evidence:
            if isinstance(entry, dict) and entry.get("ref"):
                items.append(
                    {
                        "source": str(entry.get("source") or "unknown"),
                        "ref": str(entry["ref"]),
                        "url": entry.get("url"),
                        "excerpt": entry.get("excerpt"),
                        "occurred_at": entry.get("occurred_at") or occurred_at,
                    }
                )
        return items
    if event_type == "decision_created":
        decision_data = payload.get("decision")
        if isinstance(decision_data, dict):
            source = decision_data.get("source")
            if isinstance(source, dict) and source.get("ref"):
                return [
                    {
                        "source": str(source.get("kind") or "spec"),
                        "ref": str(source["ref"]),
                        "url": source.get("url"),
                        "excerpt": decision_data.get("quote"),
                        "occurred_at": occurred_at,
                    }
                ]
    return []


async def get_decision_history(
    conn: AsyncConnection,
    tenant_id: UUID,
    decision_id: UUID,
) -> dict[str, Any]:
    decision_row = (
        (
            await conn.execute(
                select(*eventstore.DECISION_COLUMNS).where(
                    decisions.c.id == decision_id,
                    decisions.c.tenant_id == tenant_id,
                )
            )
        )
        .mappings()
        .first()
    )
    if decision_row is None:
        raise ApiError(404, "not_found", f"Decision {decision_id} not found")
    board_id = decision_row["board_id"]
    board_project_key = (
        await conn.execute(
            select(boards.c.jira_project_key).where(
                boards.c.id == board_id,
                boards.c.tenant_id == tenant_id,
            )
        )
    ).scalar_one_or_none()
    tenant_row = (
        (
            await conn.execute(
                select(tenants.c.site_url, tenants.c.app_id, tenants.c.environment_id).where(
                    tenants.c.id == tenant_id
                )
            )
        )
        .mappings()
        .first()
    )
    board_url = _board_url(
        tenant_row["site_url"] if tenant_row else None,
        board_project_key,
        tenant_row["app_id"] if tenant_row else None,
        tenant_row["environment_id"] if tenant_row else None,
        decision_id,
    )
    tile_rows = (
        await conn.execute(
            select(tiles.c.id, tiles.c.title).where(
                tiles.c.tenant_id == tenant_id,
                tiles.c.board_id == board_id,
            )
        )
    ).all()
    tile_titles = {str(row.id): row.title for row in tile_rows}
    event_rows = (
        (
            await conn.execute(
                select(
                    events.c.seq,
                    events.c.type,
                    events.c.occurred_at,
                    events.c.actor,
                    events.c.payload,
                )
                .where(
                    events.c.tenant_id == tenant_id,
                    events.c.board_id == board_id,
                    events.c.decision_id == decision_id,
                )
                .order_by(events.c.seq)
            )
        )
        .mappings()
        .all()
    )
    decision = eventstore.decision_from_row(decision_row)
    facts = [
        {
            "seq": row["seq"],
            "type": row["type"],
            "occurred_at": row["occurred_at"],
            "actor": row["actor"],
            "summary": _summarize_fact(row["type"], row["payload"], tile_titles),
            "evidence": _extract_evidence(row["type"], row["payload"], row["occurred_at"]),
        }
        for row in event_rows
    ]
    return {
        "decision": {
            "id": decision.id,
            "statement": decision.statement,
            "spec_statement": decision.spec_statement,
            "state": decision.state,
            "tile_id": decision.tile_id,
            "first_contact_at": decision.first_contact_at,
            "board_url": board_url,
        },
        "facts": facts,
    }
