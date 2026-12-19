import asyncio
import inspect

import pytest

from conftest import APP_ARI


def _rejected(header):
    from helmuth.auth import fit

    assert callable(fit.verify_fit)
    with pytest.raises(Exception) as info:
        _verify(header)
    assert not isinstance(info.value, (ImportError, AttributeError, TypeError, NameError))


def _verify(header):
    from helmuth.auth.fit import verify_fit

    result = verify_fit(header)
    if inspect.isawaitable(result):
        result = asyncio.run(result)
    return result


def test_T0_A2_fit_valido_accettato(fit_keys):
    token = fit_keys.make_token()
    ctx = _verify(f"Bearer {token}")
    assert ctx is not None


def test_T0_A2_fit_extracts_installation_cloud_id_and_api_base_url(fit_keys):
    token = fit_keys.make_token()
    ctx = _verify(f"Bearer {token}")
    dump = repr(vars(ctx)) if hasattr(ctx, "__dict__") else repr(ctx)
    assert "ari:cloud:ecosystem::installation/abc" in dump
    assert "cloud-id-1" in dump
    assert "https://api.atlassian.com/ex/jira/cloud-id-1" in dump
    assert "env-1" in dump


def test_T0_A2_fit_firma_errata_rifiutato(fit_keys):
    token = fit_keys.make_token(signer=fit_keys.other_private_key)
    _rejected(f"Bearer {token}")


def test_T0_A2_fit_issuer_errato_rifiutato(fit_keys):
    token = fit_keys.make_token(iss="altro/issuer")
    _rejected(f"Bearer {token}")


def test_T0_A2_fit_audience_errata_rifiutata(fit_keys):
    token = fit_keys.make_token(aud="ari:cloud:ecosystem::app/99999999-0000-0000-0000-000000000000")
    _rejected(f"Bearer {token}")


def test_T0_A2_fit_scaduto_rifiutato(fit_keys):
    token = fit_keys.make_token(exp_delta=-3600)
    _rejected(f"Bearer {token}")


def test_T0_A2_fit_header_missing_or_malformed_rejected(fit_keys):
    for header in ("", "Bearer", "Bearer non-un-jwt", None):
        _rejected(header)


def test_T0_A2_audience_is_forge_app_id(fit_keys):
    assert APP_ARI.startswith("ari:cloud:ecosystem::app/")
    token = fit_keys.make_token(aud=APP_ARI)
    assert _verify(f"Bearer {token}") is not None
