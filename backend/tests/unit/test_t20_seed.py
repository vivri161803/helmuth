import subprocess
import sys
from pathlib import Path

SEED = Path(__file__).resolve().parents[3] / "demo" / "seed.py"
BACKEND = Path(__file__).resolve().parents[2]


def _run_without_credentials() -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SEED)],
        cwd=BACKEND,
        env={"PATH": "/usr/bin:/bin", "HOME": str(BACKEND)},
        capture_output=True,
        text=True,
        timeout=60,
    )


def test_T20_A3_seed_py_exists_in_demo():
    assert SEED.is_file()


def test_T20_A3_seed_py_without_credentials_exits_with_error_without_network():
    assert SEED.is_file()

    result = _run_without_credentials()

    assert result.returncode != 0
    assert "ModuleNotFoundError" not in result.stderr
    assert "ImportError" not in result.stderr
    assert result.stderr.strip() != ""


def test_T20_A3_seed_py_imports_helmuth_and_reuses_load_demo_creation():
    text = SEED.read_text()
    assert "helmuth" in text
    assert "load_demo" in text
