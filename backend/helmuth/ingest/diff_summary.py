import fnmatch
import re

MAX_LINES = 20
DEPENDENCY_PATTERNS = (
    "package.json",
    "pyproject.toml",
    "requirements*.txt",
    "pom.xml",
    "build.gradle*",
    "go.mod",
)
CONFIG_PATTERNS = (
    "Dockerfile",
    "docker-compose*.yml",
    "docker-compose*.yaml",
    "*.tf",
    ".env.example",
)
JSON_ENTRY = re.compile(r'^\s*"([^"]+)"\s*:')
PY_REQUIREMENT = re.compile(r"^\s*([A-Za-z0-9_.\-\[\]]+)\s*(?:[=<>!~]=|[<>]|$)")
TOML_ENTRY = re.compile(r'^\s*"?([A-Za-z0-9_.\-]+)"?\s*(?:=|[<>=!~])')
GO_ENTRY = re.compile(r"^\s*(?:require\s+)?([\w.\-/]+)\s+v[\w.\-+]+")
XML_ARTIFACT = re.compile(r"<artifactId>([^<]+)</artifactId>")
GRADLE_ENTRY = re.compile(r"['\"]([\w.\-]+:[\w.\-]+)(?::[^'\"]+)?['\"]")
KEY_ASSIGNMENT = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_.\-]*)\s*[=:]")
DOCKER_INSTRUCTION = re.compile(r"^\s*([A-Z]+)\b")


def _name(path: str) -> str:
    return path.rsplit("/", 1)[-1]


def _matches(path: str, patterns: tuple[str, ...]) -> bool:
    return any(fnmatch.fnmatch(_name(path), pattern) for pattern in patterns)


def is_tracked_file(path: str) -> bool:
    return _matches(path, DEPENDENCY_PATTERNS) or _matches(path, CONFIG_PATTERNS)


def _changed_lines(diff: str) -> tuple[list[str], list[str]]:
    added: list[str] = []
    removed: list[str] = []
    for line in diff.splitlines():
        if line.startswith(("+++", "---")):
            continue
        if line.startswith("+"):
            added.append(line[1:])
        elif line.startswith("-"):
            removed.append(line[1:])
    return added, removed


def _dependency_name(path: str, line: str) -> str | None:
    name = _name(path)
    patterns: list[re.Pattern[str]]
    if name == "package.json":
        patterns = [JSON_ENTRY]
    elif fnmatch.fnmatch(name, "requirements*.txt"):
        patterns = [PY_REQUIREMENT]
    elif name == "pyproject.toml":
        patterns = [TOML_ENTRY]
    elif name == "go.mod":
        patterns = [GO_ENTRY]
    elif name == "pom.xml":
        patterns = [XML_ARTIFACT]
    else:
        patterns = [GRADLE_ENTRY]
    for pattern in patterns:
        match = pattern.search(line)
        if match:
            return match.group(1)
    return None


def _config_key(path: str, line: str) -> str | None:
    pattern = DOCKER_INSTRUCTION if _name(path) == "Dockerfile" else KEY_ASSIGNMENT
    match = pattern.search(line)
    return match.group(1) if match else None


def summarize(path: str, diff: str) -> str:
    added, removed = _changed_lines(diff)
    if _matches(path, DEPENDENCY_PATTERNS):
        new = {n for n in (_dependency_name(path, line) for line in added) if n}
        old = {n for n in (_dependency_name(path, line) for line in removed) if n}
        lines = [f"added {name}" for name in sorted(new - old)]
        lines += [f"removed {name}" for name in sorted(old - new)]
        lines += [f"changed {name}" for name in sorted(new & old)]
    else:
        keys = {k for k in (_config_key(path, line) for line in added + removed) if k}
        lines = [f"changed key {key}" for key in sorted(keys)]
    shown = lines[:MAX_LINES]
    return f"{path}: " + ("; ".join(shown) if shown else "no dependency or key change")
