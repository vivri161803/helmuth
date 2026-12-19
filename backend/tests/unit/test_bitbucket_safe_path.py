import pytest

from helmuth.ingest.bitbucket import UnsafePath, safe_path


def test_normal_path_stays_the_same():
    assert safe_path("src/payments/charge.py") == "src/payments/charge.py"


def test_leading_trailing_slashes_and_empty_segments_removed():
    assert safe_path("/src//payments/") == "src/payments"


def test_special_characters_encoded_per_segment():
    assert safe_path("docs/a b%2Fc.md") == "docs/a%20b%252Fc.md"


@pytest.mark.parametrize(
    "path",
    ["..", "src/../secrets", "./src", "src/x?y=1", "src/x#frag", "src\\x", "src/\x00"],
)
def test_segmenti_pericolosi_rifiutati(path):
    with pytest.raises(UnsafePath):
        safe_path(path)
