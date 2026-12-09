import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]


@pytest.mark.parametrize("folder", ["forge-app", "backend", "demo", "eval", "fixtures"])
def test_T0_A1_cartelle_del_monorepo(folder):
    assert (ROOT / folder).is_dir()


@pytest.mark.parametrize(
    "path",
    [
        "backend/pyproject.toml",
        "backend/uv.lock",
        "backend/Dockerfile",
        "backend/fly.toml",
        "backend/.env.example",
        "backend/helmuth/main.py",
        "backend/helmuth/config.py",
        "forge-app/manifest.yml",
        "forge-app/package.json",
        "forge-app/static/board/package.json",
        "forge-app/static/board/vite.config.ts",
        "forge-app/static/space-link/index.html",
    ],
)
def test_T0_A1_file_di_build_presenti(path):
    assert (ROOT / path).is_file()


def test_T0_A1_script_npm_di_forge_app():
    scripts = json.loads((ROOT / "forge-app/package.json").read_text())["scripts"]
    for name in ("build", "deploy", "lint", "test"):
        assert name in scripts


def test_T0_A1_script_npm_della_board():
    scripts = json.loads((ROOT / "forge-app/static/board/package.json").read_text())["scripts"]
    for name in ("test", "lint", "gen:api", "check:api"):
        assert name in scripts


def test_T0_A1_gitignore_esclude_artefatti():
    lines = (ROOT / ".gitignore").read_text().splitlines()
    for entry in ("node_modules/", "dist/", ".venv/", "__pycache__/", ".env", "eval/results/"):
        assert entry in lines


def test_T0_A1_env_example_ha_gli_interruttori():
    text = (ROOT / "backend/.env.example").read_text()
    assert "PURGE_INACTIVE_ENABLED=" in text
    assert "CONFLUENCE_WRITE_ENABLED=" in text
    assert "FORGE_APP_ID=" in text
    assert "DATABASE_URL=" in text


def test_T0_A1_fly_toml_controllo_health():
    text = (ROOT / "backend/fly.toml").read_text()
    assert "/health" in text
    assert "8080" in text
    assert "fra" in text
