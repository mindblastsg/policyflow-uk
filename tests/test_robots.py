from pathlib import Path

from policyflow.collectors.robots import RobotsPolicy


FIXTURE = Path(__file__).parent / "fixtures" / "fca_robots.txt"
USER_AGENT = "PolicyFlow-UK/0.1 (+https://github.com/mindblastsg/policyflow-uk)"


def _policy(body: str | None = None, user_agent: str = USER_AGENT) -> RobotsPolicy:
    text = FIXTURE.read_text(encoding="utf-8") if body is None else body
    return RobotsPolicy.parse(text, user_agent)


def test_fca_robots_disallow_query_strings_and_allow_the_publications_index() -> None:
    policy = _policy()

    assert policy.allowed("https://www.fca.org.uk/publications")
    assert policy.allowed("https://www.fca.org.uk/publications/consultation-papers/cp26-1")
    assert not policy.allowed("https://www.fca.org.uk/publications?page=2")
    assert not policy.allowed("https://www.fca.org.uk/search?q=advice")
    assert not policy.allowed("https://www.fca.org.uk/search/")
    assert policy.allowed("https://www.fca.org.uk/core/misc/dialog.css?v=1")
    assert policy.refusal_reason("https://www.fca.org.uk/publications?page=2") is not None


def test_equal_length_allow_beats_disallow() -> None:
    body = "User-agent: *\nDisallow: /publications\nAllow: /publications\n"
    policy = _policy(body)

    assert policy.allowed("https://www.fca.org.uk/publications")
    assert policy.allowed("https://www.fca.org.uk/publications/extra")


def test_specific_user_agent_group_overrides_wildcard() -> None:
    body = (
        "User-agent: *\n"
        "Disallow: /publications\n"
        "\n"
        "User-agent: PolicyFlow-UK\n"
        "Allow: /publications\n"
        "Disallow: /secret\n"
    )
    policy = _policy(body)

    assert policy.allowed("https://www.fca.org.uk/publications")
    assert not policy.allowed("https://www.fca.org.uk/secret")


def test_crawl_delay_is_read_from_the_matching_group() -> None:
    body = "User-agent: *\nCrawl-delay: 5\nDisallow: /*?\n"
    policy = _policy(body)

    assert policy.crawl_delay == 5.0
