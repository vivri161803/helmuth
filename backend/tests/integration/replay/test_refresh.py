import asyncio
import datetime as dt
from typing import Any

from sqlalchemy.ext.asyncio import create_async_engine

from helmuth.jobs import worker
from helmuth.models.llm import ModelUnavailable

from .conftest import (
    BEFORE_TIME_ZERO,
    MARKER_KEY,
    PROJECT_KEY,
)


def _events(pg: Any, event_type: str) -> list[dict[str, Any]]:
    return pg.rows(
        "SELECT id, seq, type, actor, decision_id, payload FROM events "
        "WHERE type = :t ORDER BY seq",
        t=event_type,
    )


def _fact_count(pg: Any) -> int:
    return pg.count("events")


def _unprocessed(pg: Any) -> int:
    return int(pg.rows("SELECT count(*) AS n FROM raw_events WHERE processed_at IS NULL")[0]["n"])


def _comment_on_new_issue(
    stack: Any, key: str, comment: str, title: str = "Migrate to MongoDB"
) -> None:
    stack.jira.add_issue(key, title)
    stack.jira.comment(key, comment)


def _insert_running_replay(pg: Any, phase: str) -> str:
    board = pg.rows("SELECT id, tenant_id FROM boards")[0]
    return str(
        pg.rows(
            "INSERT INTO jobs (tenant_id, board_id, type, status, phase, progress, "
            "started_at, heartbeat_at, params) "
            "VALUES (:t, :b, 'replay', 'running', :p, 50, now(), now(), CAST('{}' AS jsonb)) "
            "RETURNING id",
            t=board["tenant_id"],
            b=board["id"],
            p=phase,
        )[0]["id"]
    )


def _recover_orphans(pg: Any) -> None:
    async def run() -> None:
        engine = create_async_engine(pg.url)
        try:
            await worker.recover_orphans(engine)
        finally:
            await engine.dispose()

    asyncio.run(run())


def _parse(value: str) -> dt.datetime:
    return dt.datetime.fromisoformat(value.replace("Z", "+00:00"))


def test_T7_refresh_without_board_returns_404_no_board(client, headers_a, system_headers):
    response = client.post("/api/refresh", headers=system_headers)
    assert response.status_code == 404
    assert response.json()["error"] == "no_board"


def test_T7_refresh_with_draft_board_returns_409_invalid_state(stack, pg):
    response = stack.refresh()
    assert response.status_code == 409
    assert response.json()["error"] == "invalid_state"
    assert pg.count("jobs") == 0


def test_T7_baseline_confirm_queues_replay_from_time_zero(stack, pg):
    _comment_on_new_issue(stack, "HELM-1", "Let's move to MongoDB")
    stack.extract_baseline()
    job_id = stack.confirm()["job_id"]
    assert job_id is not None
    job = stack.wait(job_id)
    assert job["type"] == "replay"
    assert job["status"] == "done"
    decision = stack.postgres()
    assert decision["pending_state"] == "challenged"
    assert stack.board()["pending_count"] == 1
    assert len(_events(pg, "transition_proposed")) == 1


def test_T7_refresh_advances_last_refresh_date(stack):
    stack.activate()
    first = stack.board()["board"]["last_refresh_at"]
    assert first is not None
    assert stack.run_refresh()["status"] == "done"
    second = stack.board()["board"]["last_refresh_at"]
    assert _parse(second) > _parse(first)


def test_T7_A1_comment_proposing_mongodb_makes_pawn_challenged_to_confirm(stack, pg):
    stack.activate()
    assert stack.board()["pending_count"] == 0
    before = _fact_count(pg)
    _comment_on_new_issue(stack, "HELM-1", "Let's move to MongoDB")

    job = stack.run_refresh()

    assert job["status"] == "done", job
    decision = stack.postgres()
    proposed = _events(pg, "transition_proposed")
    assert len(proposed) == 1
    assert decision["state"] == "challenged"
    assert decision["pending_state"] == "challenged"
    assert decision["open_transition_id"] == str(proposed[0]["id"])
    assert stack.board()["pending_count"] == 1
    assert _fact_count(pg) > before


def test_T7_A1_transition_has_starting_state_evidence_and_verdict(stack, pg):
    stack.activate()
    _comment_on_new_issue(stack, "HELM-1", "Let's move to MongoDB")

    stack.run_refresh()

    proposed = _events(pg, "transition_proposed")[0]
    payload = proposed["payload"]
    assert str(proposed["decision_id"]) == stack.postgres()["id"]
    assert payload["from_state"] == "confirmed"
    assert payload["to_state"] == "challenged"
    assert payload["relation"] == "challenges"
    assert payload["evidence"]
    evidence = payload["evidence"][0]
    assert evidence["source"] == "jira"
    assert "HELM-1" in evidence["ref"]
    assert evidence["nli"] == "contradict"
    assert evidence["committed"] is False
    assert evidence["proposes_alternative"] is False


