from functools import cache

from helmuth.demo.scenario import load_scenario
from helmuth.ingest.bitbucket import RepositoryPath


@cache
def _tree() -> dict[str, bool]:
    scenario = load_scenario()
    files = {str(((scenario.get("spec") or {}).get("readme") or {}).get("path") or "README.md")}
    for pull_request in scenario.get("pull_requests") or []:
        for diff in pull_request.get("diffs") or []:
            files.add(str(diff).split(":", 1)[0].strip())
    tree: dict[str, bool] = {}
    for file in files:
        parts = file.strip("/").split("/")
        for depth in range(1, len(parts)):
            tree["/".join(parts[:depth])] = True
        tree["/".join(parts)] = False
    return tree


def _sorted(entries: list[RepositoryPath]) -> list[RepositoryPath]:
    return sorted(entries, key=lambda entry: (not entry.folder, entry.path.lower()))


def paths(text: str, folder: str, limit: int) -> list[RepositoryPath]:
    tree = _tree()
    if text:
        lowered = text.lower()
        found = [
            RepositoryPath(path=path, folder=is_folder)
            for path, is_folder in tree.items()
            if lowered in path.lower()
        ]
        return _sorted(found)[:limit]
    parent = folder.strip("/")
    prefix = f"{parent}/" if parent else ""
    children = [
        RepositoryPath(path=path, folder=is_folder)
        for path, is_folder in tree.items()
        if path.startswith(prefix) and "/" not in path[len(prefix) :]
    ]
    return _sorted(children)[:limit]
