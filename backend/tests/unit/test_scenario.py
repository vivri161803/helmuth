import datetime as dt
import re
from collections import Counter
from pathlib import Path

import pytest
import yaml

import helmuth
from helmuth.domain.default_tiles import DEFAULT_TILES

SCENARIO_PATH = Path(helmuth.__file__).parent / "demo" / "scenario.yaml"
TILE_TITLES = {tile.title for tile in DEFAULT_TILES}
LABELS = {"challenged", "superseded", "abandoned", "new", "tile_change"}
STATUSES = {"todo", "in_progress", "done", "wont_do"}
PR_STATES = {"open", "merged", "declined"}
PLACEHOLDER = re.compile(r"\{\{([^{}]+)\}\}")


@pytest.fixture(scope="module")
def scenario():
    assert SCENARIO_PATH.is_file()
    data = yaml.safe_load(SCENARIO_PATH.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    for key in ("spec", "decisions", "issues", "pages", "pull_requests", "drifts", "noise"):
        assert key in data
    return data


def _dt(value):
    if isinstance(value, dt.datetime):
        parsed = value
    elif isinstance(value, dt.date):
        parsed = dt.datetime(value.year, value.month, value.day)
    else:
        assert isinstance(value, str)
        parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt.timezone.utc)
    return parsed


def _norm(text):
    return " ".join(str(text).split()).casefold()


def _strings(node):
    if isinstance(node, str):
        yield node
    elif isinstance(node, dict):
        for value in node.values():
            yield from _strings(value)
    elif isinstance(node, (list, tuple)):
        for value in node:
            yield from _strings(value)


def _events(s):
    events = {}
    for issue in s["issues"]:
        key = issue["key"]
        events[f"issue:{key}"] = issue["created_at"]
        for n, change in enumerate(issue.get("status_changes", []), start=1):
            events[f"status:{key}:{n}"] = change["at"]
        for comment in issue.get("comments", []):
            events[f"comment:{key}:{comment['id']}"] = comment["at"]
    for page in s["pages"]:
        for n, version in enumerate(page["versions"], start=1):
            events[f"page:{page['id']}:v{n}"] = version["at"]
    for pr in s["pull_requests"]:
        events[f"pr:{pr['id']}"] = pr["created_at"]
        for comment in pr.get("comments", []):
            events[f"pr_comment:{pr['id']}:{comment['id']}"] = comment["at"]
        for commit in pr.get("commits", []):
            events[f"commit:{commit['hash']}"] = commit["at"]
    return {ref: _dt(at) for ref, at in events.items()}


def _spec_text(s):
    return _norm(s["spec"]["page"]["body"]) + " " + _norm(s["spec"]["readme"]["body"])


def test_T5_A1_citazioni_presenti_nel_testo_della_spec(scenario):
    text = _spec_text(scenario)
    assert scenario["decisions"]
    for decision in scenario["decisions"]:
        assert isinstance(decision["quote"], str) and decision["quote"].strip()
        assert _norm(decision["quote"]) in text, decision["id"]


def test_T5_A1_decisioni_con_id_unici_enunciato_e_tile_valida(scenario):
    ids = [d["id"] for d in scenario["decisions"]]
    assert len(ids) == len(set(ids))
    for decision in scenario["decisions"]:
        assert decision["statement"].strip()
        assert decision["tile"] in TILE_TITLES | {"other"}, decision["id"]
        assert decision["split"] in {"tune", "test"}


def test_T5_A1_eventi_con_id_unici_e_riferimenti_ben_formati(scenario):
    keys = [i["key"] for i in scenario["issues"]]
    assert len(keys) == len(set(keys))
    assert all(re.fullmatch(r"I\d+", k) for k in keys)
    page_ids = [p["id"] for p in scenario["pages"]]
    assert len(page_ids) == len(set(page_ids))
    pr_ids = [p["id"] for p in scenario["pull_requests"]]
    assert len(pr_ids) == len(set(pr_ids))
    hashes = [c["hash"] for p in scenario["pull_requests"] for c in p["commits"]]
    assert len(hashes) == len(set(hashes))
    for issue in scenario["issues"]:
        ids = [c["id"] for c in issue.get("comments", [])]
        assert len(ids) == len(set(ids))
    for pr in scenario["pull_requests"]:
        ids = [c["id"] for c in pr.get("comments", [])]
        assert len(ids) == len(set(ids))


