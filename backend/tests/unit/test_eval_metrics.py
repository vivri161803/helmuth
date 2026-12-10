import importlib
import sys
from pathlib import Path

import pytest

EVAL_DIR = Path(__file__).resolve().parents[3] / "eval"


@pytest.fixture(scope="module")
def metrics():
    sys.path.insert(0, str(EVAL_DIR))
    try:
        return importlib.import_module("metrics")
    finally:
        sys.path.remove(str(EVAL_DIR))


def _decisions():
    return [
        {"id": "D1", "split": "test"},
        {"id": "D2", "split": "test"},
        {"id": "D3", "split": "test"},
        {"id": "D4", "split": "test"},
        {"id": "D5", "split": "tune"},
        {"id": "D6", "split": "tune"},
    ]


def test_T11_A2_extraction_precision_recall_con_conteggi(metrics):
    extracted = [
        {"id": "X1", "match": "D1", "split": "test"},
        {"id": "X2", "match": "D2", "split": "test"},
        {"id": "X3", "match": "D3", "split": "test"},
        {"id": "X4", "match": None, "split": "test"},
        {"id": "X5", "match": "D5", "split": "tune"},
    ]
    result = metrics.extraction_metrics(extracted, _decisions(), split="test")
    assert result["precision"] == {"value": 0.75, "hits": 3, "total": 4}
    assert result["recall"] == {"value": 0.75, "hits": 3, "total": 4}


def test_T11_A2_extraction_recall_non_conta_due_volte_la_stessa_decisione(metrics):
    extracted = [
        {"id": "X1", "match": "D1", "split": "test"},
        {"id": "X2", "match": "D1", "split": "test"},
    ]
    result = metrics.extraction_metrics(extracted, _decisions(), split="test")
    assert result["recall"] == {"value": 0.25, "hits": 1, "total": 4}
    assert result["precision"] == {"value": 1.0, "hits": 2, "total": 2}


def test_T11_A2_recall_at_k_con_conteggi(metrics):
    cases = [
        {"expected": "D1", "ranked": ["D1", "D2", "D3"]},
        {"expected": "D2", "ranked": ["D3", "D4", "D2"]},
        {"expected": "D3", "ranked": ["D1", "D2", "D4"]},
        {"expected": "D4", "ranked": ["D4"]},
    ]
    at_two = metrics.recall_at_k(cases, k=2)
    assert at_two == {"value": 0.5, "hits": 2, "total": 4}
    at_three = metrics.recall_at_k(cases, k=3)
    assert at_three == {"value": 0.75, "hits": 3, "total": 4}


def test_T11_A2_matrice_di_confusione_delle_relazioni(metrics):
    labels = ["supports", "challenges", "supersedes", "abandons", "unrelated", "unclear"]
    pairs = [
        ("supersedes", "supersedes"),
        ("supersedes", "challenges"),
        ("challenges", "challenges"),
        ("unrelated", "unrelated"),
        ("abandons", "unrelated"),
    ]
    result = metrics.confusion_matrix(pairs, labels)
    assert result["labels"] == labels
    matrix = result["matrix"]
    assert matrix["supersedes"]["supersedes"] == 1
    assert matrix["supersedes"]["challenges"] == 1
    assert matrix["challenges"]["challenges"] == 1
    assert matrix["abandons"]["unrelated"] == 1
    assert matrix["unrelated"]["unrelated"] == 1
    assert sum(sum(row.values()) for row in matrix.values()) == 5
    assert result["accuracy"] == {"value": 0.6, "hits": 3, "total": 5}


def test_T11_A2_recall_dei_drift_solo_sulla_parte_di_misura(metrics):
    planted = [
        {"id": "DR1", "split": "tune"},
        {"id": "DR2", "split": "test"},
        {"id": "DR3", "split": "test"},
        {"id": "DR4", "split": "test"},
    ]
    result = metrics.drift_recall(planted, found_ids={"DR1", "DR2", "DR4"}, split="test")
    assert result == {"value": pytest.approx(2 / 3), "hits": 2, "total": 3}


def test_T11_A2_falsi_drift_su_tutto_lo_scenario(metrics):
    produced = [
        {"id": "P1", "planted": "DR1"},
        {"id": "P2", "planted": None},
        {"id": "P3", "planted": "DR3"},
        {"id": "P4", "planted": None},
    ]
    result = metrics.false_drifts(produced)
    assert result["value"] == 2
    assert result["total"] == 4


def test_T11_A3_obiettivi_raggiunti(metrics):
    values = {
        "extraction_recall": 0.8,
        "extraction_precision": 0.7,
        "drift_recall": 0.7,
        "false_drifts": 3,
        "cost_usd": 1.99,
        "duration_s": 599.0,
    }
    goals = metrics.check_goals(values)
    assert set(goals) == set(values)
    assert all(goal["reached"] is True for goal in goals.values())


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("extraction_recall", 0.79),
        ("extraction_precision", 0.69),
        ("drift_recall", 0.69),
        ("false_drifts", 4),
        ("cost_usd", 2.0),
        ("duration_s", 600.0),
    ],
)
def test_T11_A3_segnala_non_raggiunto_il_valore_sotto_soglia(metrics, name, value):
    values = {
        "extraction_recall": 0.9,
        "extraction_precision": 0.9,
        "drift_recall": 0.9,
        "false_drifts": 0,
        "cost_usd": 0.5,
        "duration_s": 60.0,
    }
    values[name] = value
    goals = metrics.check_goals(values)
    assert goals[name]["reached"] is False
    assert goals[name]["status"] == "non raggiunto"
    others = [goal for key, goal in goals.items() if key != name]
    assert all(goal["reached"] is True for goal in others)
