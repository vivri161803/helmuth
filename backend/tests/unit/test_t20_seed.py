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


def test_T20_A3_seed_py_esiste_in_demo():
    assert SEED.is_file()


def test_T20_A3_seed_py_senza_credenziali_nell_ambiente_esce_con_errore_senza_chiamare_la_rete():
    assert SEED.is_file()

    result = _run_without_credentials()

    assert result.returncode != 0
    assert "ModuleNotFoundError" not in result.stderr
    assert "ImportError" not in result.stderr
    assert result.stderr.strip() != ""


def test_T20_A3_seed_py_importa_il_pacchetto_helmuth_e_riusa_la_creazione_di_load_demo():
    text = SEED.read_text()
    assert "helmuth" in text
    assert "load_demo" in text
