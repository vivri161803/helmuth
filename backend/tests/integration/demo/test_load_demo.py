import datetime as dt
import html
import re
from typing import Any

from helmuth.domain.default_tiles import DEFAULT_TILES

from .conftest import PROJECT_KEY, SPACE_KEY, to_dt

PLACEHOLDER = re.compile(r"\{\{([^{}]+)\}\}")
STATUS_NAMES = {
    "todo": "To Do",
    "in_progress": "In Progress",
    "done": "Done",
    "wont_do": "Done",
}
STATUS_CATEGORIES = {
    "todo": "new",
    "in_progress": "indeterminate",
    "done": "done",
    "wont_do": "done",
}


def norm(text: str) -> str:
    return " ".join(text.split())


def adf_text(node: Any) -> str:
    if isinstance(node, dict):
        if node.get("type") == "text":
            return str(node.get("text", ""))
        return "\n".join(adf_text(child) for child in node.get("content", []))
    return ""


def html_text(value: str) -> str:
    return norm(html.unescape(re.sub(r"<[^>]+>", "", value)))


def key_map(atlassian: Any, scenario: dict[str, Any]) -> dict[str, str]:
    titles = [issue["title"] for issue in scenario["issues"]]
    assert len(set(titles)) == len(titles)
    return {
        issue["key"]: atlassian.issue_by_summary(issue["title"]).key for issue in scenario["issues"]
    }


def fill(text: str, keys: dict[str, str]) -> str:
    return PLACEHOLDER.sub(lambda match: keys[match.group(1)], text)


def final_status(issue: dict[str, Any]) -> str:
    changes = issue.get("status_changes", [])
    return changes[-1]["status"] if changes else "todo"


def tenant_demo_loaded_on(pg: Any) -> Any:
    return pg.rows("SELECT demo_loaded_on FROM tenants")[0]["demo_loaded_on"]


def utc_today() -> dt.date:
    return dt.datetime.now(dt.UTC).date()


def test_T6_A1_confluence_spaces_listed_with_key_and_name(demo, atlassian):
    response = demo.client.get("/api/setup/confluence-spaces", headers=demo.system_headers)
    assert response.status_code == 200, response.text
    spaces = {space["key"]: space["name"] for space in response.json()["spaces"]}
    assert spaces[SPACE_KEY] == "Engineering"
    assert spaces["OPS"] == "Operations"
    assert atlassian.writes == []


def test_T6_A1_job_reaches_done_with_five_steps_and_no_warning(demo):
    response = demo.start()
    assert response.status_code in (200, 201, 202), response.text
    job_id = response.json()["job_id"]
    job = demo.wait(job_id)
    assert job["type"] == "load_demo"
    assert job["status"] == "done"
    assert job["error"] is None
    assert job["progress"] == 100
    assert len(job["result"]["completed_steps"]) == 5
    assert job["result"]["warnings"] == []


def test_T6_A1_issues_created_with_description_comments_and_final_status(demo, atlassian, scenario):
    demo.run_all()
    keys = key_map(atlassian, scenario)
    assert len(atlassian.issues) == len(scenario["issues"])
    for item in scenario["issues"]:
        issue = atlassian.issues[keys[item["key"]]]
        description = issue.fields["description"]
        assert description["type"] == "doc"
        assert norm(adf_text(description)) == norm(fill(item["description"], keys))
        texts = {norm(adf_text(comment["body"])) for comment in issue.comments}
        expected = {norm(fill(comment["body"], keys)) for comment in item.get("comments", [])}
        assert texts == expected
        assert len(issue.comments) == len(item.get("comments", []))
        assert issue.category == STATUS_CATEGORIES[final_status(item)]
        path = [STATUS_NAMES[change["status"]] for change in item.get("status_changes", [])]
        assert issue.transitions_done == path


def test_T6_A1_issues_created_before_pages(demo, atlassian):
    demo.run_all()
    last_issue = max(issue.seq for issue in atlassian.issues.values())
    first_page = min(page.seq for page in atlassian.pages.values())
    assert last_issue < first_page