def test_T7_A1_change_without_decisions_produces_no_facts(stack, pg):
    stack.activate()
    before = _fact_count(pg)
    stack.jira.add_issue("HELM-1", "Fix the login button colour")
    stack.jira.comment("HELM-1", "Looks fine on my machine")

    job = stack.run_refresh()

    assert job["status"] == "done"
    assert _fact_count(pg) == before
    assert stack.board()["pending_count"] == 0
    assert _unprocessed(pg) == 0


def test_T7_A2_wont_do_closure_adds_evidence_and_returns_to_confirmed(stack, pg):
    stack.activate()
    _comment_on_new_issue(stack, "HELM-1", "Let's move to MongoDB")
    stack.run_refresh()
    opened = stack.postgres()["open_transition_id"]
    assert opened is not None

    stack.jira.close("HELM-1", "Won't Do")
    job = stack.run_refresh()

    assert job["status"] == "done", job
    assert len(_events(pg, "transition_proposed")) == 1
    added = _events(pg, "evidence_added")
    assert len(added) == 1
    assert str(added[0]["payload"]["transition_id"]) == opened
    reviewed = _events(pg, "transition_reviewed")
    assert len(reviewed) == 1
    assert reviewed[0]["actor"] == "system"
    assert reviewed[0]["payload"]["outcome"] == "confirmed"
    assert str(reviewed[0]["payload"]["transition_id"]) == opened
    assert reviewed[0]["seq"] == added[0]["seq"] + 1
    decision = stack.postgres()
    assert decision["state"] == "confirmed"
    assert decision["open_transition_id"] is None
    assert decision["pending_state"] is None
    assert decision["last_transition_id"] == opened
    assert stack.board()["pending_count"] == 0


def test_T7_A2_automatic_return_does_not_save_labelled_example(stack, pg):
    stack.activate()
    _comment_on_new_issue(stack, "HELM-1", "Let's move to MongoDB")
    stack.run_refresh()
    stack.jira.close("HELM-1", "Won't Do")

    stack.run_refresh()

    assert len(_events(pg, "transition_reviewed")) == 1
    assert pg.count("labeled_examples") == 0


def test_T7_A2_closure_evidence_is_committed_and_implies_decision(stack, pg):
    stack.activate()
    _comment_on_new_issue(stack, "HELM-1", "Let's move to MongoDB")
    stack.run_refresh()
    stack.jira.close("HELM-1", "Won't Do")

    stack.run_refresh()

    evidence = _events(pg, "evidence_added")[0]["payload"]["evidence"]
    assert any(item["committed"] is True and item["nli"] == "entail" for item in evidence)


def test_T7_A2_done_issue_adopting_mongodb_moves_open_transition_to_superseded(stack, pg):
    stack.activate()
    _comment_on_new_issue(stack, "HELM-1", "Let's move to MongoDB")
    stack.run_refresh()
    opened = stack.postgres()["open_transition_id"]

    stack.jira.add_issue(
        "HELM-2",
        "Adopt MongoDB",
        "We adopt MongoDB as the primary database.",
        status="Done",
        resolution="Done",
    )
    job = stack.run_refresh()

    assert job["status"] == "done", job
    decision = stack.postgres()
    assert decision["open_transition_id"] == opened
    assert decision["pending_state"] == "superseded"
    assert len(_events(pg, "transition_proposed")) == 1
    added = _events(pg, "evidence_added")
    assert len(added) == 1
    assert str(added[0]["payload"]["transition_id"]) == opened
    assert _events(pg, "transition_reviewed") == []
    assert stack.board()["pending_count"] == 1
    evidence = added[0]["payload"]["evidence"]
    assert any(
        "HELM-2" in item["ref"]
        and item["committed"] is True
        and item["nli"] == "contradict"
        and item["proposes_alternative"] is True
        for item in evidence
    )


def test_T7_A2_done_issue_adopting_mongodb_without_challenge_opens_superseded_transition(stack, pg):
    stack.activate()
    stack.jira.add_issue(
        "HELM-2",
        "Adopt MongoDB",
        "We adopt MongoDB as the primary database.",
        status="Done",
        resolution="Done",
    )

    stack.run_refresh()

    proposed = _events(pg, "transition_proposed")
    assert len(proposed) == 1
    assert proposed[0]["payload"]["from_state"] == "confirmed"
    assert proposed[0]["payload"]["to_state"] == "superseded"
    assert proposed[0]["payload"]["relation"] == "supersedes"
    assert proposed[0]["payload"]["new_statement"]
    assert stack.postgres()["pending_state"] == "superseded"


