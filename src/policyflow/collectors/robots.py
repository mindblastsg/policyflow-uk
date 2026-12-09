"""robots.txt matching and a polite gap between requests.

fca.org.uk publishes a wildcard rule, `Disallow: /*?`, meaning any URL with a
query string is off limits. Python's stdlib parser treats `*` as a literal, so
this module matches `*` as any sequence and `$` as the end of the path.
"""

from __future__ import annotations

import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from re import Pattern
from urllib.parse import urlsplit


class RobotsDisallowed(RuntimeError):
    """The collector refused a URL because robots.txt, or a collector rule, forbids it."""

    def __init__(self, url: str, reason: str) -> None:
        self.url = url
        self.reason = reason
        super().__init__(f"Refusing to fetch {url}: {reason}")


@dataclass(frozen=True)
class _Rule:
    kind: str
    pattern: str
    compiled: Pattern[str] | None


@dataclass(frozen=True)
class _Group:
    agents: tuple[str, ...]
    rules: tuple[_Rule, ...]
    crawl_delay: float | None


@dataclass(frozen=True)
class RobotsPolicy:
    """Allow/disallow decision for one user agent."""

    groups: tuple[_Group, ...]
    user_agent: str

    @classmethod
    def parse(cls, body: str, user_agent: str) -> RobotsPolicy:
        return cls(groups=tuple(_parse_groups(body)), user_agent=user_agent)

    @property
    def crawl_delay(self) -> float | None:
        group = _select_group(self.groups, self.user_agent)
        if group is None:
            return None
        return group.crawl_delay

    def allowed(self, url: str) -> bool:
        path = _request_path(url)
        group = _select_group(self.groups, self.user_agent)
        if group is None:
            return True
        return _rule_allows(group, path)

    def refusal_reason(self, url: str) -> str | None:
        if self.allowed(url):
            return None
        path = _request_path(url)
        return f"robots.txt disallows {path} for {self.user_agent}"


class PoliteLimiter:
    """Wait so successive requests on one collection are at least `min_interval_seconds` apart."""

    def __init__(
        self,
        min_interval_seconds: float = 1.0,
        *,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if min_interval_seconds < 0:
            raise ValueError("min_interval_seconds must be >= 0")
        self.min_interval_seconds = min_interval_seconds
        self._sleep = sleep
        self._clock = clock
        self._last: float | None = None

    def wait(self, *, interval: float | None = None) -> None:
        gap = self.min_interval_seconds if interval is None else max(self.min_interval_seconds, interval)
        now = self._clock()
        if self._last is not None:
            remaining = gap - (now - self._last)
            if remaining > 0:
                self._sleep(remaining)
                now = self._clock()
        self._last = now


def _request_path(url: str) -> str:
    parts = urlsplit(url)
    path = parts.path or "/"
    if parts.query:
        return f"{path}?{parts.query}"
    return path


def _compile(pattern: str) -> Pattern[str] | None:
    if pattern == "":
        return None
    anchored = pattern.endswith("$")
    body = pattern[:-1] if anchored else pattern
    expression = "^" + "".join(".*" if char == "*" else re.escape(char) for char in body)
    if anchored:
        expression += "$"
    return re.compile(expression)


def _parse_groups(body: str) -> list[_Group]:
    groups: list[_Group] = []
    agents: list[str] = []
    rules: list[_Rule] = []
    crawl_delay: float | None = None
    seen_directive = False

    def flush() -> None:
        nonlocal agents, rules, crawl_delay, seen_directive
        if agents:
            groups.append(_Group(tuple(agents), tuple(rules), crawl_delay))
        agents = []
        rules = []
        crawl_delay = None
        seen_directive = False

    # Blank lines are not record separators here. fca.org.uk places a blank
    # line between `User-agent: *` and `Disallow: /*?`, and that disallow is
    # the rule the collector has to honour.
    for raw_line in body.lstrip("\ufeff").splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line:
            continue
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        key = key.strip().lower()
        value = value.strip()
        if key == "user-agent":
            if seen_directive:
                flush()
            agents.append(value.lower())
            continue
        if key not in {"allow", "disallow", "crawl-delay"}:
            continue
        seen_directive = True
        if key == "crawl-delay":
            try:
                crawl_delay = float(value)
            except ValueError:
                continue
            continue
        rules.append(_Rule(key, value, _compile(value)))
    flush()
    return groups


def _select_group(groups: tuple[_Group, ...] | list[_Group], user_agent: str) -> _Group | None:
    agent = user_agent.lower()
    product = agent.split("/", 1)[0].strip()
    specific: list[tuple[int, _Group]] = []
    wildcard: _Group | None = None
    for group in groups:
        for token in group.agents:
            if token == "*":
                wildcard = group
                continue
            if token == product or token in agent:
                specific.append((len(token), group))
    if specific:
        specific.sort(key=lambda item: item[0], reverse=True)
        return specific[0][1]
    return wildcard


def _rule_allows(group: _Group, path: str) -> bool:
    best: _Rule | None = None
    best_length = -1
    for rule in group.rules:
        if rule.compiled is None or rule.compiled.match(path) is None:
            continue
        length = len(rule.pattern)
        if length > best_length or (
            length == best_length and rule.kind == "allow" and best is not None and best.kind == "disallow"
        ):
            best = rule
            best_length = length
    if best is None:
        return True
    return best.kind == "allow"