def test_T6_A1_simulated_date_properties_on_issues(demo, atlassian, scenario):
    demo.run_all()
    keys = key_map(atlassian, scenario)
    for item in scenario["issues"]:
        issue = atlassian.issues[keys[item["key"]]]
        assert to_dt(issue.properties["helmuth.demo_date"]) == to_dt(item["created_at"])
        changes = item.get("status_changes", [])
        if changes:
            dates = issue.properties["helmuth.demo_status_dates"]
            assert [to_dt(value) for value in dates] == [to_dt(c["at"]) for c in changes]
        comment_dates = issue.properties.get("helmuth.demo_comment_dates", {})
        for comment in item.get("comments", []):
            text = norm(fill(comment["body"], keys))
            created = [c for c in issue.comments if norm(adf_text(c["body"])) == text]
            assert len(created) == 1
            assert to_dt(comment_dates[created[0]["id"]]) == to_dt(comment["at"])


def test_T6_A1_spec_page_created_in_chosen_space_with_simulated_date(demo, atlassian, scenario):
    demo.run_all()
    spec = scenario["spec"]["page"]
    page = atlassian.page_by_title(spec["title"])
    assert page.space_id == atlassian.spaces[SPACE_KEY][0]
    assert "All inter-service communication goes through Kafka topics" in html_text(
        page.versions[0]
    )
    assert to_dt(page.properties["helmuth.demo_date"]) == to_dt(spec["date"])


def test_T6_A1_work_pages_with_versions_real_keys_and_remote_links(demo, atlassian, scenario):
    demo.run_all()
    keys = key_map(atlassian, scenario)
    for item in scenario["pages"]:
        page = atlassian.page_by_title(item["title"])
        assert page.space_id == atlassian.spaces[SPACE_KEY][0]
        assert len(page.versions) == len(item["versions"])
        for stored, version in zip(page.versions, item["versions"], strict=True):
            assert norm(fill(version["body"], keys)) in html_text(stored)
        dates = page.properties["helmuth.demo_version_dates"]
        assert [to_dt(value) for value in dates] == [to_dt(v["at"]) for v in item["versions"]]
        links = atlassian.issues[keys[item["issue"]]].remote_links
        assert any(page.id in str(link.get("url", "")) for link in links)


def test_T6_A1_no_placeholder_left_in_writes_or_events(demo, atlassian, pg):
    demo.run_all()
    assert atlassian.writes
    assert all("{{" not in repr(write.body) for write in atlassian.writes)
    rows = pg.rows("SELECT payload::text AS p FROM raw_events")
    assert rows
    assert all("{{" not in row["p"] for row in rows)


def test_T6_A1_draft_demo_board_with_seven_tiles_and_spec_documents(demo, atlassian, scenario, pg):
    demo.run_all()
    board = pg.rows("SELECT * FROM boards")
    assert len(board) == 1
    assert board[0]["status"] == "draft"
    assert board[0]["is_demo"] is True
    assert board[0]["jira_project_key"] == PROJECT_KEY
    assert board[0]["confluence_space_key"] == SPACE_KEY
    assert board[0]["repo_workspace"] is None
    assert board[0]["repo_token_encrypted"] is None
    tiles = {(t["title"], t["q"], t["r"]) for t in pg.rows("SELECT title, q, r FROM tiles")}
    assert tiles == {(t.title, t.q, t.r) for t in DEFAULT_TILES}
    documents = {
        (row["kind"], row["ref"]) for row in pg.rows("SELECT kind, ref FROM spec_documents")
    }
    spec_page = atlassian.page_by_title(scenario["spec"]["page"]["title"])
    assert documents == {
        ("confluence", spec_page.id),
        ("repo_file", scenario["spec"]["readme"]["path"]),
    }
    api_board = demo.board()
    assert api_board["status"] == "draft"
    assert len(api_board["tiles"]) == 7


