from helmuth.services.source_links import LinkContext, source_url, with_url

CONTEXT = LinkContext(
    site_url="https://acme.atlassian.net/", repo_workspace="acme", repo_slug="shop"
)


def test_issue_jira_porta_alla_issue_del_sito():
    assert (
        source_url("jira:issue:HD3-23", "jira", CONTEXT)
        == "https://acme.atlassian.net/browse/HD3-23"
    )


def test_commit_bitbucket_porta_al_commit_del_repository():
    assert (
        source_url("bitbucket:commit:e4278eda81", "bitbucket", CONTEXT)
        == "https://bitbucket.org/acme/shop/commits/e4278eda81"
    )


def test_pull_request_bitbucket_porta_alla_pull_request():
    assert source_url("bitbucket:pr:7", "bitbucket", CONTEXT) == (
        "https://bitbucket.org/acme/shop/pull-requests/7"
    )


def test_pagina_confluence_con_e_senza_prefisso():
    expected = "https://acme.atlassian.net/wiki/pages/viewpage.action?pageId=98765"
    assert source_url("confluence:page:98765", "confluence", CONTEXT) == expected
    assert source_url("98765", "confluence", CONTEXT) == expected


def test_file_del_repository_della_spec():
    assert source_url("README.md", "repo_file", CONTEXT) == (
        "https://bitbucket.org/acme/shop/src/HEAD/README.md"
    )


def test_sito_senza_schema_prende_https():
    bare = LinkContext(site_url="acme.atlassian.net", repo_workspace=None, repo_slug=None)
    assert source_url("jira:issue:A-1", "jira", bare) == "https://acme.atlassian.net/browse/A-1"


def test_senza_contesto_nessun_link():
    empty = LinkContext(site_url=None, repo_workspace=None, repo_slug=None)
    assert source_url("bitbucket:commit:abc", "bitbucket", empty) is None
    assert source_url("confluence:page:1", "confluence", empty) is None


def test_with_url_non_sovrascrive_un_url_esistente():
    item = {"ref": "jira:issue:A-1", "source": "jira", "url": "https://other/x"}
    assert with_url(item, CONTEXT)["url"] == "https://other/x"
    assert with_url({"ref": "bitbucket:commit:abc", "source": "bitbucket"}, CONTEXT)["url"] == (
        "https://bitbucket.org/acme/shop/commits/abc"
    )
