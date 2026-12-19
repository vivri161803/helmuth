from helmuth.ingest.storage import find_block, insert_after_block, replace_block

PAGE = (
    "<h1>Data</h1><p>Intro.</p>"
    '<p>We use <a href="https://x.example">PostgreSQL</a> as the primary database.</p>'
    "<ul><li><p>Plain item about caching.</p></li></ul>"
)


def test_T13_block_with_link_is_flagged_as_formatted():
    block = find_block(PAGE, "We use PostgreSQL as the primary database")

    assert block is not None
    assert block.tag == "p"
    assert block.has_markup is True
    assert block.text == "We use PostgreSQL as the primary database."


def test_T13_innermost_block_wins_and_without_markup_is_not_flagged():
    block = find_block(PAGE, "Plain item about caching")

    assert block is not None
    assert block.tag == "p"
    assert block.has_markup is False


def test_T13_replacement_touches_only_the_block_and_escapes():
    block = find_block(PAGE, "We use PostgreSQL as the primary database")
    assert block is not None

    updated = replace_block(PAGE, block, "MongoDB & co are the primary database.")

    assert "<p>MongoDB &amp; co are the primary database.</p>" in updated
    assert updated.startswith("<h1>Data</h1><p>Intro.</p>")
    assert updated.endswith("<ul><li><p>Plain item about caching.</p></li></ul>")


def test_T13_insertion_after_paragraph_creates_new_paragraph():
    block = find_block(PAGE, "Intro")
    assert block is not None

    updated = insert_after_block(PAGE, block, "New decision.")

    assert "<p>Intro.</p><p>New decision.</p>" in updated
