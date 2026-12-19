from sqlalchemy import text

from .conftest import PROJECT_KEY


def test_T22_A1_load_demo_saves_spec_page_title(demo, scenario, pg):
    demo.run()
    rows = pg.rows("SELECT title FROM spec_documents WHERE kind = 'confluence'")
    assert [row["title"] for row in rows] == [scenario["spec"]["page"]["title"]]
    assert rows[0]["title"] == "Ledgerly — Technical Specification"


def test_T22_A1_board_returns_spec_title_of_confluence_document(demo, scenario):
    demo.run_all()
    summary = demo.board(PROJECT_KEY)["board"]
    assert summary["spec_title"] == scenario["spec"]["page"]["title"]


def test_T22_A1_spec_title_null_without_confluence_document(demo, pg):
    demo.run_all()
    with pg.engine.begin() as conn:
        conn.execute(text("DELETE FROM spec_documents WHERE kind = 'confluence'"))
    summary = demo.board(PROJECT_KEY)["board"]
    assert "spec_title" in summary
    assert summary["spec_title"] is None
