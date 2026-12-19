import json
import re
from pathlib import Path

import yaml

from helmuth.main import app

ROOT = Path(__file__).resolve().parents[3]
PROD_URL = "https://helmuth-prod.fly.dev"
DEV_URL = "https://helmuth-dev.fly.dev"


def _manifest() -> dict:
    return yaml.safe_load((ROOT / "forge-app" / "manifest.yml").read_text())


def _scripts() -> dict[str, str]:
    return json.loads((ROOT / "forge-app" / "package.json").read_text())["scripts"]


def _readme() -> str:
    path = ROOT / "README.md"
    assert path.is_file(), "README.md is missing from the root"
    return path.read_text()


def _remote() -> dict:
    return next(r for r in _manifest()["remotes"] if r["key"] == "helmuth-backend")


def _variable_name() -> str:
    match = re.fullmatch(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}", _remote()["baseUrl"])
    assert match, "baseUrl must be a ${NAME} variable"
    return match.group(1)


def _variables() -> list:
    return _manifest().get("environment", {}).get("variables", [])


def test_T21_A1_manifest_does_not_hardcode_dev_backend():
    assert DEV_URL not in _remote()["baseUrl"]
    assert PROD_URL not in _remote()["baseUrl"]


def test_T21_A1_manifest_backend_is_a_declared_variable():
    name = _variable_name()
    declared = [v for v in _variables() if isinstance(v, dict) and v.get("key") == name]

    assert len(declared) == 1


def test_T21_A1_development_stays_on_helmuth_dev_by_default():
    name = _variable_name()
    declared = next(v for v in _variables() if v["key"] == name)

    assert declared["default"] == DEV_URL


def test_T21_A1_production_deploy_points_to_helmuth_prod():
    name = _variable_name()
    scripts = _scripts()
    production = [s for s in scripts.values() if "forge deploy" in s and "-e production" in s]

    assert production
    assert any(f"{name}={PROD_URL}" in s for s in production)


def test_T21_A1_production_deploy_builds_frontend_first():
    scripts = _scripts()
    production = [s for s in scripts.values() if "forge deploy" in s and "-e production" in s]

    assert any(s.index("build") < s.index("forge deploy") for s in production if "build" in s)


def test_T21_A1_development_deploy_does_not_touch_production():
    scripts = _scripts()

    assert "-e production" not in scripts["deploy"]
    assert PROD_URL not in scripts["deploy"]


def test_T21_A1_readme_exists_at_root():
    assert len(_readme().strip()) > 0


def test_T21_A1_readme_contains_production_install_link():
    links = re.findall(r"https://developer\.atlassian\.com/console/install/[^\s)>\]]+", _readme())

    assert links


def test_T21_A1_readme_describes_the_judge_path():
    readme = _readme()

    for expected in ("Load demo project", "Refresh", "baseline", "Confluence"):
        assert expected in readme, expected


def test_T21_A1_readme_says_no_backend_or_credentials_needed():
    readme = _readme().lower()

    assert "credential" in readme
    assert "15 minutes" in readme


def test_T21_A3_readme_describes_real_repository_with_read_only_token():
    readme = _readme()

    assert "Link a Bitbucket repository" in readme
    assert "Repositories: Read" in readme
    assert "Pull requests: Read" in readme


def test_T21_A3_readme_describes_uninstall_and_board_deletion():
    readme = _readme()

    assert "Delete board" in readme
    assert "uninstall" in readme.lower()


def test_T21_A1_readme_explains_the_two_helmuth_agents_in_rovo():
    readme = _readme()

    assert "Rovo" in readme
    assert re.search(r"two\s+(Rovo\s+)?agents?", readme, re.IGNORECASE)
    assert "demo site" in readme.lower()


def test_T21_A1_readme_mentions_teamwork_graph_25_row_limit():
    readme = _readme()

    assert "Teamwork Graph" in readme
    assert "25" in readme


def test_T21_A1_readme_has_development_section_with_verification_commands():
    readme = _readme()

    for command in (
        "cd forge-app && npm run build",
        "cd backend && docker build .",
        "cd forge-app && forge lint",
        "cd backend && uv run pytest tests/unit",
        "cd forge-app && npm test",
        "cd backend && uv run pytest tests/integration",
        "cd backend && uv run ruff check . && uv run mypy helmuth",
        "cd forge-app && npm run lint",
        "cd forge-app/static/board && npm run check:api",
        "cd backend && uv run python -m helmuth.export_openapi && git diff --exit-code openapi.json",  # noqa: E501
    ):
        assert command in readme, command
    assert "seed.py" in readme


def test_T21_A1_readme_has_no_secrets_or_dev_backend_as_instruction():
    readme = _readme()

    assert not re.search(r"ATATT[A-Za-z0-9_\-]{10,}", readme)
    assert not re.search(r"ghp_[A-Za-z0-9]{20,}", readme)


def test_T21_A2_readme_documents_120_minute_uptime_check():
    readme = _readme()

    assert "/health/budget" in readme
    assert "UptimeRobot" in readme
    assert "120" in readme
    assert "warning" in readme


def test_T21_A2_uptime_check_requires_no_credentials():
    schema = app.openapi()
    operation = schema["paths"]["/health/budget"]["get"]

    assert not operation.get("security")
    assert "Authorization" not in {p["name"] for p in operation.get("parameters", [])}


def test_T21_A2_check_response_has_only_ok_and_warning_keywords():
    schema = app.openapi()
    ref = schema["paths"]["/health/budget"]["get"]["responses"]["200"]["content"][
        "application/json"
    ]["schema"]["$ref"]
    body = schema["components"]["schemas"][ref.rsplit("/", 1)[1]]

    assert body["properties"]["status"]["enum"] == ["ok", "warning"]
    assert list(body["properties"]) == ["status"]


def test_T21_A2_production_suspends_and_wakes_on_check():
    import tomllib

    config = tomllib.loads((ROOT / "backend" / "fly.prod.toml").read_text())

    assert config["app"] == "helmuth-prod"
    assert config["http_service"]["auto_stop_machines"] == "suspend"
    assert config["http_service"]["auto_start_machines"] is True
    assert config["http_service"]["min_machines_running"] == 0
