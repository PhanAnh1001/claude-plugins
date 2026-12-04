#!/usr/bin/env python3
"""Collect daily candidates from configured sources."""

import argparse
from collections import Counter
from contextlib import contextmanager
from datetime import UTC, datetime, time, timedelta
import gzip
import http.client
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import mkdtemp
from time import sleep
from xml.etree import ElementTree

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import (candidate_files, is_web_url, locked, markdown_link, markdown_text, parse_date,
                    read_candidates, read_json, temporary_path, write_json, write_text)
from config import BUILTIN_SOURCES, CONFIG_ERRORS, Project, add_config_option, load_config
from feeds import (candidate, fetch_hn, fetch_news, login_tasks, merge_items, news_queries,
                   open_events, query_errors, utc_text)
from labels import labels

SOURCE_ERRORS = (OSError, ValueError, ElementTree.ParseError, KeyError, TypeError,
                 http.client.HTTPException, subprocess.SubprocessError)
CHUNK_SIZE = 1024 * 1024


def read_state(cache: Path) -> dict:
    try:
        return read_json(cache / "state.json")
    except FileNotFoundError:
        return {"seen": {}, "last_collect": None, "last_marked": None}


@contextmanager
def update_state(cache: Path):
    with locked(cache / "state.lock"):
        state = read_state(cache)
        yield state
        write_json(cache / "state.json", state)


def source_error(source: str, query_id: str, error: object) -> dict:
    return {"source": source, "query_id": query_id, "error": str(error)}


def run_source(project: Project, command: dict, since, day, output: Path) -> list[dict]:
    source = command["id"]
    raw = output / f"source-{source}.json"
    placeholders = {"{since}": since.isoformat(), "{date}": day.isoformat(), "{out}": str(raw)}
    argv = list(command["argv"])
    for index, arg in enumerate(argv):
        for key, value in placeholders.items():
            arg = arg.replace(key, value)
        argv[index] = arg
    try:
        run = subprocess.run(argv, cwd=project.root, timeout=command["timeout_s"],
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, check=False)
    except subprocess.TimeoutExpired:
        raise ValueError(f"timeout ({command['timeout_s']} s)") from None
    if run.returncode:
        raise ValueError(f"exit {run.returncode}")
    rows = read_json(raw)
    if not isinstance(rows, list):
        raise ValueError("JSON list required")
    items = []
    for index, row in enumerate(rows, 1):
        if not isinstance(row, dict) or any(
            not isinstance(row.get(key), str) or not row[key].strip()
            for key in ("key", "title", "url", "published", "publisher")
        ):
            raise ValueError(f"item {index}: key, title, url, published, publisher")
        hints = row.get("branch_hints")
        if not isinstance(hints, list) or not all(isinstance(hint, str) for hint in hints):
            raise ValueError(f"item {index}: branch_hints")
        extra = row.get("extra", {})
        if not isinstance(extra, dict) or not is_web_url(row["url"]):
            raise ValueError(f"item {index}: extra, url")
        if any(key in row and not isinstance(row[key], str) for key in ("label", "handle", "snippet")):
            raise ValueError(f"item {index}: label, handle, snippet")
        extra = dict(extra)
        if "label" in row:
            extra["label"] = row["label"]
        # Date-only records use UTC midnight, matching the collection cutoff.
        published = datetime.fromisoformat(row["published"])
        if published.tzinfo is None:
            published = published.replace(tzinfo=UTC)
        if since <= published.date() <= day:
            items.append(candidate(source, row["key"], {"id": source, "branch_hints": hints},
                                   row["title"], row["url"], row["publisher"], published,
                                   snippet=row.get("snippet", ""), handle=row.get("handle"), extra=extra))
    return items


def render_markdown(data: dict, label) -> str:
    lines = [f"# {label('candidates')} {data['date']}"]
    branches = set(data["counts"]["by_branch"])
    groups = {branch: [] for branch in sorted(branches)}
    unassigned = []
    for item in data["items"]:
        hints = branches.intersection(item["branch_hints"])
        for branch in sorted(hints):
            groups[branch].append(item)
        if not hints:
            unassigned.append(item)
    if unassigned:
        groups[label("unassigned")] = unassigned
    for branch, items in groups.items():
        lines += ["", f"## {markdown_text(branch)}"]
        for item in items:
            stamp = datetime.fromisoformat(item["published"]).strftime("%Y-%m-%d %H:%M UTC")
            name = f"@{item['handle']}" if item["handle"] else item["publisher"]
            source = f"{item['source']}/{','.join(item['query_id'])}"
            line = (f"- {markdown_link(item['title'], item['url'])} · {markdown_text(name)}, {stamp}"
                    f" · {markdown_text(source)} · id {item['id']}")
            tag = item["extra"].get("label")
            lines.append(f"{line} · {markdown_text(str(tag))}" if tag else line)
    lines += ["", f"## {label('open_events')}"]
    lines += [f"- {markdown_text(row['name'])} ({row['start']} – {row['end']})" for row in data["open_events"]]
    lines += ["", f"## {label('login_tasks')}"]
    lines += [f"- {markdown_link(row['name'], row['url'])} · {markdown_text(row['branch'])}"
              for row in data["login_tasks"]]
    lines += ["", f"## {label('source_errors')}"]
    lines += [f"- {row['source']}/{row['query_id']} · {markdown_text(row['error'])}"
              for row in data["errors"]]
    return "\n".join(lines) + "\n"


