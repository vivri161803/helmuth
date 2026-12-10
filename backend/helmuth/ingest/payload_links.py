import re
from collections.abc import Iterable

DEMO_DATE_LINE = re.compile(r"^demo_date: (\d{4}-\d{2}-\d{2}T[\d:]+Z)$")
PAGE_ID_IN_URL = re.compile(r"(?:pageId=|/pages/)(\d+)")


def issue_keys(project_key: str, texts: Iterable[str | None]) -> list[str]:
    pattern = re.compile(rf"\b{re.escape(project_key)}-\d+\b")
    found: list[str] = []
    for text in texts:
        for key in pattern.findall(text or ""):
            if key not in found:
                found.append(key)
    return found


def split_demo_date(text: str | None) -> tuple[str, str | None]:
    lines = (text or "").rstrip("\n").split("\n")
    if lines and DEMO_DATE_LINE.match(lines[-1].strip()):
        match = DEMO_DATE_LINE.match(lines[-1].strip())
        assert match is not None
        return "\n".join(lines[:-1]).rstrip(), match.group(1)
    return text or "", None


def page_id_from_url(url: str | None, site_url: str | None = None) -> str | None:
    if site_url and not (url or "").startswith(site_url.rstrip("/") + "/"):
        return None
    match = PAGE_ID_IN_URL.search(url or "")
    return match.group(1) if match else None
