from helmuth.services.source_links import LinkContext, source_url, with_url

CONTEXT = LinkContext(
    site_url="https://acme.atlassian.net/", repo_workspace="acme", repo_slug="shop"
)


def test_jira_issue_links_to_site_issue():
    assert (
        source_url("jira:issue:HD3-23", "jira", CONTEXT)
        == "https://acme.atlassian.net/browse/HD3-23"
    )


def test_bitbucket_commit_links_to_repository_commit():
    assert (
        source_url("bitbucket:commit:e4278eda81", "bitbucket", CONTEXT)
        == "https://bitbucket.org/acme/shop/commits/e4278eda81"
    )


def test_bitbucket_pull_request_links_to_pull_request():
    assert source_url("bitbucket:pr:7", "bitbucket", CONTEXT) == (
        "https://bitbucket.org/acme/shop/pull-requests/7"
    )


def test_confluence_page_with_and_without_prefix():
    expected = "https://acme.atlassian.net/wiki/pages/viewpage.action?pageId=98765"
    assert source_url("confluence:page:98765", "confluence", CONTEXT) == expected
    assert source_url("98765", "confluence", CONTEXT) == expected


def test_spec_repository_file():
    assert source_url("README.md", "repo_file", CONTEXT) == (
        "https://bitbucket.org/acme/shop/src/HEAD/README.md"
    )


def test_site_without_scheme_gets_https():
    bare = LinkContext(site_url="acme.atlassian.net", repo_workspace=None, repo_slug=None)
    assert source_url("jira:issue:A-1", "jira", bare) == "https://acme.atlassian.net/browse/A-1"


def test_without_context_no_link():
    empty = LinkContext(site_url=None, repo_workspace=None, repo_slug=None)
    assert source_url("bitbucket:commit:abc", "bitbucket", empty) is None
    assert source_url("confluence:page:1", "confluence", empty) is None


def test_with_url_does_not_overwrite_existing_url():
    item = {"ref": "jira:issue:A-1", "source": "jira", "url": "https://other/x"}
    assert with_url(item, CONTEXT)["url"] == "https://other/x"
    assert with_url({"ref": "bitbucket:commit:abc", "source": "bitbucket"}, CONTEXT)["url"] == (
        "https://bitbucket.org/acme/shop/commits/abc"
    )
