DONE_CATEGORY = "done"
MERGED = "MERGED"


def issue_committed(status_category: str | None) -> bool:
    return status_category == DONE_CATEGORY


def pull_request_committed(state: str | None) -> bool:
    return (state or "").upper() == MERGED


def page_committed() -> bool:
    return True