def test_T5_A1_ogni_drift_rimanda_a_eventi_esistenti(scenario):
    events = _events(scenario)
    decisions = {d["id"] for d in scenario["decisions"]}
    assert scenario["drifts"]
    for drift in scenario["drifts"]:
        assert drift["evidence"], drift["id"]
        for ref in drift["evidence"]:
            assert ref in events, (drift["id"], ref)
        assert drift["label"] in LABELS
        assert drift["split"] in {"tune", "test"}
        if drift["label"] == "new":
            assert drift["decision"] is None
        else:
            assert drift["decision"] in decisions, drift["id"]


def test_T5_A1_drift_con_id_unici_e_decisione_nuova_con_enunciato_e_tile(scenario):
    ids = [d["id"] for d in scenario["drifts"]]
    assert len(ids) == len(set(ids))
    decisions = {d["id"]: d for d in scenario["decisions"]}
    for drift in scenario["drifts"]:
        if drift["label"] in {"new", "tile_change"}:
            assert drift["statement"].strip()
            assert drift["tile"] in TILE_TITLES | {"other"}
        if drift["label"] == "tile_change":
            assert drift["tile"] != decisions[drift["decision"]]["tile"]
        if drift["decision"] is not None:
            assert drift["split"] == decisions[drift["decision"]]["split"]


def test_T5_A1_rumore_rimanda_a_eventi_esistenti_e_non_prova_drift(scenario):
    events = _events(scenario)
    noise = scenario["noise"]
    assert len(noise) == len(set(noise))
    for ref in noise:
        assert ref in events, ref
    evidence = {ref for d in scenario["drifts"] for ref in d["evidence"]}
    assert not (set(noise) & evidence)


def test_T5_A1_ogni_segnaposto_corrisponde_a_una_issue(scenario):
    keys = {i["key"] for i in scenario["issues"]}
    found = set()
    for text in _strings(scenario):
        found.update(m.strip() for m in PLACEHOLDER.findall(text))
    assert found
    assert found <= keys, found - keys


def test_T5_A1_ogni_pr_cita_una_issue_nel_titolo_con_segnaposto(scenario):
    keys = {i["key"] for i in scenario["issues"]}
    for pr in scenario["pull_requests"]:
        cited = {m.strip() for m in PLACEHOLDER.findall(pr["title"])}
        assert cited and cited <= keys, pr["id"]


def test_T5_A1_pagine_di_lavoro_collegate_a_issue_esistenti(scenario):
    keys = {i["key"] for i in scenario["issues"]}
    for page in scenario["pages"]:
        assert page["issue"] in keys
        assert page["title"].strip()


def test_T5_A2_quantita_negli_intervalli_del_piano(scenario):
    assert 25 <= len(scenario["decisions"]) <= 35
    assert 30 <= len(scenario["issues"]) <= 40
    assert 3 <= len(scenario["pages"]) <= 5
    assert 10 <= len(scenario["pull_requests"]) <= 15
    assert 10 <= len(scenario["drifts"]) <= 15


def test_T5_A2_ogni_issue_ha_commenti_e_cambi_di_stato_validi(scenario):
    assert sum(len(i.get("comments", [])) for i in scenario["issues"]) >= len(scenario["issues"])
    assert all(i.get("status_changes") for i in scenario["issues"])
    for issue in scenario["issues"]:
        for change in issue["status_changes"]:
            assert change["status"] in STATUSES
        for comment in issue.get("comments", []):
            assert comment["body"].strip()


def test_T5_A2_pagine_con_due_o_tre_versioni(scenario):
    for page in scenario["pages"]:
        assert 2 <= len(page["versions"]) <= 3
        for version in page["versions"]:
            assert version["body"].strip()