def test_T6_A1_bitbucket_events_with_simulated_dates_and_graph_edges(demo, atlassian, scenario, pg):
    demo.run_all()
    keys = key_map(atlassian, scenario)
    events = pg.rows(
        "SELECT kind, external_id, occurred_at, payload::text AS p FROM raw_events "
        "WHERE source = 'bitbucket'"
    )
    pull_requests = scenario["pull_requests"]
    kinds = [event["kind"] for event in events]
    assert kinds.count("pull_request") == len(pull_requests)
    commits = {c["hash"]: c["at"] for pr in pull_requests for c in pr["commits"]}
    assert kinds.count("commit") == len(commits)
    stored_commits = {e["external_id"]: e["occurred_at"] for e in events if e["kind"] == "commit"}
    assert {h: to_dt(at) for h, at in commits.items()} == stored_commits
    comment_dates = {to_dt(c["at"]) for pr in pull_requests for c in pr["comments"]}
    assert comment_dates == {e["occurred_at"] for e in events if e["kind"] == "pr_comment"}
    assert "dependency_diff" in kinds
    titles = " ".join(e["p"] for e in events if e["kind"] == "pull_request")
    for pr in pull_requests:
        assert fill(pr["title"], keys) in titles

    links = pg.rows("SELECT from_ref, to_ref, relation, source FROM link_map")
    assert links
    assert {link["source"] for link in links} == {"payload"}
    issue_pr = {
        frozenset((link["from_ref"], link["to_ref"]))
        for link in links
        if link["relation"] == "issue_pr"
    }
    for pr in pull_requests:
        match = PLACEHOLDER.search(pr["title"])
        assert match
        ref = f"jira:issue:{keys[match.group(1)]}"
        assert any(ref in pair for pair in issue_pr)
    issue_page = {
        frozenset((link["from_ref"], link["to_ref"]))
        for link in links
        if link["relation"] == "issue_page"
    }
    for item in scenario["pages"]:
        page = atlassian.page_by_title(item["title"])
        pair = frozenset((f"jira:issue:{keys[item['issue']]}", f"confluence:page:{page.id}"))
        assert pair in issue_page


def test_T6_A1_extraction_brings_draft_decisions_without_touching_bitbucket(
    demo, atlassian, scenario, fake_bitbucket
):
    demo.run_all()
    by_id = {decision["id"]: decision for decision in scenario["decisions"]}
    response = demo.client.get("/api/baseline/draft", headers=demo.headers)
    assert response.status_code == 200
    statements = {item["decision"]["statement"] for item in response.json()["items"]}
    assert by_id["D1"]["statement"] in statements
    assert by_id["D29"]["statement"] in statements
    assert fake_bitbucket.calls == []
    board = demo.board()
    assert board["status"] == "draft"
    assert board["job"]["type"] == "build_baseline"
    assert board["job"]["status"] == "done"


def test_T6_A2_board_returns_just_started_load_demo_job(demo):
    response = demo.start()
    job_id = response.json()["job_id"]
    job = demo.board()["job"]
    assert job["type"] in ("load_demo", "build_baseline")
    if job["type"] == "load_demo":
        assert job["id"] == job_id
        assert job["status"] in ("queued", "running", "done")
    finished = demo.wait(job_id)
    assert finished["status"] == "done"
    demo.wait_extraction()


def test_T6_A3_second_load_same_day_rejected_even_without_board(demo, atlassian, pg):
    demo.run_all()
    assert tenant_demo_loaded_on(pg) == utc_today()
    pg.rows("DELETE FROM boards RETURNING id")
    writes_before = len(atlassian.writes)
    jobs_before = pg.count("jobs")
    response = demo.start()
    assert response.status_code == 429
    assert response.json()["error"] == "demo_daily_limit"
    assert len(atlassian.writes) == writes_before
    assert pg.count("jobs") == jobs_before
    assert tenant_demo_loaded_on(pg) == utc_today()


def test_T6_A3_yesterdays_load_does_not_block_todays(demo, pg):
    demo.board()
    pg.rows("UPDATE tenants SET demo_loaded_on = (now() at time zone 'utc')::date - 1 RETURNING id")
    response = demo.start()
    assert response.status_code in (200, 201, 202), response.text
    demo.wait(response.json()["job_id"])
    demo.wait_extraction()


