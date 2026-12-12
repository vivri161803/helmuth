import tomllib
from pathlib import Path

from helmuth.config import Settings

BACKEND = Path(__file__).resolve().parents[2]


def _env_example() -> dict[str, str]:
    values = {}
    for line in (BACKEND / ".env.example").read_text().splitlines():
        if "=" in line and not line.startswith("#"):
            key, _, value = line.partition("=")
            values[key.strip()] = value.strip()
    return values


def _fly_prod() -> dict:
    return tomllib.loads((BACKEND / "fly.prod.toml").read_text())


def _vm(config: dict) -> dict:
    vm = config["vm"]
    return vm[0] if isinstance(vm, list) else vm


def test_T28_A4_i_tetti_predefiniti_sono_mezzo_dollaro_e_due_dollari(monkeypatch, tmp_path):
    monkeypatch.delenv("TENANT_DAILY_BUDGET_USD", raising=False)
    monkeypatch.delenv("GLOBAL_DAILY_BUDGET_USD", raising=False)
    monkeypatch.chdir(tmp_path)

    settings = Settings(_env_file=None)

    assert settings.tenant_daily_budget_usd == 0.5
    assert settings.global_daily_budget_usd == 2.0


def test_T28_A4_env_example_riporta_i_nuovi_tetti():
    values = _env_example()

    assert float(values["TENANT_DAILY_BUDGET_USD"]) == 0.5
    assert float(values["GLOBAL_DAILY_BUDGET_USD"]) == 2.0


def test_T28_A5_la_configurazione_fly_di_produzione_esiste():
    assert (BACKEND / "fly.prod.toml").is_file()


def test_T28_A5_la_macchina_ha_512_mb_senza_swap():
    config = _fly_prod()
    vm = _vm(config)

    memory = str(vm.get("memory", vm.get("memory_mb", ""))).lower()
    assert memory in ("512mb", "512")
    assert config.get("swap_size_mb", 0) == 0


def test_T28_A5_la_macchina_si_sospende_senza_richieste():
    service = _fly_prod()["http_service"]

    assert service["auto_stop_machines"] == "suspend"
    assert service["min_machines_running"] == 0


def test_T28_A5_la_macchina_si_risveglia_alla_prima_richiesta():
    assert _fly_prod()["http_service"]["auto_start_machines"] is True
