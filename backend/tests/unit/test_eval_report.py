import importlib
import json
import sys
from pathlib import Path

import pytest

EVAL_DIR = Path(__file__).resolve().parents[3] / "eval"
LABELS = ["supports", "challenges", "supersedes", "abandons", "unrelated", "unclear"]


@pytest.fixture(scope="module")
def run_eval():
    sys.path.insert(0, str(EVAL_DIR))
    try:
        return importlib.import_module("run_eval")
    finally:
        sys.path.remove(str(EVAL_DIR))


def _measured(cost=1.2, duration=240.0, false_drifts=1):
    annotated = [{"id": f"D{i}", "split": "test"} for i in range(1, 5)]
    annotated += [{"id": "D9", "split": "tune"}]
    extracted = [
        {"id": "X1", "match": "D1", "split": "test"},
        {"id": "X2", "match": "D2", "split": "test"},
        {"id": "X3", "match": "D3", "split": "test"},
        {"id": "X4", "match": "D4", "split": "test"},
        {"id": "X5", "match": None, "split": "test"},
    ]
    produced = [{"id": "P1", "planted": "DR1"}, {"id": "P2", "planted": "DR2"}]
    produced += [{"id": f"F{i}", "planted": None} for i in range(false_drifts)]
    return {
        "annotated": annotated,
        "extracted": extracted,
        "retrieval": {
            "k": 5,
            "cases": [
                {"expected": "D1", "ranked": ["D1"]},
                {"expected": "D2", "ranked": ["D3", "D4"]},
            ],
        },
        "relations": {
            "labels": LABELS,
            "pairs": [("supersedes", "supersedes"), ("abandons", "challenges")],
        },
        "drifts": {
            "planted": [
                {"id": "DR1", "split": "test"},
                {"id": "DR2", "split": "test"},
                {"id": "DR3", "split": "tune"},
            ],
            "found": ["DR1", "DR2", "DR3"],
            "produced": produced,
        },
        "cost_usd": cost,
        "duration_s": duration,
        "events": 80,
    }


def _counted(node):
    return isinstance(node, dict) and {"value", "hits", "total"} <= set(node)


def test_T11_A2_il_report_contiene_tutte_le_metriche_con_i_conteggi(run_eval):
    report = run_eval.build_report(_measured(), split="test")
    assert report["split"] == "test"
    assert report["extraction"]["precision"] == {"value": 0.8, "hits": 4, "total": 5}
    assert report["extraction"]["recall"] == {"value": 1.0, "hits": 4, "total": 4}
    assert report["retrieval"]["k"] == 5
    assert report["retrieval"]["recall_at_k"] == {"value": 0.5, "hits": 1, "total": 2}
    assert _counted(report["relations"]["accuracy"])
    matrix = report["relations"]["matrix"]
    assert matrix["supersedes"]["supersedes"] == 1
    assert matrix["abandons"]["challenges"] == 1
    assert report["drifts"]["recall"] == {"value": 1.0, "hits": 2, "total": 2}
    assert report["drifts"]["false_drifts"]["value"] == 1
    assert report["drifts"]["false_drifts"]["total"] == 3
    assert report["cost_usd"]["value"] == pytest.approx(1.2)
    assert report["cost_usd"]["events"] == 80
    assert report["duration"]["seconds"] == pytest.approx(240.0)
    assert report["duration"]["events"] == 80


def test_T11_A2_write_report_scrive_json_e_markdown(run_eval, tmp_path):
    report = run_eval.build_report(_measured(), split="test")
    out_dir = tmp_path / "results"
    run_eval.write_report(report, out_dir)
    data = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
    assert data["extraction"]["precision"]["hits"] == 4
    assert data["drifts"]["recall"]["total"] == 2
    markdown = (out_dir / "report.md").read_text(encoding="utf-8")
    for fragment in ("4/5", "4/4", "1/2", "2/2"):
        assert fragment in markdown


def test_T11_A2_run_eval_accetta_split_test(run_eval):
    args = run_eval.parse_args(["--split", "test"])
    assert args.split == "test"


def test_T11_A3_il_report_segnala_i_valori_sotto_soglia(run_eval, tmp_path):
    measured = _measured(cost=2.5, duration=700.0, false_drifts=5)
    report = run_eval.build_report(measured, split="test")
    goals = report["goals"]
    assert goals["cost_usd"]["reached"] is False
    assert goals["duration_s"]["reached"] is False
    assert goals["false_drifts"]["reached"] is False
    assert goals["extraction_recall"]["reached"] is True
    assert goals["extraction_precision"]["reached"] is True
    assert goals["drift_recall"]["reached"] is True
    run_eval.write_report(report, tmp_path)
    markdown = (tmp_path / "report.md").read_text(encoding="utf-8")
    assert markdown.count("non raggiunto") == 3


def test_T11_A3_il_report_non_segnala_nulla_se_tutto_e_raggiunto(run_eval, tmp_path):
    report = run_eval.build_report(_measured(), split="test")
    assert all(goal["reached"] for goal in report["goals"].values())
    run_eval.write_report(report, tmp_path)
    markdown = (tmp_path / "report.md").read_text(encoding="utf-8")
    assert "non raggiunto" not in markdown
