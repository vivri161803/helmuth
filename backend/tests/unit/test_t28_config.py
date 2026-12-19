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


def test_T28_A4_default_caps_are_half_dollar_and_two_dollars(monkeypatch, tmp_path):
    monkeypatch.delenv("TENANT_DAILY_BUDGET_USD", raising=False)
    monkeypatch.delenv("GLOBAL_DAILY_BUDGET_USD", raising=False)
    monkeypatch.chdir(tmp_path)

    settings = Settings(_env_file=None)

    assert settings.tenant_daily_budget_usd == 0.5
    assert settings.global_daily_budget_usd == 2.0


def test_T28_A4_env_example_has_the_new_caps():
    values = _env_example()

    assert float(values["TENANT_DAILY_BUDGET_USD"]) == 0.5
    assert float(values["GLOBAL_DAILY_BUDGET_USD"]) == 2.0


def test_T28_A5_production_fly_config_exists():
    assert (BACKEND / "fly.prod.toml").is_file()


def test_T28_A5_machine_has_512_mb_without_swap():
    config = _fly_prod()
    vm = _vm(config)

    memory = str(vm.get("memory", vm.get("memory_mb", ""))).lower()
    assert memory in ("512mb", "512")
    assert config.get("swap_size_mb", 0) == 0


def test_T28_A5_machine_suspends_without_requests():
    service = _fly_prod()["http_service"]

    assert service["auto_stop_machines"] == "suspend"
    assert service["min_machines_running"] == 0


def test_T28_A5_machine_wakes_on_first_request():
    assert _fly_prod()["http_service"]["auto_start_machines"] is True