def test_T7_A3_second_refresh_without_news_does_not_produce_facts_twice(stack, pg):
    stack.activate()
    _comment_on_new_issue(stack, "HELM-1", "Let's move to MongoDB")
    stack.run_refresh()
    facts = _fact_count(pg)
    raw = pg.count("raw_events")
    calls = len(stack.models.judge_calls)

    job = stack.run_refresh()

    assert job["status"] == "done"
    assert _fact_count(pg) == facts
    assert pg.count("raw_events") == raw
    assert len(stack.models.judge_calls) == calls
    assert len(_events(pg, "transition_proposed")) == 1
    assert _events(pg, "evidence_added") == []
    assert stack.board()["pending_count"] == 1


def test_T7_A3_raw_events_has_one_row_per_event_even_if_issue_reread(stack, pg):
    stack.activate()
    _comment_on_new_issue(stack, "HELM-1", "Let's move to MongoDB")
    stack.run_refresh()
    keys = pg.rows(
        "SELECT source, kind, external_id, version, count(*) AS n FROM raw_events "
        "GROUP BY source, kind, external_id, version"
    )
    assert keys
    assert all(row["n"] == 1 for row in keys)
    assert {row["source"] for row in keys} == {"jira"}
    assert {"issue", "comment"} <= {row["kind"] for row in keys}

    stack.run_refresh()

    again = pg.rows(
        "SELECT source, kind, external_id, version, count(*) AS n FROM raw_events "
        "GROUP BY source, kind, external_id, version"
    )
    assert len(again) == len(keys)
    assert all(row["n"] == 1 for row in again)


def test_T7_A3_second_refresh_during_running_job_returns_running_job(stack, pg):
    stack.activate()
    _comment_on_new_issue(stack, "HELM-1", "Let's move to MongoDB")
    replays_before = pg.rows("SELECT count(*) AS n FROM jobs WHERE type = 'replay'")[0]["n"]
    stack.models.delay_seconds = 1.5

    first = stack.refresh()
    second = stack.refresh()

    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text
    assert second.json()["job_id"] == first.json()["job_id"]
    replays = pg.rows("SELECT count(*) AS n FROM jobs WHERE type = 'replay'")[0]["n"]
    assert replays == replays_before + 1
    assert stack.wait(first.json()["job_id"])["status"] == "done"
    assert len(_events(pg, "transition_proposed")) == 1


def test_T7_A4_model_unavailable_stops_job_and_refresh_resumes_from_first_unprocessed(stack, pg):
    stack.activate()
    _comment_on_new_issue(stack, "HELM-1", "Let's move to MongoDB")
    _comment_on_new_issue(
        stack, "HELM-2", "Let's move to MongoDB, its flexible schema fits us", "Switch storage"
    )
    stack.models.fail_classification_on["flexible schema"] = ModelUnavailable()

    job = stack.run_refresh()

    assert job["status"] == "failed"
    assert job["error"] == "model_unavailable"
    assert len(_events(pg, "transition_proposed")) == 1
    assert _events(pg, "evidence_added") == []
    done = int(
        pg.rows("SELECT count(*) AS n FROM raw_events WHERE processed_at IS NOT NULL")[0]["n"]
    )
    assert done > 0
    assert _unprocessed(pg) > 0

    stack.models.fail_classification_on.clear()
    job = stack.run_refresh()

    assert job["status"] == "done", job
    assert _unprocessed(pg) == 0
    assert len(_events(pg, "transition_proposed")) == 1
    assert len(_events(pg, "evidence_added")) == 1
    assert stack.board()["pending_count"] == 1


def test_T7_A4_model_unavailable_does_not_mark_current_change(stack, pg):
    stack.activate()
    _comment_on_new_issue(stack, "HELM-1", "Let's move to MongoDB")
    stack.models.fail_classification_on["move to MongoDB"] = ModelUnavailable()

    job = stack.run_refresh()

    assert job["status"] == "failed"
    assert job["error"] == "model_unavailable"
    assert _events(pg, "transition_proposed") == []
    assert _unprocessed(pg) > 0
    assert stack.board()["pending_count"] == 0