def test_T5_A2_pr_con_commit_diff_e_stato(scenario):
    for pr in scenario["pull_requests"]:
        assert pr["state"] in PR_STATES
        assert pr["description"].strip()
        assert pr["commits"]
        for commit in pr["commits"]:
            assert commit["hash"] and commit["message"].strip()
        assert pr["diffs"]
        assert all(isinstance(d, str) and d.strip() for d in pr["diffs"])


def test_T5_A2_ogni_tipo_di_drift_in_taratura_e_in_misura(scenario):
    seen = {(d["label"], d["split"]) for d in scenario["drifts"]}
    for label in LABELS:
        for split in ("tune", "test"):
            assert (label, split) in seen, (label, split)


def test_T5_A2_divisione_due_terzi_taratura_un_terzo_misura(scenario):
    for items in (scenario["drifts"], scenario["decisions"]):
        counts = Counter(i["split"] for i in items)
        assert set(counts) == {"tune", "test"}
        share = counts["tune"] / len(items)
        assert 0.55 <= share <= 0.75, counts


def test_T5_A2_almeno_un_drift_si_prova_solo_con_una_pagina_di_lavoro(scenario):
    assert any(
        d["evidence"] and all(ref.startswith("page:") for ref in d["evidence"])
        for d in scenario["drifts"]
    )


def test_T5_A2_rumore_circa_il_30_percento_degli_eventi(scenario):
    total = len(_events(scenario))
    ratio = len(scenario["noise"]) / total
    assert 0.25 <= ratio <= 0.35, ratio


def test_T5_A3_tutti_gli_eventi_nelle_otto_settimane_dopo_la_spec(scenario):
    start = _dt(scenario["spec"]["page"]["date"])
    end = start + dt.timedelta(weeks=8)
    for ref, at in _events(scenario).items():
        assert start < at <= end, ref


def test_T5_A3_eventi_distribuiti_su_tutte_le_otto_settimane(scenario):
    start = _dt(scenario["spec"]["page"]["date"])
    weeks = {int((at - start) / dt.timedelta(weeks=1)) for at in _events(scenario).values()}
    assert set(range(8)) <= weeks


def test_T5_A3_ordine_della_storia_issue_e_pagine(scenario):
    for issue in scenario["issues"]:
        created = _dt(issue["created_at"])
        changes = [_dt(c["at"]) for c in issue["status_changes"]]
        assert changes == sorted(changes), issue["key"]
        assert all(created <= c for c in changes), issue["key"]
        assert all(created <= _dt(c["at"]) for c in issue.get("comments", [])), issue["key"]
    for page in scenario["pages"]:
        versions = [_dt(v["at"]) for v in page["versions"]]
        assert versions == sorted(versions) and len(set(versions)) == len(versions), page["id"]


def test_T5_A3_ordine_della_storia_pull_request(scenario):
    for pr in scenario["pull_requests"]:
        created = _dt(pr["created_at"])
        commits = [_dt(c["at"]) for c in pr["commits"]]
        assert commits == sorted(commits), pr["id"]
        assert all(created <= _dt(c["at"]) for c in pr.get("comments", [])), pr["id"]


def test_T5_A3_la_pagina_di_lavoro_non_precede_la_issue_collegata(scenario):
    created = {i["key"]: _dt(i["created_at"]) for i in scenario["issues"]}
    for page in scenario["pages"]:
        assert _dt(page["versions"][0]["at"]) >= created[page["issue"]], page["id"]


def test_T5_A3_il_readme_ha_una_data_non_dopo_la_spec(scenario):
    assert _dt(scenario["spec"]["readme"]["date"]) <= _dt(scenario["spec"]["page"]["date"])


def test_T5_A3_le_prove_di_un_drift_sono_dopo_la_spec(scenario):
    events = _events(scenario)
    start = _dt(scenario["spec"]["page"]["date"])
    for drift in scenario["drifts"]:
        assert all(events[ref] > start for ref in drift["evidence"]), drift["id"]
