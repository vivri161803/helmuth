import pytest

from helmuth.ingest.bitbucket import UnsafePath, safe_path


def test_percorso_normale_resta_uguale():
    assert safe_path("src/payments/charge.py") == "src/payments/charge.py"


def test_barre_iniziali_e_finali_e_segmenti_vuoti_tolti():
    assert safe_path("/src//payments/") == "src/payments"


def test_caratteri_speciali_codificati_per_segmento():
    assert safe_path("docs/a b%2Fc.md") == "docs/a%20b%252Fc.md"


@pytest.mark.parametrize(
    "path",
    ["..", "src/../secrets", "./src", "src/x?y=1", "src/x#frag", "src\\x", "src/\x00"],
)
def test_segmenti_pericolosi_rifiutati(path):
    with pytest.raises(UnsafePath):
        safe_path(path)