def test_T7_A4_restart_during_processing_resumes_without_downloading_again(stack, pg):
    stack.activate()
    _comment_on_new_issue(stack, "HELM-1", "Let's move to MongoDB")
    stack.models.fail_classification_on["move to MongoDB"] = ModelUnavailable()
    assert stack.run_refresh()["status"] == "failed"
    stack.models.fail_classification_on.clear()
    downloads = len(stack.jira.requests)
    orphan = _insert_running_replay(pg, "process")

    _recover_orphans(pg)

    status = pg.rows("SELECT status FROM jobs WHERE id = :i", i=orphan)[0]["status"]
    assert status in ("queued", "running", "done")
    resumed = stack.wait(orphan)
    assert resumed["status"] == "done", resumed
    assert len(stack.jira.requests) == downloads
    assert len(_events(pg, "transition_proposed")) == 1
    assert _unprocessed(pg) == 0
    assert stack.postgres()["pending_state"] == "challenged"


def test_T7_A4_restart_during_download_fails_and_board_asks_to_refresh_again(stack, pg):
    stack.activate()
    _comment_on_new_issue(stack, "HELM-1", "Let's move to MongoDB")
    orphan = _insert_running_replay(pg, "download")

    _recover_orphans(pg)

    row = pg.rows("SELECT status, error FROM jobs WHERE id = :i", i=orphan)[0]
    assert row["status"] == "failed"
    assert row["error"] == "restart_during_download"
    job = stack.board()["job"]
    assert job["id"] == orphan
    assert job["type"] == "replay"
    assert job["status"] == "failed"
    assert job["error"] == "restart_during_download"

    assert stack.run_refresh()["status"] == "done"
    assert len(_events(pg, "transition_proposed")) == 1
    assert stack.board()["pending_count"] == 1


def test_T7_A5_comments_and_status_changes_before_time_zero_produce_no_transitions(stack, pg):
    stack.activate()
    before = _fact_count(pg)
    stack.jira.add_issue("HELM-1", "Migrate to MongoDB", created=BEFORE_TIME_ZERO)
    stack.jira.comment(
        "HELM-1", "Let's move to MongoDB", at=BEFORE_TIME_ZERO + dt.timedelta(days=1)
    )
    stack.jira.close("HELM-1", "Done", at=BEFORE_TIME_ZERO + dt.timedelta(days=2))
    stack.jira.touch("HELM-1")
    calls = len(stack.models.judge_calls)

    job = stack.run_refresh()

    assert job["status"] == "done"
    assert pg.count("raw_events") > 0
    assert _unprocessed(pg) == 0
    assert _fact_count(pg) == before
    assert stack.board()["pending_count"] == 0
    assert stack.postgres()["state"] == "confirmed"
    assert len(stack.models.judge_calls) == calls


def test_T7_A5_issue_created_by_helmuth_with_marker_produces_no_transitions(stack, pg):
    stack.activate()
    before = _fact_count(pg)
    stack.jira.add_issue(
        "HELM-1", "Migrate to MongoDB", properties={MARKER_KEY: {"source": "helmuth"}}
    )
    stack.jira.comment("HELM-1", "Let's move to MongoDB")
    stack.jira.close("HELM-1", "Done")
    calls = len(stack.models.judge_calls)

    job = stack.run_refresh()

    assert job["status"] == "done"
    assert _fact_count(pg) == before
    assert stack.board()["pending_count"] == 0
    assert _unprocessed(pg) == 0
    assert len(stack.models.judge_calls) == calls


def test_T7_A5_without_marker_same_issue_produces_transition(stack, pg):
    stack.activate()
    stack.jira.add_issue("HELM-1", "Migrate to MongoDB")
    stack.jira.comment("HELM-1", "Let's move to MongoDB")

    stack.run_refresh()

    assert len(_events(pg, "transition_proposed")) == 1


def test_T7_replay_reads_all_pages_of_jira_search(stack, pg):
    stack.activate()
    stack.jira.page_size = 1
    stack.jira.add_issue("HELM-1", "Fix the login button colour")
    stack.jira.add_issue("HELM-2", "Update the onboarding copy")
    _comment_on_new_issue(stack, "HELM-3", "Let's move to MongoDB")

    job = stack.run_refresh()

    assert job["status"] == "done"
    searches = [r for r in stack.jira.requests if r.url.path.endswith("/search/jql")]
    assert len(searches) >= 3
    assert PROJECT_KEY in stack.jira.searches[-1]
    assert len(_events(pg, "transition_proposed")) == 1
    seen = {
        row["external_id"]
        for row in pg.rows("SELECT external_id FROM raw_events WHERE kind = 'issue'")
    }
    assert len(seen) == 3