def reserve_run(directory: Path) -> Path:
    if not directory.exists():
        directory.mkdir()
        return directory
    return Path(mkdtemp(prefix="run-", dir=directory))


def collect(args: argparse.Namespace, project: Project, config: dict, branches: set[str]) -> int:
    cache = project.path("cache_dir")
    day = args.date or project.today()
    state = {} if args.no_state else read_state(cache)
    defaults = config["defaults"]
    last = state.get("last_collect")
    since = args.since or (parse_date(last) if last and parse_date(last) <= day else
                           day - timedelta(days=defaults["window_days"]))
    if since > day:
        raise ValueError("--since > --date")
    cutoff = datetime.combine(since, time.min, UTC)
    events = open_events(config["events"], day)
    news = news_queries(config, events)
    directory = args.out_dir / day.isoformat()
    limit = defaults["max_items_per_query"]
    selected = args.sources.split(",") if args.sources is not None else project.source_ids()
    allowed = dict.fromkeys((*BUILTIN_SOURCES, *project.source_ids()))
    if not selected or set(selected) - allowed.keys() or len(selected) != len(set(selected)):
        raise ValueError(f"--sources: {','.join(allowed)}")
    commands = {command["id"]: command for command in project["sources"]["commands"]}
    items, errors = [], []
    any_success = False
    request_started = False
    with locked(args.out_dir / ".raw.lock"):
        output = reserve_run(directory)
        for source in selected:
            if source in commands:
                try:
                    found = run_source(project, commands[source], since, day, output)
                    items.extend(item for item in found
                                 if not args.branch or branches.intersection(item["branch_hints"]))
                    any_success = True
                except SOURCE_ERRORS as exc:
                    errors.append(source_error(source, source, exc))
                continue
            queries = news if source == "news" else [
                dict(row, branch_hints=[row["branch"]]) for row in config["hn_queries"]]
            queries = [row for row in queries if branches.intersection(row["branch_hints"])]
            if not queries:
                errors.append(source_error(source, "", project.label("no_queries")))
            for row in queries:
                if request_started:
                    sleep(defaults["pause_seconds"])
                request_started = True
                try:
                    if source == "news":
                        found = fetch_news(row, config["editions"][row["lang"]], day, cutoff, limit)
                    else:
                        found = fetch_hn(row, cutoff, limit)
                    items.extend(found)
                    any_success = True
                except SOURCE_ERRORS as exc:
                    errors.append(source_error(source, row["id"], exc))

        items = [item for item in merge_items(items) if item["id"] not in state.get("seen", {})]
        by_source = Counter(item["source"] for item in items)
        by_branch = Counter(branch for item in items for branch in item["branch_hints"] if branch in branches)
        data = {"date": day.isoformat(), "since": since.isoformat(), "generated_at": utc_text(datetime.now(UTC)),
                "sources_run": selected,
                "open_events": [{key: event[key] for key in ("id", "name", "start", "end")} for event in events],
                "counts": {"by_source": {source: by_source[source] for source in selected},
                           "by_branch": dict(sorted(by_branch.items()))},
                "errors": errors, "login_tasks": login_tasks(config, news, branches), "items": items}
        write_json(output / "candidates.json", data)
        write_text(output / "candidates.md", render_markdown(data, project.label))
    print(json.dumps({"output": str(output), "counts": data["counts"], "events": [event["id"] for event in events],
                      "errors": dict(Counter(row["source"] for row in errors))}, ensure_ascii=False))
    for row in errors:
        print(f"{row['source']}/{row['query_id']} · {row['error']}", file=sys.stderr)
    if any_success and not args.no_state:
        with update_state(cache) as current:
            current["last_collect"] = max(current.get("last_collect") or "", day.isoformat())
    return 0 if any_success else 2


