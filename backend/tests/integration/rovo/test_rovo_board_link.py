from .test_rovo_mcp import SINCE, _call, _drifted


def test_il_riepilogo_del_drift_porta_il_link_della_board(stack):
    _drifted(stack)

    response = _call(stack, "get_drift_summary", since=SINCE)

    assert response.status_code == 200, response.text
    lines = response.json()["summary"].splitlines()
    board_lines = [line for line in lines if line.startswith("Helmuth board: ")]
    assert len(board_lines) == 1
    url = board_lines[0].removeprefix("Helmuth board: ")
    assert url.startswith("https://")
    assert "/jira/software/projects/" in url
    assert "/apps/" in url
    assert "?decision=" not in url
