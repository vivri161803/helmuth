import importlib
import sys
from pathlib import Path

import pytest

EVAL_DIR = Path(__file__).resolve().parents[3] / "eval"
NAMES = ["TILE_ASSIGN_HIGH", "TILE_ASSIGN_LOW", "DEDUPE_THRESHOLD", "NEW_DECISION_THRESHOLD"]


@pytest.fixture(scope="module")
def tune():
    sys.path.insert(0, str(EVAL_DIR))
    try:
        return importlib.import_module("tune")
    finally:
        sys.path.remove(str(EVAL_DIR))


class FakeModels:
    def __init__(self, cost=0.01):
        self.calls = []
        self.cost = cost

    def __call__(self, question):
        self.calls.append(question)
        return f"answer:{question}", self.cost


def _grid():
    return {name: [0.5, 0.55, 0.6] for name in NAMES}


def _read_env(path):
    values = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            key, _, value = line.partition("=")
            values[key.strip()] = value.strip()
    return values


def test_T11_A1_each_distinct_question_asked_once(tune, tmp_path):
    models = FakeModels()
    questions = ["q1", "q2", "q1", "q3", "q2", "q1"]
    evaluations = []

    def evaluate(thresholds, answers):
        evaluations.append(thresholds)
        assert answers["q1"] == "answer:q1"
        return 0.5

    tune.tune(questions, models, evaluate, tmp_path / "thresholds.env", max_usd=10.0, grid=_grid())
    assert sorted(models.calls) == ["q1", "q2", "q3"]
    assert len(evaluations) == 3**4


def test_T11_A1_grid_does_not_call_models_again(tune, tmp_path):
    models = FakeModels()
    seen = []

    def evaluate(thresholds, answers):
        seen.append(len(models.calls))
        return 0.0

    tune.tune(["a", "b"], models, evaluate, tmp_path / "t.env", max_usd=10.0, grid=_grid())
    assert set(seen) == {2}


def test_T11_A1_produces_thresholds_file_with_best_score(tune, tmp_path):
    models = FakeModels()
    target = {
        "TILE_ASSIGN_HIGH": 0.6,
        "TILE_ASSIGN_LOW": 0.5,
        "DEDUPE_THRESHOLD": 0.55,
        "NEW_DECISION_THRESHOLD": 0.6,
    }

    def evaluate(thresholds, answers):
        return -sum(abs(thresholds[name] - target[name]) for name in NAMES)

    out = tmp_path / "results" / "thresholds.env"
    best = tune.tune(["q"], models, evaluate, out, max_usd=10.0, grid=_grid())
    assert out.is_file()
    written = _read_env(out)
    assert set(written) >= set(NAMES)
    for name in NAMES:
        assert float(written[name]) == pytest.approx(target[name])
        assert best[name] == pytest.approx(target[name])


def test_T11_A1_default_grid_has_0_05_steps(tune):
    grid = tune.default_grid()
    assert set(grid) == set(NAMES)
    for values in grid.values():
        steps = [round(b - a, 2) for a, b in zip(values, values[1:], strict=False)]
        assert steps
        assert set(steps) == {0.05}


def test_T11_A1_stops_when_spend_exceeds_limit(tune, tmp_path):
    models = FakeModels(cost=0.6)
    out = tmp_path / "thresholds.env"
    evaluated = []

    def evaluate(thresholds, answers):
        evaluated.append(thresholds)
        return 1.0

    with pytest.raises(tune.SpendLimitExceeded, match="max-usd"):
        tune.tune(["a", "b", "c", "d"], models, evaluate, out, max_usd=1.0, grid=_grid())
    assert len(models.calls) == 2
    assert evaluated == []
    assert not out.exists()


def test_T11_A1_spending_limit_is_a_runtime_error(tune):
    assert issubclass(tune.SpendLimitExceeded, RuntimeError)
