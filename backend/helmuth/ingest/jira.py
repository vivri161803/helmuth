from typing import Any

from helmuth.ingest.adf import text_to_adf
from helmuth.ingest.atlassian import jira_base_url, request_json

API = "/rest/api/3"


class JiraClient:
    def __init__(self, cloud_id: str, token: str) -> None:
        self.base = f"{jira_base_url(cloud_id)}{API}"
        self.token = token

    async def _call(
        self, method: str, path: str, params: dict[str, Any] | None = None, body: Any = None
    ) -> Any:
        return await request_json(method, f"{self.base}{path}", self.token, params, body)

    async def missing_permissions(self, project_key: str, permissions: list[str]) -> list[str]:
        result = await self._call(
            "GET",
            "/mypermissions",
            params={"projectKey": project_key, "permissions": ",".join(permissions)},
        )
        granted = (result or {}).get("permissions") or {}
        return [name for name in permissions if not (granted.get(name) or {}).get("havePermission")]

    async def issue_type(self, project_key: str, preferred: str = "Task") -> dict[str, str]:
        result = await self._call("GET", f"/issue/createmeta/{project_key}/issuetypes")
        types = (result or {}).get("issueTypes") or (result or {}).get("values") or []
        standard = [kind for kind in types if not kind.get("subtask")]
        for kind in standard:
            if kind.get("name") == preferred:
                return {"id": str(kind["id"])}
        if standard:
            return {"id": str(standard[0]["id"])}
        return {"name": preferred}

    async def create_issue(
        self, project_key: str, issue_type: dict[str, str], summary: str, description: str
    ) -> str:
        result = await self._call(
            "POST",
            "/issue",
            body={
                "fields": {
                    "project": {"key": project_key},
                    "issuetype": issue_type,
                    "summary": summary,
                    "description": text_to_adf(description),
                }
            },
        )
        return str(result["key"])

    async def add_comment(self, issue_key: str, text: str) -> str:
        result = await self._call(
            "POST", f"/issue/{issue_key}/comment", body={"body": text_to_adf(text)}
        )
        return str(result["id"])

    async def set_property(self, issue_key: str, name: str, value: Any) -> None:
        await self._call("PUT", f"/issue/{issue_key}/properties/{name}", body=value)

    async def transitions(self, issue_key: str) -> list[dict[str, Any]]:
        result = await self._call(
            "GET", f"/issue/{issue_key}/transitions", params={"expand": "transitions.fields"}
        )
        return list((result or {}).get("transitions") or [])

    async def transition(
        self,
        issue_key: str,
        transition_id: str,
        resolution: str | None = None,
        add_label: str | None = None,
    ) -> None:
        body: dict[str, Any] = {"transition": {"id": transition_id}}
        if resolution:
            body["fields"] = {"resolution": {"name": resolution}}
        if add_label:
            body["update"] = {"labels": [{"add": add_label}]}
        await self._call("POST", f"/issue/{issue_key}/transitions", body=body)

    async def add_remote_link(self, issue_key: str, url: str, title: str) -> None:
        await self._call(
            "POST",
            f"/issue/{issue_key}/remotelink",
            body={"object": {"url": url, "title": title}},
        )
