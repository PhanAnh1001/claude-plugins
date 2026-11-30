"""Lệnh ``version`` và cờ ``--fix-version``; ``JiraClient.request`` được thay bằng Jira giả."""

from __future__ import annotations

from typing import Any

import pytest

from jira_tools import cli, client, config
from jira_tools.errors import EXIT_CONFIG_ERROR, EXIT_OK

API = config.DEFAULT_API_PREFIX
VERSIONS = [
    {"id": "10001", "name": "1.0.0", "releaseDate": "2026-11-01", "released": True},
    {"id": "10002", "name": "1.1.0", "archived": False},
]


def _install(monkeypatch: pytest.MonkeyPatch, responses: dict[tuple[str, str], Any]) -> list:
    calls: list[tuple[str, str, Any]] = []

    def fake(_self: Any, method: str, path: str, payload: Any = None) -> Any:
        calls.append((method, path, payload))
        return responses[(method, path)]

    monkeypatch.setenv(client.TOKEN_ENV_VAR, "token-giả")
    monkeypatch.setattr(client.JiraClient, "request", fake)
    return calls


def test_version_create_posts_payload_and_skips_existing_name(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    calls = _install(
        monkeypatch,
        {
            ("GET", f"{API}/project/PROJ/versions"): VERSIONS,
            ("POST", f"{API}/version"): {"id": "10003", "name": "1.2.0"},
        },
    )
    new = ["version", "create", "--name", "1.2.0", "--release-date", "2026-12-15"]
    assert cli.main(new) == EXIT_OK
    assert calls[-1] == (
        "POST",
        f"{API}/version",
        {"project": "PROJ", "name": "1.2.0", "releaseDate": "2026-12-15"},
    )

    calls.clear()
    assert cli.main(["version", "create", "--name", "1.1.0"]) == EXIT_OK
    assert [method for method, _, _ in calls] == ["GET"]
    assert "Đã có version '1.1.0'" in capsys.readouterr().out


def test_update_fix_version_adds_without_replacing(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _install(monkeypatch, {("PUT", f"{API}/issue/PROJ-1"): None})
    assert cli.main(["update", "PROJ-1", "--fix-version", "1.1.0", "--fix-version", "1.2.0"]) == 0
    assert calls == [
        (
            "PUT",
            f"{API}/issue/PROJ-1",
            {
                "fields": {},
                "update": {"fixVersions": [{"add": {"name": "1.1.0"}}, {"add": {"name": "1.2.0"}}]},
            },
        )
    ]


def test_version_list_prints_each_version(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _install(monkeypatch, {("GET", f"{API}/project/PROJ/versions"): VERSIONS})
    assert cli.main(["version", "list"]) == EXIT_OK
    lines = capsys.readouterr().out.splitlines()
    assert lines[0].split() == ["1.0.0", "2026-11-01", "released=yes", "archived=no", "id=10001"]
    assert lines[1].split() == ["1.1.0", "-", "released=no", "archived=no", "id=10002"]
    assert lines[-1] == "-- 2 version của PROJ"


def test_version_update_puts_only_given_fields(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _install(
        monkeypatch,
        {
            ("GET", f"{API}/project/PROJ/versions"): VERSIONS,
            ("PUT", f"{API}/version/10002"): {"id": "10002", "name": "1.1.1"},
        },
    )
    argv = ["version", "update", "--name", "1.1.0", "--new-name", "1.1.1", "--released"]
    assert cli.main(argv) == EXIT_OK
    assert calls[-1] == ("PUT", f"{API}/version/10002", {"name": "1.1.1", "released": True})


def test_version_update_unknown_name_is_config_error(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _install(monkeypatch, {("GET", f"{API}/project/PROJ/versions"): VERSIONS})
    assert cli.main(["version", "update", "--name", "9.9.9", "--released"]) == EXIT_CONFIG_ERROR
    assert [method for method, _, _ in calls] == ["GET"]
