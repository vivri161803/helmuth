from typing import Any

import pytest

from helmuth.ingest import jira as jira_module
from helmuth.ingest.atlassian import AtlassianError
from helmuth.ingest.jira import JiraClient
from helmuth.jobs.load_demo import DemoLoader

DONE_WITHOUT_RESOLUTION_FIELD = {
    "id": "31",
    "name": "Done",
    "to": {"id": "3", "name": "Done", "statusCategory": {"key": "done"}},
    "fields": {},
}


class TeamManagedJira:
    def __init__(self) -> None:
        self.labels: list[str] = []
        self.status = "In Progress"

    async def __call__(
        self,
        method: str,
        url: str,
        token: str,
        params: dict[str, Any] | None = None,
        body: Any = None,
    ) -> Any:
        path = url.split("/rest/api/3", 1)[1]
        if method == "GET" and path == "/issue/KAN-34/transitions":
            return {"transitions": [DONE_WITHOUT_RESOLUTION_FIELD]}
        if method == "POST" and path == "/issue/KAN-34/transitions":
            if set(body) != {"transition"}:
                raise AtlassianError("400 from Atlassian", 400)
            self.status = "Done"
            return None
        if method == "PUT" and path == "/issue/KAN-34":
            for entry in body["update"]["labels"]:
                self.labels.append(entry["add"])
            return None
        raise AssertionError(f"unexpected call {method} {path}")


@pytest.fixture
def team_managed_jira(monkeypatch: pytest.MonkeyPatch) -> TeamManagedJira:
    fake = TeamManagedJira()
    monkeypatch.setattr(jira_module, "request_json", fake)
    return fake


async def test_wont_do_senza_risoluzione_chiude_la_issue_e_aggiunge_l_etichetta_a_parte(
    team_managed_jira: TeamManagedJira,
) -> None:
    loader = DemoLoader.__new__(DemoLoader)
    loader.jira = JiraClient("cloud", "token")

    moved = await loader._move_to("KAN-34", "wont_do")

    assert moved is True
    assert team_managed_jira.status == "Done"
    assert team_managed_jira.labels == ["wont-do"]
