"""Lệnh ``version``: liệt kê và tạo version (fixVersion) của dự án Jira Server.

``version list`` gọi ``GET /project/<KEY>/versions``; ``version create`` gọi ``POST /version``
và idempotent: version cùng tên (không phân biệt hoa thường) đã có thì báo rồi thoát 0, không
tạo trùng. ``version update`` tìm id theo tên rồi ``PUT /version/<id>`` chỉ với field được truyền.
"""

from __future__ import annotations

import argparse
import re
from collections.abc import Mapping, Sequence
from typing import Any, Final

from jira_tools.client import JiraClient
from jira_tools.errors import EXIT_OK, ConfigError
from jira_tools.output import dry_run, print_json

#: Jira Server nhận ``releaseDate``/``startDate`` dạng ``YYYY-MM-DD``.
DATE_PATTERN: Final = re.compile(r"\d{4}-\d{2}-\d{2}")
EMPTY: Final = "-"
#: Id giả in ra khi ``--dry-run`` vì bước tra id theo tên cần mạng.
DRY_RUN_ID: Final = "<id>"


def versions_path(client: JiraClient, project: str) -> str:
    return client.api(f"/project/{project}/versions")


def fetch_versions(client: JiraClient, project: str) -> list[dict[str, Any]]:
    return list(client.request("GET", versions_path(client, project)) or [])


def find_version(versions: Sequence[Mapping[str, Any]], name: str) -> Mapping[str, Any] | None:
    wanted = name.strip().casefold()
    return next((v for v in versions if str(v.get("name", "")).strip().casefold() == wanted), None)


def version_line(version: Mapping[str, Any]) -> str:
    """``"1.2.0  2026-12-01  released=no  archived=no  id=10001"``."""

    def flag(key: str) -> str:
        return "yes" if version.get(key) else "no"

    return (
        f"{str(version.get('name', '?')):<20} {str(version.get('releaseDate') or EMPTY):<10}  "
        f"released={flag('released')}  archived={flag('archived')}  id={version.get('id', '?')}"
    )


def _checked_date(value: str | None, flag: str) -> str | None:
    if value is not None and not DATE_PATTERN.fullmatch(value):
        raise ConfigError(f"{flag} phải có dạng YYYY-MM-DD, nhận được: {value!r}")
    return value


def build_version_payload(
    *,
    project: str,
    name: str,
    release_date: str | None = None,
    start_date: str | None = None,
    description: str | None = None,
) -> dict[str, Any]:
    """Body cho ``POST /rest/api/2/version``; chỉ gồm field được truyền."""
    payload: dict[str, Any] = {"project": project, "name": name}
    optional = {
        "releaseDate": _checked_date(release_date, "--release-date"),
        "startDate": _checked_date(start_date, "--start-date"),
        "description": description,
    }
    payload.update({key: value for key, value in optional.items() if value is not None})
    return payload


def build_version_update_payload(
    *,
    new_name: str | None = None,
    release_date: str | None = None,
    start_date: str | None = None,
    description: str | None = None,
    released: bool | None = None,
) -> dict[str, Any]:
    """Body cho ``PUT /rest/api/2/version/<id>``; rỗng thì báo lỗi cấu hình."""
    fields = {
        "name": new_name,
        "releaseDate": _checked_date(release_date, "--release-date"),
        "startDate": _checked_date(start_date, "--start-date"),
        "description": description,
        "released": released,
    }
    payload = {key: value for key, value in fields.items() if value is not None}
    if not payload:
        raise ConfigError(
            "version update cần ít nhất một field: --new-name / --release-date / --start-date"
            " / --description / --released / --unreleased"
        )
    return payload


def cmd_version_update(client: JiraClient, args: argparse.Namespace) -> int:
    payload = build_version_update_payload(
        new_name=args.new_name,
        release_date=args.release_date,
        start_date=args.start_date,
        description=args.description,
        released=args.released,
    )
    if args.dry_run:
        listing = client.url(versions_path(client, args.project))
        print(f"(bỏ qua GET {listing} — tra id version theo tên cần mạng)")
        return dry_run("PUT", client.url(client.api(f"/version/{DRY_RUN_ID}")), payload)
    existing = find_version(fetch_versions(client, args.project), args.name)
    if existing is None:
        raise ConfigError(f"Không thấy version {args.name!r} trong dự án {args.project}")
    version_id = existing.get("id")
    updated = client.request("PUT", client.api(f"/version/{version_id}"), payload)
    if args.json:
        print_json(updated)
        return EXIT_OK
    print(f"Đã cập nhật version {existing.get('name')!r} id={version_id}")
    return EXIT_OK


def cmd_version_list(client: JiraClient, args: argparse.Namespace) -> int:
    versions = fetch_versions(client, args.project)
    if args.json:
        print_json(versions)
        return EXIT_OK
    for version in versions:
        print(version_line(version))
    print(f"-- {len(versions)} version của {args.project}")
    return EXIT_OK


def cmd_version_create(client: JiraClient, args: argparse.Namespace) -> int:
    payload = build_version_payload(
        project=args.project,
        name=args.name,
        release_date=args.release_date,
        start_date=args.start_date,
        description=args.description,
    )
    path = client.api("/version")
    if args.dry_run:
        listing = client.url(versions_path(client, args.project))
        print(f"(bỏ qua GET {listing} — kiểm trùng tên cần mạng)")
        return dry_run("POST", client.url(path), payload)
    existing = find_version(fetch_versions(client, args.project), args.name)
    if existing is not None:
        name, version_id = existing.get("name"), existing.get("id", "?")
        print(f"Đã có version {name!r} (id={version_id}), không tạo lại.")
        return EXIT_OK
    created = client.request("POST", path, payload)
    if args.json:
        print_json(created)
        return EXIT_OK
    print(f"Đã tạo version {created.get('name', args.name)!r} id={created.get('id', '?')}")
    return EXIT_OK


def add_version_parser(
    subparsers: Any,
    *,
    common: argparse.ArgumentParser,
    write: argparse.ArgumentParser,
    project_help: str,
) -> argparse.ArgumentParser:
    """Đăng ký ``version list|create|update`` vào parser của ``cli``."""
    parser = subparsers.add_parser("version", help="version (fixVersion) của dự án")
    actions = parser.add_subparsers(dest="version_command", required=True)

    listing = actions.add_parser("list", parents=[common], help="liệt kê version")
    listing.add_argument("--project", help=project_help)
    listing.set_defaults(handler=cmd_version_list)

    create = actions.add_parser(
        "create", parents=[common, write], help="tạo version (đã có cùng tên thì bỏ qua)"
    )
    create.add_argument("--name", required=True)
    create.add_argument("--release-date", help="YYYY-MM-DD")
    create.add_argument("--start-date", help="YYYY-MM-DD")
    create.add_argument("--description")
    create.add_argument("--project", help=project_help)
    create.set_defaults(handler=cmd_version_create)

    update = actions.add_parser("update", parents=[common, write], help="sửa version tìm theo tên")
    update.add_argument("--name", required=True, help="tên version hiện tại")
    update.add_argument("--new-name")
    update.add_argument("--release-date", help="YYYY-MM-DD")
    update.add_argument("--start-date", help="YYYY-MM-DD")
    update.add_argument("--description")
    state = update.add_mutually_exclusive_group()
    state.add_argument("--released", dest="released", action="store_true", default=None)
    state.add_argument("--unreleased", dest="released", action="store_false")
    update.add_argument("--project", help=project_help)
    update.set_defaults(handler=cmd_version_update)
    return parser
