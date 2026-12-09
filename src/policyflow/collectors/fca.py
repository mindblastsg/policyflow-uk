"""FCA publications index collector.

Live fetches are off unless the caller passes `permit_live_fetch=True`.
Clause 4.8 of the FCA legal terms (https://www.fca.org.uk/legal) requires
written permission before automated access. Tests inject a fixture transport
and do not contact fca.org.uk.

When a live fetch is permitted, the collector reads
https://www.fca.org.uk/robots.txt before any content request. fca.org.uk
disallows query-string URLs (`Disallow: /*?`). This collector refuses those
URLs even if a future robots.txt omitted the rule. It waits at least one
second between requests, or longer when robots.txt sets Crawl-delay.
Publication pages are not downloaded. The index yields titles and canonical
URLs only.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from datetime import UTC, datetime
from hashlib import sha256
from typing import Protocol
from urllib.parse import urljoin, urlsplit

import requests
from bs4 import BeautifulSoup

from policyflow.change_detection import content_hash
from policyflow.collectors.robots import PoliteLimiter, RobotsDisallowed, RobotsPolicy
from policyflow.models import CollectedItem


FCA_PUBLICATIONS_URL = "https://www.fca.org.uk/publications"
FCA_ROBOTS_URL = "https://www.fca.org.uk/robots.txt"
FCA_TERMS_URL = "https://www.fca.org.uk/legal"
FCA_HOSTS = frozenset({"www.fca.org.uk", "fca.org.uk"})
USER_AGENT = "PolicyFlow-UK/0.1 (+https://github.com/mindblastsg/policyflow-uk)"
DEFAULT_MIN_INTERVAL_SECONDS = 1.0
_MAX_REDIRECTS = 5

FCA_LIVE_FETCH_MESSAGE = (
    "FCA automated access is pending written permission. "
    f"Clause 4.8 of the FCA legal terms ({FCA_TERMS_URL}) requires the FCA's "
    "prior written consent before an automated client accesses fca.org.uk. "
    "No request was sent. Pass --i-have-fca-permission only after that written "
    "permission exists. Live ingest priority is legislation.gov.uk, GOV.UK "
    "and the UK Parliament APIs."
)


class FcaLiveFetchDisabled(RuntimeError):
    """A live FCA request was refused because written permission has not been recorded."""

    def __init__(self) -> None:
        super().__init__(FCA_LIVE_FETCH_MESSAGE)


class _HttpResponse(Protocol):
    status_code: int
    text: str
    headers: dict[str, str]

    def raise_for_status(self) -> None: ...


class _HttpClient(Protocol):
    def get(
        self,
        url: str,
        *,
        headers: dict[str, str],
        timeout: float,
        allow_redirects: bool,
    ) -> _HttpResponse: ...


def _document_id(url: str) -> str:
    digest = sha256(url.encode("utf-8")).hexdigest()[:20]
    return f"fca:{digest}"


def _looks_like_publication_detail(href: str) -> bool:
    parts = [part for part in href.strip("/").split("/") if part]
    return len(parts) >= 3 and parts[0] == "publications"


def _host(url: str) -> str:
    return (urlsplit(url).hostname or "").lower()


def _require_fca_url(url: str) -> None:
    if _host(url) not in FCA_HOSTS:
        raise ValueError(f"FCA collector refuses off-host URL: {url}")
    if urlsplit(url).query:
        raise RobotsDisallowed(url, "fca.org.uk disallows query-string URLs")


def _location(headers: dict[str, str]) -> str | None:
    for key, value in headers.items():
        if key.lower() == "location":
            return value
    return None


def _fetch(
    client: _HttpClient,
    limiter: PoliteLimiter,
    url: str,
    *,
    timeout_seconds: float,
    allow_redirects: bool,
    policy: RobotsPolicy | None = None,
) -> str:
    current = url
    for _ in range(_MAX_REDIRECTS + 1):
        _require_fca_url(current)
        if policy is not None:
            reason = policy.refusal_reason(current)
            if reason is not None:
                raise RobotsDisallowed(current, reason)
            limiter.wait(interval=policy.crawl_delay)
        else:
            limiter.wait()
        response = client.get(
            current,
            headers={"User-Agent": USER_AGENT},
            timeout=timeout_seconds,
            allow_redirects=False,
        )
        if allow_redirects and response.status_code in {301, 302, 303, 307, 308}:
            location = _location(response.headers)
            if not location:
                response.raise_for_status()
                raise RuntimeError(f"Redirect from {current} had no Location header")
            current = urljoin(current, location)
            continue
        response.raise_for_status()
        return response.text
    raise RuntimeError(f"Too many redirects fetching {url}")


def parse_publication_index(
    html: str,
    *,
    observed_at: datetime | None = None,
) -> list[CollectedItem]:
    """Parse publication-detail links from a captured FCA publications page.

    This intentionally performs minimal interpretation. It identifies likely
    publication detail links and preserves their title/URL as the current
    observable representation of the item in the index. It does not fetch
    those URLs.
    """

    observed_at = observed_at or datetime.now(UTC)
    soup = BeautifulSoup(html, "html.parser")
    by_url: dict[str, CollectedItem] = {}

    for anchor in soup.find_all("a", href=True):
        href = str(anchor.get("href", "")).split("#", 1)[0].strip()
        if not _looks_like_publication_detail(href):
            continue

        title = " ".join(anchor.stripped_strings).strip()
        if not title:
            continue

        canonical_url = urljoin(FCA_PUBLICATIONS_URL, href)
        raw_text = f"{title}\n{canonical_url}"
        item = CollectedItem(
            source_id="fca_publications",
            document_id=_document_id(canonical_url),
            title=title,
            canonical_url=canonical_url,
            observed_at=observed_at,
            raw_text=raw_text,
            content_hash=content_hash(raw_text),
        )

        existing = by_url.get(canonical_url)
        if existing is None or len(item.title) > len(existing.title):
            by_url[canonical_url] = item

    return sorted(by_url.values(), key=lambda item: item.canonical_url)


def collect_publications(
    *,
    limit: int | None = None,
    timeout_seconds: float = 20.0,
    session: _HttpClient | None = None,
    min_interval_seconds: float = DEFAULT_MIN_INTERVAL_SECONDS,
    sleeper: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
    publications_url: str = FCA_PUBLICATIONS_URL,
    robots_url: str = FCA_ROBOTS_URL,
    permit_live_fetch: bool = False,
) -> list[CollectedItem]:
    """Fetch the FCA publications index after robots.txt allows it.

    `publications_url` exists so tests can prove a query-string URL is refused.
    The command-line collector always uses the path-only index URL.

    A real `requests.Session`, or the default session, contacts fca.org.uk.
    That path stays closed unless `permit_live_fetch` is true. Fixture tests
    pass their own transport and leave the flag unset.
    """

    if not permit_live_fetch and (session is None or isinstance(session, requests.Session)):
        raise FcaLiveFetchDisabled()

    _require_fca_url(publications_url)
    client: _HttpClient = session or requests.Session()
    limiter = PoliteLimiter(min_interval_seconds, sleep=sleeper, clock=clock)
    robots_body = _fetch(
        client,
        limiter,
        robots_url,
        timeout_seconds=timeout_seconds,
        allow_redirects=True,
    )
    policy = RobotsPolicy.parse(robots_body, USER_AGENT)
    page = _fetch(
        client,
        limiter,
        publications_url,
        timeout_seconds=timeout_seconds,
        allow_redirects=True,
        policy=policy,
    )
    items = parse_publication_index(page)
    return items if limit is None else items[:limit]
