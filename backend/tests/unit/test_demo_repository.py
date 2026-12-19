from helmuth.demo import repository


def test_browse_root_shows_folders_first():
    entries = repository.paths("", "", 10)
    folders = [entry.path for entry in entries if entry.folder]
    files = [entry.path for entry in entries if not entry.folder]
    assert {"config", "portal"} <= set(folders)
    assert "README.md" in files
    assert entries[: len(folders)] == [entry for entry in entries if entry.folder]


def test_browse_enters_subfolder():
    entries = repository.paths("", "portal/src", 10)
    assert [(entry.path, entry.folder) for entry in entries] == [("portal/src/pages", True)]


def test_search_finds_files_and_folders_by_text():
    paths = {entry.path for entry in repository.paths("pages", "", 10)}
    assert "portal/src/pages" in paths
    assert "portal/src/pages/payments.tsx" in paths


def test_search_respects_limit():
    assert len(repository.paths("o", "", 2)) == 2
