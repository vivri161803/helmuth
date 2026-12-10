from typing import Any

from helmuth.ingest.adf import text_to_adf
from helmuth.ingest.atlassian import AtlassianError, jira_base_url, request_json
from helmuth.ingest.payload_links import page_id_from_url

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

    async def standard_issue_types(self, project_key: str) -> list[dict[str, Any]]:
        result = await self._call("GET", f"/issue/createmeta/{project_key}/issuetypes")
        types = (result or {}).get("issueTypes") or (result or {}).get("values") or []
        return [kind for kind in types if not kind.get("subtask")]

    async def issue_type(self, project_key: str, preferred: str = "Task") -> dict[str, str]:
        standard = await self.standard_issue_types(project_key)
        for kind in standard:
            if kind.get("name") == preferred:
                return {"id": str(kind["id"])}
        if standard:
            return {"id": str(standard[0]["id"])}
        return {"name": preferred}

    async def create_issue(
        self, project_key: str, issue_type: dict[str, str], summary: str, description: str
    ) -> str:
        key, _ = await self.create_issue_with_link(project_key, issue_type, summary, description)
        return key

    async def create_issue_with_link(
        self,
        project_key: str,
        issue_type: dict[str, str],
        summary: str,
        description: str,
        *,
        labels: list[str] | None = None,
        assignee_account_id: str | None = None,
        properties: dict[str, Any] | None = None,
    ) -> tuple[str, str | None]:
        fields: dict[str, Any] = {
            "project": {"key": project_key},
            "issuetype": issue_type,
            "summary": summary,
            "description": text_to_adf(description),
        }
        if labels:
            fields["labels"] = labels
        if assignee_account_id:
            fields["assignee"] = {"accountId": assignee_account_id}
        body: dict[str, Any] = {"fields": fields}
        if properties:
            body["properties"] = [{"key": key, "value": value} for key, value in properties.items()]
        result = await self._call("POST", "/issue", body=body)
        return str(result["key"]), result.get("self")

    async def has_property(self, issue_key: str, name: str) -> bool:
        try:
            await self._call("GET", f"/issue/{issue_key}/properties/{name}")
        except AtlassianError as error:
            if error.status == 404:
                return False
            raise
        return True

    async def assignable_user(self, project_key: str, account_id: str) -> str | None:
        found = await self._call(
            "GET",
            "/user/assignable/search",
            params={"project": project_key, "accountId": account_id},
        )
        for user in found or []:
            if user.get("accountId") == account_id and user.get("active", True):
                return str(user.get("displayName") or account_id)
        return None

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
    ) -> None:
        body: dict[str, Any] = {"transition": {"id": transition_id}}
        if resolution:
            body["fields"] = {"resolution": {"name": resolution}}
        await self._call("POST", f"/issue/{issue_key}/transitions", body=body)

    async def add_label(self, issue_key: str, label: str) -> None:
        await self._call(
            "PUT", f"/issue/{issue_key}", body={"update": {"labels": [{"add": label}]}}
        )

    async def add_remote_link(self, issue_key: str, url: str, title: str) -> None:
        await self._call(
            "POST",
            f"/issue/{issue_key}/remotelink",
            body={"object": {"url": url, "title": title}},
        )


SEARCH_FIELDS = (
    "summary,description,status,resolution,labels,issuetype,created,updated,creator,reporter"
)
PAGE_SIZE = 100


class JiraReader(JiraClient):
    async def search_updated(
        self, project_key: str, since: str, properties: list[str]
    ) -> list[dict[str, Any]]:
        found: list[dict[str, Any]] = []
        token: str | None = None
        jql = f'project = "{project_key}" AND updated >= "{since}" ORDER BY updated ASC'
        while True:
            params: dict[str, Any] = {
                "jql": jql,
                "fields": SEARCH_FIELDS,
                "properties": ",".join(properties),
                "maxResults": PAGE_SIZE,
            }
            if token:
                params["nextPageToken"] = token
            page = await self._call("GET", "/search/jql", params=params) or {}
            found.extend(page.get("issues") or [])
            token = page.get("nextPageToken")
            if page.get("isLast", True) or not token:
                return found

    async def _paged(
        self, path: str, key: str, extra: dict[str, Any] | None = None
    ) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        start = 0
        while True:
            params = {**(extra or {}), "startAt": start, "maxResults": PAGE_SIZE}
            page = await self._call("GET", path, params=params) or {}
            batch = page.get(key) or []
            items.extend(batch)
            start += len(batch)
            total = page.get("total")
            if not batch or page.get("isLast") or (total is not None and start >= int(total)):
                return items

    async def comments(self, issue_key: str) -> list[dict[str, Any]]:
        return await self._paged(f"/issue/{issue_key}/comment", "comments", {"orderBy": "created"})

    async def changelog(self, issue_key: str) -> list[dict[str, Any]]:
        return await self._paged(f"/issue/{issue_key}/changelog", "values")

    async def remote_page_ids(self, issue_key: str, site_url: str | None = None) -> list[str]:
        try:
            links = await self._call("GET", f"/issue/{issue_key}/remotelink")
        except AtlassianError as error:
            if error.status == 404:
                return []
            raise
        found: list[str] = []
        for link in links or []:
            page_id = page_id_from_url(((link or {}).get("object") or {}).get("url"), site_url)
            if page_id and page_id not in found:
                found.append(page_id)
        return found
