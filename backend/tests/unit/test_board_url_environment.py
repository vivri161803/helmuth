from uuid import UUID

from helmuth.services.drift import _board_url

DECISION = UUID("9a8a8a8b-eab9-43fb-a8fd-d4fa9693c3b1")
APP = "5c0757b0-719c-4ec6-a5cb-ce59e4f7b53b"
ENVIRONMENT = "32d67464-268e-44c0-a70d-a932b3eed170"


def test_board_url_uses_only_environment_id_when_fit_has_ari() -> None:
    url = _board_url(
        "https://one-atlas-mpru.atlassian.net",
        "HD2",
        APP,
        f"ari:cloud:ecosystem::environment/{APP}/{ENVIRONMENT}",
        DECISION,
    )

    assert url == (
        "https://one-atlas-mpru.atlassian.net/jira/software/projects/HD2"
        f"/apps/{APP}/{ENVIRONMENT}?decision={DECISION}"
    )


def test_board_url_keeps_plain_environment_id() -> None:
    url = _board_url("https://site.example.net", "HD2", APP, ENVIRONMENT, DECISION)

    assert url == (
        f"https://site.example.net/jira/software/projects/HD2/apps/{APP}/{ENVIRONMENT}"
        f"?decision={DECISION}"
    )
