import datetime as dt
from typing import Any

import httpx

from ..replay.conftest import BEFORE_TIME_ZERO
from .conftest import CONFLUENCE_PAGES, _wrap

SHA = "5e5e5e5e5e5e5e5e5e5e5e5e5e5e5e5e5e5e5e5e"
PACKAGE_DIFF = (
    '--- a/package.json\n+++ b/package.json\n-    "pg": "^8.11.0",\n+    "mongoose": "^8.0.3",\n'
)


def _proposals(pg: Any) -> list[dict[str, Any]]:
    return pg.rows("SELECT payload FROM events WHERE type = 'transition_proposed' ORDER BY seq")


def test_T9_remote_link_to_missing_page_does_not_block_refresh(
    stack, confluence, fake_bitbucket, pg
):
    def missing(request: httpx.Request) -> httpx.Response | None:
        if request.url.host == "api.atlassian.com" and request.url.path.startswith(
            CONFLUENCE_PAGES + "9999"
        ):
            return httpx.Response(404, json={"message": "not found"}, request=request)
        return None

    _wrap(fake_bitbucket, missing)
    stack.jira.add_issue("HELM-1", "Data layer notes")
    stack.jira.link_page("HELM-1", "9999")
    stack.activate()
    stack.jira.comment("HELM-1", "Let's move to MongoDB")

    job = stack.run_refresh()

    assert job["status"] == "done", job
    assert len(_proposals(pg)) == 1


def test_T9_pr_opened_before_time_zero_and_merged_after_enters_replay(stack, activity, pg):
    stack.activate()
    pr = activity.add_pull_request(
        7,
        "Adopt MongoDB",
        "We adopt MongoDB as the primary database.",
        "MERGED",
        at=BEFORE_TIME_ZERO,
    )
    pr.updated_on = dt.datetime.now(dt.UTC)

    job = stack.run_refresh()

    assert job["status"] == "done", job
    proposals = _proposals(pg)
    assert len(proposals) == 1
    assert proposals[0]["payload"]["to_state"] == "superseded"


def test_T9_merge_commit_without_key_stays_in_pr_change(stack, activity, pg):
    stack.activate()
    stack.jira.add_issue("HELM-1", "Database driver", "Which driver should we use for storage?")
    activity.add_commit(SHA, "Squashed changes", {"package.json": PACKAGE_DIFF})
    activity.add_pull_request(
        7,
        "HELM-1 Switch the database driver",
        "We adopt MongoDB as the primary database.",
        "MERGED",
        merge_commit=SHA,
    )

    stack.run_refresh()

    proposals = _proposals(pg)
    assert len(proposals) == 1
    cited = set(proposals[0]["payload"]["evidence"][0]["raw_event_ids"])
    diffs = {
        str(row["id"])
        for row in pg.rows("SELECT id FROM raw_events WHERE kind = 'dependency_diff'")
    }
    assert diffs and diffs <= cited
