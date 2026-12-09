from datetime import UTC, datetime
from pathlib import Path

import pytest
import requests

from policyflow.collectors.fca import (
    FCA_PUBLICATIONS_URL,
    FCA_ROBOTS_URL,
    USER_AGENT,
    FcaLiveFetchDisabled,
    collect_publications,
    parse_publication_index,
)
from policyflow.collectors.robots import RobotsDisallowed


FIXTURE = Path(__file__).parent / "fixtures" / "fca_publications.html"
ROBOTS = Path(__file__).parent / "fixtures" / "fca_robots.txt"


class _Response:
    def __init__(
        self,
        text: str = "",
        status_code: int = 200,
        headers: dict[str, str] | None = None,
    ) -> None:
        self.text = text
        self.status_code = status_code
        self.headers = headers or {}

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code}")


class _Clock:
    def __init__(self) -> None:
        self.now = 100.0
        self.sleeps: list[float] = []

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


class _Session:
    def __init__(self, responses: dict[str, _Response]) -> None:
        self.responses = responses
        self.calls: list[tuple[str, dict[str, str]]] = []

    def get(
        self,
        url: str,
        *,
        headers: dict[str, str],
        timeout: float,
        allow_redirects: bool,
    ) -> _Response:
        del timeout, allow_redirects
        self.calls.append((url, headers))
        if url not in self.responses:
            raise AssertionError(f"unexpected GET {url}")
        return self.responses[url]


def test_parse_publication_index_extracts_unique_publication_links() -> None:
    html = FIXTURE.read_text(encoding="utf-8")
    observed_at = datetime(2026, 8, 14, 12, 0, tzinfo=UTC)

    items = parse_publication_index(html, observed_at=observed_at)

    assert len(items) == 2
    assert {item.title for item in items} == {
        "Example consultation paper",
        "Example policy statement",
    }
    assert all(item.source_id == "fca_publications" for item in items)
    assert all(item.observed_at == observed_at for item in items)
    assert all(item.content_hash for item in items)


def test_collect_publications_checks_robots_and_waits_between_requests() -> None:
    session = _Session(
        {
            FCA_ROBOTS_URL: _Response(ROBOTS.read_text(encoding="utf-8")),
            FCA_PUBLICATIONS_URL: _Response(FIXTURE.read_text(encoding="utf-8")),
        }
    )
    clock = _Clock()

    items = collect_publications(session=session, sleeper=clock.sleep, clock=clock)

    assert [url for url, _headers in session.calls] == [FCA_ROBOTS_URL, FCA_PUBLICATIONS_URL]
    assert all(headers["User-Agent"] == USER_AGENT for _url, headers in session.calls)
    assert clock.sleeps == [1.0]
    assert {item.title for item in items} == {
        "Example consultation paper",
        "Example policy statement",
    }


def test_collect_publications_honours_crawl_delay_when_it_is_longer() -> None:
    robots = "User-agent: *\nCrawl-delay: 5\nDisallow: /*?\n"
    session = _Session(
        {
            FCA_ROBOTS_URL: _Response(robots),
            FCA_PUBLICATIONS_URL: _Response(FIXTURE.read_text(encoding="utf-8")),
        }
    )
    clock = _Clock()

    collect_publications(session=session, sleeper=clock.sleep, clock=clock)

    assert clock.sleeps == [5.0]


def test_query_string_url_is_refused_before_any_request() -> None:
    session = _Session({FCA_ROBOTS_URL: _Response(ROBOTS.read_text(encoding="utf-8"))})

    with pytest.raises(RobotsDisallowed):
        collect_publications(
            session=session,
            publications_url="https://www.fca.org.uk/publications?page=2",
        )

    assert session.calls == []


def test_robots_disallow_stops_the_collector_before_the_page_request() -> None:
    session = _Session({FCA_ROBOTS_URL: _Response(ROBOTS.read_text(encoding="utf-8"))})

    with pytest.raises(RobotsDisallowed):
        collect_publications(
            session=session,
            publications_url="https://www.fca.org.uk/search/",
        )

    assert [url for url, _headers in session.calls] == [FCA_ROBOTS_URL]


def test_redirect_to_a_query_string_is_not_followed() -> None:
    session = _Session(
        {
            FCA_ROBOTS_URL: _Response(ROBOTS.read_text(encoding="utf-8")),
            FCA_PUBLICATIONS_URL: _Response(
                status_code=302,
                headers={"Location": "https://www.fca.org.uk/publications?from=legacy"},
            ),
        }
    )

    with pytest.raises(RobotsDisallowed):
        collect_publications(session=session, sleeper=lambda _seconds: None, clock=lambda: 0.0)

    assert [url for url, _headers in session.calls] == [FCA_ROBOTS_URL, FCA_PUBLICATIONS_URL]


def test_robots_failure_does_not_fetch_the_publications_index() -> None:
    session = _Session({FCA_ROBOTS_URL: _Response("unavailable", status_code=503)})

    with pytest.raises(requests.HTTPError):
        collect_publications(session=session)

    assert [url for url, _headers in session.calls] == [FCA_ROBOTS_URL]


def test_live_fetch_is_refused_unless_permission_is_explicit(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail_get(self: object, *args: object, **kwargs: object) -> None:
        raise AssertionError("requests.Session.get was called")

    monkeypatch.setattr(requests.Session, "get", fail_get)

    with pytest.raises(FcaLiveFetchDisabled) as refused:
        collect_publications()
    assert "Clause 4.8" in str(refused.value)

    with pytest.raises(FcaLiveFetchDisabled):
        collect_publications(session=requests.Session())


def test_off_host_url_is_refused_before_any_request() -> None:
    session = _Session({})

    with pytest.raises(ValueError):
        collect_publications(session=session, publications_url="https://example.com/publications")

    assert session.calls == []