def mark_seen(args: argparse.Namespace, cache: Path) -> None:
    day = args.date.isoformat()
    with locked(args.out_dir / ".raw.lock"):
        paths = list(candidate_files(args.out_dir / day))
        if not paths:
            raise FileNotFoundError(args.out_dir / day / "candidates.json")
        ids = set()
        for path in paths:
            data = read_candidates(path)
            if data["date"] != day:
                raise ValueError(f"{path}: date ≠ --date")
            ids.update(item["id"] for item in data["items"])
        with update_state(cache) as state:
            seen = state["seen"]
            for item_id in sorted(ids):
                seen[item_id] = min(seen.get(item_id, day), day)
            state["last_marked"] = max(state.get("last_marked") or "", day)


def same_contents(original: Path, compressed: Path) -> bool:
    with original.open("rb") as plain, gzip.open(compressed, "rb") as archived:
        for block in iter(lambda: plain.read(CHUNK_SIZE), b""):
            if block != archived.read(len(block)):
                return False
        return not archived.read(1)


def compress_file(path: Path) -> tuple[int, int]:
    target = path.with_name(path.name + ".gz")
    before = path.stat().st_size
    if target.is_symlink():
        raise ValueError(f"gzip conflict: {target}")
    if not target.exists():
        with temporary_path(path.parent) as temp:
            with path.open("rb") as plain, gzip.open(temp, "wb") as archived:
                shutil.copyfileobj(plain, archived, CHUNK_SIZE)
            if not same_contents(path, temp):
                raise ValueError(f"gzip verification: {path}")
            temp.replace(target)
    elif not same_contents(path, target):
        raise ValueError(f"gzip conflict: {target}")
    after = target.stat().st_size
    path.unlink()
    return before, after


def archive_raw(directory: Path, cutoff) -> dict:
    counts = {"files": 0, "bytes_before": 0, "bytes_after": 0}
    with locked(directory / ".raw.lock"):
        for day in sorted(directory.iterdir()):
            if not day.is_dir() or day.is_symlink():
                continue
            try:
                date = parse_date(day.name)
            except ValueError:
                continue
            if date >= cutoff:
                continue
            for path in sorted(day.rglob("*")):
                if path.is_symlink() or not path.is_file() or path.suffix == ".gz" or path.name == "done.json":
                    continue
                before, after = compress_file(path)
                counts["files"] += 1
                counts["bytes_before"] += before
                counts["bytes_after"] += after
    return counts


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    add_config_option(parser)
    commands = parser.add_subparsers(dest="command", required=True)
    scan = commands.add_parser("collect")
    mark = commands.add_parser("mark-seen")
    archive = commands.add_parser("archive-raw")
    for command in (scan, mark, archive, commands.add_parser("check"), commands.add_parser("status")):
        add_config_option(command)
    for command in (scan, mark, archive):
        command.add_argument("--out-dir", type=Path)
    for command in (scan, mark):
        command.add_argument("--date", type=parse_date, required=command is mark)
    archive.add_argument("--before-days", type=int)
    scan.add_argument("--since", type=parse_date)
    scan.add_argument("--sources")
    scan.add_argument("--branch", action="extend", nargs="+", default=[])
    scan.add_argument("--no-state", action="store_true")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    label = labels("vi")
    try:
        project = load_config(getattr(args, "config", None))
        label = project.label
        cache = project.path("cache_dir")
        if hasattr(args, "out_dir"):
            args.out_dir = (project.root / args.out_dir.expanduser()).resolve() if args.out_dir else cache / "daily"
        if args.command == "mark-seen":
            mark_seen(args, cache)
            return 0
        if args.command == "archive-raw":
            days = args.before_days if args.before_days is not None else project["raw"]["compress_after_days"]
            if days < 0:
                raise ValueError("--before-days ≥ 0")
            print(json.dumps(archive_raw(args.out_dir, project.today() - timedelta(days=days))))
            return 0
        branches = project.branches()
        config, errors = query_errors(project.path("sources", "queries"), branches, label)
        if errors:
            print("\n".join(errors), file=sys.stderr)
            return 1
        if args.command == "check":
            print(label("ok"))
        elif args.command == "status":
            state = read_state(cache)
            for key in ("last_collect", "last_marked"):
                print(f"{label(key)} · {state.get(key) or '—'}")
            print(f"{label('seen')} · {len(state['seen'])}")
            print(label("open_events"))
            for event in open_events(config["events"], project.today()):
                print(f"- {event['id']} · {event['name']}")
        else:
            if unknown := set(args.branch) - branches:
                raise ValueError(f"{label('unknown_branch')} ({', '.join(sorted(unknown))})")
            return collect(args, project, config, set(args.branch) or branches)
    except (*CONFIG_ERRORS, EOFError) as exc:
        print(f"{label('error')} · {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
