from helmuth.ingest.storage import find_block, insert_after_block, replace_block

PAGE = (
    "<h1>Data</h1><p>Intro.</p>"
    '<p>We use <a href="https://x.example">PostgreSQL</a> as the primary database.</p>'
    "<ul><li><p>Plain item about caching.</p></li></ul>"
)


def test_T13_il_blocco_con_link_e_segnalato_come_formattato():
    block = find_block(PAGE, "We use PostgreSQL as the primary database")

    assert block is not None
    assert block.tag == "p"
    assert block.has_markup is True
    assert block.text == "We use PostgreSQL as the primary database."


def test_T13_il_blocco_piu_interno_vince_e_senza_markup_non_e_segnalato():
    block = find_block(PAGE, "Plain item about caching")

    assert block is not None
    assert block.tag == "p"
    assert block.has_markup is False


def test_T13_la_sostituzione_tocca_solo_il_blocco_e_fa_l_escape():
    block = find_block(PAGE, "We use PostgreSQL as the primary database")
    assert block is not None

    updated = replace_block(PAGE, block, "MongoDB & co are the primary database.")

    assert "<p>MongoDB &amp; co are the primary database.</p>" in updated
    assert updated.startswith("<h1>Data</h1><p>Intro.</p>")
    assert updated.endswith("<ul><li><p>Plain item about caching.</p></li></ul>")


def test_T13_l_aggiunta_dopo_un_paragrafo_crea_un_nuovo_paragrafo():
    block = find_block(PAGE, "Intro")
    assert block is not None

    updated = insert_after_block(PAGE, block, "New decision.")

    assert "<p>Intro.</p><p>New decision.</p>" in updated
