import importlib
import json
import os
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest

from helmuth.config import get_settings
from helmuth.domain.models import Evidence

EVAL_DIR = Path(__file__).resolve().parents[3] / "eval"


@pytest.fixture(scope="module")
def eval_modules():
    sys.path.insert(0, str(EVAL_DIR))
    try:
        return (
            importlib.import_module("metrics"),
            importlib.import_module("tune"),
            importlib.import_module("run_eval"),
        )
    finally:
        sys.path.remove(str(EVAL_DIR))


def test_budget_floor_alza_il_tetto_del_tenant_e_ripristina_l_ambiente(eval_modules, monkeypatch):
    _, tune, _ = eval_modules
    monkeypatch.setenv("TENANT_DAILY_BUDGET_USD", "3.0")
    monkeypatch.setenv("GLOBAL_DAILY_BUDGET_USD", "5.0")

    with tune.budget_floor(10.0):
        settings = get_settings()
        assert settings.tenant_daily_budget_usd >= 10.0
        assert settings.global_daily_budget_usd >= 10.0

    assert os.environ["TENANT_DAILY_BUDGET_USD"] == "3.0"
    assert os.environ["GLOBAL_DAILY_BUDGET_USD"] == "5.0"


def test_run_eval_accetta_max_usd_e_usa_lo_stesso_errore(eval_modules):
    _, tune, run_eval = eval_modules
    args = run_eval.parse_args(["--split", "test", "--max-usd", "4.5"])
    assert args.max_usd == pytest.approx(4.5)
    assert run_eval.SpendLimitExceeded is tune.SpendLimitExceeded


def test_drift_superseded_che_parte_da_challenges_conta_come_trovato(eval_modules):
    metrics, _, _ = eval_modules
    dec_id = uuid4()
    tr_id = uuid4()
    tile_a = uuid4()
    events = [
        {
            "id": tr_id,
            "type": "transition_proposed",
            "decision_id": dec_id,
            "actor": "system",
            "payload": {
                "transition_id": str(tr_id),
                "from_state": "confirmed",
                "to_state": "challenged",
                "relation": "challenges",
                "new_tile_id": None,
            },
        },
        {
            "id": uuid4(),
            "type": "evidence_added",
            "decision_id": dec_id,
            "actor": "system",
            "payload": {
                "transition_id": str(tr_id),
                "to_state": "superseded",
                "relation": "supersedes",
                "new_tile_id": None,
            },
        },
    ]
    planted = [{"id": "DR1", "decision": "D1", "label": "superseded", "split": "test"}]
    result = metrics.evaluate_drifts(events, [], {dec_id: "D1"}, {dec_id: tile_a}, planted, {})
    assert result["found"] == ["DR1"]
    assert metrics.false_drifts(result["produced"])["value"] == 0


def test_transition_noop_confermata_dal_sistema_non_e_un_falso_drift(eval_modules):
    metrics, _, _ = eval_modules
    dec_id = uuid4()
    tr_id = uuid4()
    events = [
        {
            "id": tr_id,
            "type": "transition_proposed",
            "decision_id": dec_id,
            "actor": "system",
            "payload": {
                "transition_id": str(tr_id),
                "from_state": "confirmed",
                "to_state": "confirmed",
                "relation": "challenges",
                "new_tile_id": None,
            },
        },
        {
            "id": uuid4(),
            "type": "transition_reviewed",
            "decision_id": dec_id,
            "actor": "system",
            "payload": {
                "transition_id": str(tr_id),
                "outcome": "confirmed",
            },
        },
    ]
    result = metrics.evaluate_drifts(events, [], {dec_id: "D1"}, {dec_id: uuid4()}, [], {})
    assert result["produced"] == []
    assert metrics.false_drifts(result["produced"])["value"] == 0


def test_tile_change_richiede_una_tile_nuova_diversa(eval_modules):
    metrics, _, _ = eval_modules
    dec_id = uuid4()
    tile_a = uuid4()
    tile_b = uuid4()
    planted = [{"id": "DR5", "decision": "D21", "label": "tile_change", "split": "test"}]

    tr_same = uuid4()
    events_same = [
        {
            "id": tr_same,
            "type": "transition_proposed",
            "decision_id": dec_id,
            "actor": "system",
            "payload": {
                "transition_id": str(tr_same),
                "from_state": "confirmed",
                "to_state": "superseded",
                "relation": "supersedes",
                "new_tile_id": str(tile_a),
            },
        }
    ]
    res_same = metrics.evaluate_drifts(
        events_same, [], {dec_id: "D21"}, {dec_id: tile_a}, planted, {}
    )
    assert res_same["found"] == []
    assert metrics.false_drifts(res_same["produced"])["value"] == 1

    tr_diff = uuid4()
    events_diff = [
        {
            "id": tr_diff,
            "type": "transition_proposed",
            "decision_id": dec_id,
            "actor": "system",
            "payload": {
                "transition_id": str(tr_diff),
                "from_state": "confirmed",
                "to_state": "superseded",
                "relation": "supersedes",
                "new_tile_id": str(tile_b),
            },
        },
        {
            "id": uuid4(),
            "type": "evidence_added",
            "decision_id": dec_id,
            "actor": "system",
            "payload": {
                "transition_id": str(tr_diff),
                "to_state": "superseded",
                "relation": "confirms",
                "new_tile_id": None,
            },
        },
    ]
    res_diff = metrics.evaluate_drifts(
        events_diff, [], {dec_id: "D21"}, {dec_id: tile_a}, planted, {}
    )
    assert res_diff["found"] == ["DR5"]
    assert metrics.false_drifts(res_diff["produced"])["value"] == 0