def test_T6_A3_load_failed_before_board_frees_the_limit(demo, atlassian, pg):
    atlassian.fail_page_creation = True
    failed = demo.run()
    assert failed["status"] == "failed"
    assert failed["error"]
    assert pg.count("boards") == 0
    assert tenant_demo_loaded_on(pg) is None
    assert demo.board()["status"] == "none"

    atlassian.fail_page_creation = False
    retry = demo.start()
    assert retry.status_code in (200, 201, 202), retry.text
    assert demo.wait(retry.json()["job_id"])["status"] == "done"
    demo.wait_extraction()
    assert tenant_demo_loaded_on(pg) == utc_today()


def test_T6_A3_existing_board_returns_409_before_limit(demo, pg):
    demo.run_all()
    response = demo.start()
    assert response.status_code == 409
    assert response.json()["error"] == "board_exists"


def test_T6_A3_spending_cap_reached_returns_429_without_queueing(demo, atlassian, pg):
    demo.board()
    tenant_id = pg.rows("SELECT id FROM tenants")[0]["id"]
    pg.rows(
        "INSERT INTO spend (tenant_id, day, usd) "
        "VALUES (:t, (now() at time zone 'utc')::date, 100) RETURNING id",
        t=tenant_id,
    )
    response = demo.start()
    assert response.status_code == 429
    assert response.json()["error"] == "budget_exceeded"
    assert atlassian.writes == []
    assert pg.rows("SELECT count(*) AS n FROM jobs WHERE type = 'load_demo'")[0]["n"] == 0
    assert tenant_demo_loaded_on(pg) is None


def test_T6_A4_without_create_issue_permission_job_stops_before_writing(demo, atlassian, pg):
    atlassian.granted = {"TRANSITION_ISSUES", "ADD_COMMENTS", "EDIT_ISSUES"}
    job = demo.run()
    assert job["status"] == "failed"
    assert job["error"] == "app_missing_permissions"
    assert atlassian.writes == []
    query = atlassian.permission_queries[0]
    assert query["projectKey"] == PROJECT_KEY
    assert "CREATE_ISSUES" in query["permissions"].split(",")
    board = demo.board()
    assert board["status"] == "none"
    assert board["job"]["status"] == "failed"
    assert board["job"]["error"] == "app_missing_permissions"
    assert pg.count("boards") == 0
    assert tenant_demo_loaded_on(pg) is None


def test_T6_A5_without_wont_do_status_issue_goes_to_done_with_resolution(demo, atlassian, scenario):
    demo.run_all()
    keys = key_map(atlassian, scenario)
    wont_do = [i for i in scenario["issues"] if final_status(i) == "wont_do"]
    assert wont_do
    for item in wont_do:
        issue = atlassian.issues[keys[item["key"]]]
        assert issue.category == "done"
        assert issue.resolution == "Won't Do"


def test_T6_A5_without_wont_do_resolution_issue_goes_to_done_with_label(demo, atlassian, scenario):
    atlassian.wont_do_resolution = False
    job = demo.run()
    assert job["status"] == "done"
    keys = key_map(atlassian, scenario)
    wont_do = [i for i in scenario["issues"] if final_status(i) == "wont_do"]
    assert wont_do
    for item in wont_do:
        issue = atlassian.issues[keys[item["key"]]]
        assert issue.category == "done"
        assert "wont-do" in issue.labels
        assert issue.resolution != "Won't Do"
    others = [i for i in scenario["issues"] if final_status(i) == "done"]
    assert all("wont-do" not in atlassian.issues[keys[i["key"]]].labels for i in others)
    demo.wait_extraction()


def test_T6_A5_unreachable_cases_appear_among_job_warnings(demo, atlassian, scenario):
    atlassian.done_available = False
    job = demo.run()
    assert job["status"] == "done"
    assert job["result"]["warnings"]
    keys = key_map(atlassian, scenario)
    for item in scenario["issues"]:
        if final_status(item) in ("done", "wont_do"):
            assert atlassian.issues[keys[item["key"]]].category != "done"
    demo.wait_extraction()
