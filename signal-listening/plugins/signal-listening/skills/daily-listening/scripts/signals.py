#!/usr/bin/env python3
"""Maintain the signal ledger, decision scorecards and update pages."""

import argparse
import json
from pathlib import Path
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import json_text, locked, parse_date, read_json
from config import CONFIG_ERRORS, add_config_option, load_config
from labels import labels
from ledger import (References, add_entity, append_signals, decision_metadata, effective_rows,
                    ledger_rows, list_entities)
from render import render_catalogue, render_daily, render_monthly, render_weekly
from reports import scorecard, scorecard_md, signal_line, source_stats, source_stats_md, write_scorecard
from search import build_index, query


def iso_day(value: str) -> str:
    return parse_date(value).isoformat()


def iso_month(value: str) -> str:
    parse_date(value + "-01")
    return value


def positive(value: str) -> int:
    result = int(value)
    if result < 1:
        raise argparse.ArgumentTypeError("N ≥ 1")
    return result


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    add_config_option(parser)
    commands = parser.add_subparsers(dest="command", required=True)

    def command(name, parent=commands):
        result = parent.add_parser(name)
        add_config_option(result)
        return result

    add = command("add")
    add.add_argument("--file", required=True)
    add.add_argument("--force", action="store_true")
    command("check")
    command("index")

    entities = command("entities").add_subparsers(dest="action", required=True)
    entity_add = command("add", entities)
    for key in ("id", "name", "type"):
        entity_add.add_argument(f"--{key}", required=True)
    entity_add.add_argument("--alias", action="append", default=[])
    command("list", entities)

    search = command("query")
    for key in ("decision", "branch", "entity", "story", "text"):
        search.add_argument(f"--{key}")
    search.add_argument("--limit", type=positive)
    card = command("scorecard")
    card.add_argument("--date", type=parse_date)
    card.add_argument("--write", action="store_true")
    stats = command("source-stats")
    for subcommand in (search, stats):
        for key in ("since", "until"):
            subcommand.add_argument(f"--{key}", type=iso_day)
    for subcommand in (search, card, stats):
        subcommand.add_argument("--format", choices=("json", "md"), default="json")

    render = command("render").add_subparsers(dest="action", required=True)
    for key in ("daily", "weekly"):
        command(key, render).add_argument("--date", required=True, type=parse_date)
    command("monthly", render).add_argument("--month", required=True, type=iso_month)
    command("catalogue", render)
    return parser


def output(data, format_name: str, markdown) -> None:
    if format_name == "json":
        print(json_text(data), end="")
    else:
        print(markdown())


def run_reports(project, args) -> None:
    with locked(project.lock_path("ledger")):
        rows = effective_rows(project)
    if args.command == "scorecard":
        day = args.date or project.today()
        decisions = decision_metadata(project)
        if args.write:
            data, warnings = write_scorecard(project, rows, day)
            for identifier in warnings:
                print(f"{project.label('missing_log')} {identifier}", file=sys.stderr)
        else:
            data = scorecard(project, rows, decisions, day)
        page = project.path("decisions", "file")
        output(data, args.format, lambda: scorecard_md(project, data, page, decisions))
    elif args.command == "source-stats":
        data = source_stats(project, rows, args.since, args.until)
        output(data, args.format, lambda: source_stats_md(project, data))
    else:
        renderers = {"daily": render_daily, "weekly": render_weekly, "monthly": render_monthly,
                     "catalogue": render_catalogue}
        fields = {"daily": ("date",), "weekly": ("date",), "monthly": ("month",), "catalogue": ()}
        page = renderers[args.action](project, rows, *(getattr(args, key) for key in fields[args.action]))
        print(page.relative_to(project.root) if page.is_relative_to(project.root) else page)


def main() -> int:
    args = build_parser().parse_args()
    label = labels("vi")
    try:
        project = load_config(getattr(args, "config", None))
        label = project.label
        if getattr(args, "since", None) and getattr(args, "until", None) and args.since > args.until:
            raise ValueError("--since > --until")
        if args.command == "add":
            records = json.load(sys.stdin) if args.file == "-" else read_json(Path(args.file))
            ids = append_signals(project, records if isinstance(records, list) else [records], args.force)
            for identifier in ids:
                print(identifier)
        elif args.command == "entities":
            entity_data = (add_entity(project, args.id, args.name, args.type, args.alias)
                           if args.action == "add" else {"entities": list_entities(project)})
            print(json_text(entity_data), end="")
        elif args.command == "index":
            count, fts = build_index(project)
            print(json_text({"signals": count, "fts5": fts}), end="")
        elif args.command == "check":
            with locked(project.lock_path("ledger")):
                _, errors = ledger_rows(project, References.load(project))
            if errors:
                raise ValueError("\n".join(errors))
            print(label("ok"))
        elif args.command == "query":
            rows = query(project, args)
            output(rows, args.format,
                   lambda: "\n".join(f"- {row['id']} · {row['date']} · {signal_line(project, row, None, {})}"
                                     for row in rows))
        else:
            run_reports(project, args)
    except (*CONFIG_ERRORS, sqlite3.Error, EOFError) as exc:
        print(f"{label('error')} · {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
