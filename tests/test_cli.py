import sys
from pathlib import Path

import pytest

from policyflow.cli import main


def test_ingest_fca_refuses_network_access_without_permission(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    def fail_closed(*args: object, **kwargs: object) -> None:
        raise AssertionError("collect_publications was called")

    monkeypatch.setattr("policyflow.cli.collect_publications", fail_closed)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "policyflow",
            "ingest",
            "fca",
            "--limit",
            "5",
            "--state",
            str(tmp_path / "state.json"),
        ],
    )

    assert main() == 1

    captured = capsys.readouterr()
    assert captured.out == ""
    assert "Clause 4.8" in captured.err
    assert "https://www.fca.org.uk/legal" in captured.err
    assert "No request was sent" in captured.err
    assert "--i-have-fca-permission" in captured.err
    assert not (tmp_path / "state.json").exists()


def test_ingest_fca_opt_in_is_explicit_and_does_not_open_its_own_session(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    seen: dict[str, object] = {}

    def fake_collect(*, limit: int | None, permit_live_fetch: bool) -> list[object]:
        seen["limit"] = limit
        seen["permit_live_fetch"] = permit_live_fetch
        return []

    monkeypatch.setattr("policyflow.cli.collect_publications", fake_collect)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "policyflow",
            "ingest",
            "fca",
            "--i-have-fca-permission",
            "--limit",
            "5",
            "--state",
            str(tmp_path / "state.json"),
        ],
    )

    assert main() == 0
    assert seen == {"limit": 5, "permit_live_fetch": True}