def test_assign_unmatched_splits_usa_chunk_o_proporzione(eval_modules):
    metrics, _, _ = eval_modules
    annotated = [
        {"id": "D1", "split": "tune"},
        {"id": "D2", "split": "tune"},
        {"id": "D3", "split": "test"},
    ]
    extracted = [
        {"id": "X1", "match": "D1", "chunk_id": "c_tune"},
        {"id": "FP1", "match": None, "chunk_id": "c_tune"},
        {"id": "FP2", "match": None, "chunk_id": "c_mixed"},
        {"id": "FP3", "match": None, "chunk_id": "c_mixed"},
        {"id": "FP4", "match": None, "chunk_id": "c_empty"},
    ]
    chunk_splits = {"c_tune": ["tune"], "c_mixed": ["tune", "test"]}
    assigned = metrics.assign_unmatched_splits(extracted, annotated, chunk_splits=chunk_splits)
    by_id = {item["id"]: item["split"] for item in assigned}
    assert by_id["X1"] == "tune"
    assert by_id["FP1"] == "tune"
    mixed_splits = [by_id["FP2"], by_id["FP3"], by_id["FP4"]]
    assert mixed_splits.count("tune") == 2
    assert mixed_splits.count("test") == 1


def test_simulate_board_transitions_aggrega_una_transizione_per_decisione(eval_modules):
    metrics, _, _ = eval_modules
    t0 = datetime(2026, 1, 10, tzinfo=UTC)
    ev_challenge = Evidence(
        source="jira",
        ref="jira:issue:DEMO-1",
        occurred_at=t0,
        nli="contradict",
        proposes_alternative=True,
        committed=False,
        confidence=0.8,
    )
    ev_supersede = Evidence(
        source="bitbucket",
        ref="bitbucket:pr:PR1",
        occurred_at=t0 + timedelta(days=2),
        nli="contradict",
        proposes_alternative=True,
        committed=True,
        confidence=0.9,
    )
    ev_restore = Evidence(
        source="jira",
        ref="jira:issue:DEMO-2",
        occurred_at=t0 + timedelta(days=3),
        nli="entail",
        committed=True,
        confidence=0.9,
    )
    transitions = metrics.simulate_board_transitions(
        [
            {0: {"evidence": ev_challenge, "new_tile_id": None}, 1: {"evidence": ev_challenge}},
            {0: {"evidence": ev_supersede, "new_tile_id": "Data model"}},
            {1: {"evidence": ev_restore}},
        ],
        initial_tiles={0: "Architecture", 1: "Architecture"},
    )
    assert len(transitions) == 1
    assert transitions[0]["decision_id"] == 0
    assert transitions[0]["to_state"] == "superseded"
    assert transitions[0]["new_tile_id"] == "Data model"


def test_report_include_precision_complessiva_e_soglie_usate(eval_modules, tmp_path):
    _, _, run_eval = eval_modules
    measured = {
        "annotated": [
            {"id": "D1", "split": "test"},
            {"id": "D2", "split": "tune"},
        ],
        "extracted": [
            {"id": "X1", "match": "D1", "split": "test"},
            {"id": "X2", "match": "D2", "split": "tune"},
            {"id": "X3", "match": None, "split": "tune"},
        ],
        "retrieval": {"k": 5, "cases": [{"expected": "D1", "ranked": ["D1"]}]},
        "relations": {
            "labels": ["supports", "challenges", "supersedes", "abandons", "unrelated", "unclear"],
            "pairs": [("supersedes", "supersedes")],
        },
        "drifts": {
            "planted": [{"id": "DR1", "split": "test"}],
            "found": ["DR1"],
            "produced": [{"id": "P1", "planted": "DR1"}],
        },
        "cost_usd": 0.8,
        "duration_s": 120.0,
        "events": 50,
        "thresholds": {
            "TILE_ASSIGN_HIGH": 0.55,
            "TILE_ASSIGN_LOW": 0.35,
            "DEDUPE_THRESHOLD": 0.9,
            "NEW_DECISION_THRESHOLD": 0.3,
        },
        "thresholds_source": "default",
    }
    report = run_eval.build_report(measured, split="test")
    assert report["extraction"]["precision"] == {"value": 1.0, "hits": 1, "total": 1}
    assert report["extraction"]["precision_all"] == {
        "value": pytest.approx(2 / 3),
        "hits": 2,
        "total": 3,
    }
    assert report["thresholds"]["TILE_ASSIGN_HIGH"] == 0.55
    assert report["thresholds_source"] == "default"

    run_eval.write_report(report, tmp_path)
    data = json.loads((tmp_path / "report.json").read_text(encoding="utf-8"))
    assert data["thresholds_source"] == "default"
    markdown = (tmp_path / "report.md").read_text(encoding="utf-8")
    assert "2/3" in markdown
    assert "TILE_ASSIGN_HIGH=0.55" in markdown
    assert "default" in markdown
    assert "non raggiunto" not in markdown
