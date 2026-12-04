"""Render update pages while preserving author-written Markdown."""

from collections import Counter, defaultdict
from datetime import date, timedelta
import re

from common import locked, markdown_text, relative_link, write_text
from config import Project, require
from ledger import decision_metadata, read_entities
from reports import (block, decision_link, in_period, markdown_table, replace_block, scorecard,
                     scorecard_md, signal_line, source_stats, source_stats_md)


def daily_path(project: Project, day: str):
    return project.path("updates", "dir") / day[:4] / day[5:7] / f"{day}.md"


def decision_table(project: Project, signals: list[dict], page, decisions: dict) -> str:
    groups = defaultdict(set)
    label = project.label
    for row in signals:
        for impact in row["decisions"]:
            groups[impact["id"], impact["direction"]].add(row["id"])
    return markdown_table([label(key) for key in ("decision", "direction", "signals")],
                          [(decision_link(project, page, decisions, identifier), label(direction), len(ids))
                           for (identifier, direction), ids in sorted(groups.items())], label("none"))


def daily_body(project: Project, signals: list[dict], page, decisions: dict) -> str:
    groups = defaultdict(list)
    for row in signals:
        groups[row["branch"]].append(row)
    sections = [f"## {project.label('decision_impact')}\n\n{decision_table(project, signals, page, decisions)}"]
    for branch, rows in sorted(groups.items()):
        lines = "\n".join(f"- {signal_line(project, row, page, decisions)}" for row in rows)
        sections.append(f"## {markdown_text(branch)}\n\n{lines}")
    return "\n\n".join(sections)


def periodic_body(project: Project, rows: list[dict], start: date, end: date, page, monthly: bool) -> str:
    decisions = decision_metadata(project)
    days = (end - start).days + 1
    signals = [row for row in rows if in_period(row, start.isoformat(), end.isoformat())]
    card = scorecard(project, signals, decisions, end, windows=[days])
    stories = defaultdict(set)
    entities, branches = Counter(), Counter()
    for row in signals:
        stories[row["story"]].add(row["date"])
        entities.update(set(row["entities"]))
        branches[row["branch"]] += 1
    names = read_entities(project)
    sections = {
        "scorecard": scorecard_md(project, card, page, decisions),
        "recurring_stories": "\n".join(f"- {markdown_text(story)} · {', '.join(sorted(dates))}"
                                      for story, dates in sorted(stories.items()) if len(dates) >= 2),
        "top_entities": "\n".join(f"- {markdown_text(names.get(key, {}).get('name', key))} · {count}"
                                  for key, count in sorted(entities.items(), key=lambda item: (-item[1], item[0]))),
        "by_branch": markdown_table([project.label("branch"), project.label("signals")],
                                    [(markdown_text(key), count) for key, count in sorted(branches.items())],
                                    project.label("none")),
    }
    if monthly:
        sections["source_stats"] = source_stats_md(
            project, source_stats(project, rows, start.isoformat(), end.isoformat()))
    return "\n\n".join(f"## {project.label(key)}\n\n{body or project.label('none')}"
                         for key, body in sections.items())


def write_page(project: Project, page, title: str, body: str):
    with locked(project.lock_path("updates")):
        if page.is_file():
            content = page.read_bytes().decode("utf-8")
            updated = replace_block(content, "signals", body)
            require(updated is not None, f"{page}: signal-listening:signals markers")
        else:
            updated = (f"# {title}\n\n## {project.label('summary')}\n\n{block('notes', '')}"
                       f"\n\n{block('signals', body)}\n")
        write_text(page, updated)
    return page


def render_daily(project: Project, rows: list[dict], day: date):
    stamp = day.isoformat()
    page = daily_path(project, stamp)
    daily = sorted((row for row in rows if row["date"] == stamp),
                   key=lambda row: int(row["id"].rsplit("-", 1)[1]))
    body = daily_body(project, daily, page, decision_metadata(project))
    return write_page(project, page, f"{project.label('daily')} {stamp}", body)


def render_weekly(project: Project, rows: list[dict], day: date):
    year, week, weekday = day.isocalendar()
    start = day - timedelta(days=weekday - 1)
    stamp = f"{year:04d}-W{week:02d}"
    page = project.path("updates", "dir") / f"{year:04d}" / f"week-{week:02d}.md"
    body = periodic_body(project, rows, start, start + timedelta(days=6), page, monthly=False)
    return write_page(project, page, f"{project.label('weekly')} {stamp}", body)


def render_monthly(project: Project, rows: list[dict], month: str):
    year, number = (int(part) for part in month.split("-"))
    start = date(year, number, 1)
    next_month = (start.replace(day=28) + timedelta(days=4)).replace(day=1)
    page = project.path("updates", "dir") / month[:4] / month[5:7] / "README.md"
    body = periodic_body(project, rows, start, next_month - timedelta(days=1), page, monthly=True)
    return write_page(project, page, f"{project.label('monthly')} {month}", body)


def render_catalogue(project: Project, rows: list[dict]):
    directory = project.path("updates", "dir")
    page = directory / "README.md"
    daily = sorted((p for p in directory.glob("*/*/????-??-??.md")
                    if re.fullmatch(r"\d{4}/\d{2}/\d{4}-\d{2}-\d{2}\.md",
                                    p.relative_to(directory).as_posix())), reverse=True)
    daily = daily[:project["updates"]["catalogue_days"]]
    weeks = sorted(directory.glob("[0-9][0-9][0-9][0-9]/week-[0-9][0-9].md"), reverse=True)
    months = sorted(directory.glob("[0-9][0-9][0-9][0-9]/[0-9][0-9]/README.md"), reverse=True)
    by_day = defaultdict(list)
    for row in rows:
        by_day[row["date"]].append(row)
    entries = []
    for path in daily:
        signals = sorted(by_day[path.stem], key=lambda row: int(row["id"].rsplit("-", 1)[1]))
        titles = [markdown_text(row["title"]) for row in signals[:2]]
        entries.append("- " + " · ".join([relative_link(path.stem, path, page),
                                          f"{len(signals)} {project.label('signals').lower()}", *titles]))
    sections = {
        "daily_updates": entries,
        "weekly_updates": [f"- {relative_link(path.parent.name + '-W' + path.stem[5:], path, page)}" for path in weeks],
        "monthly_updates": [f"- {relative_link(path.parent.parent.name + '-' + path.parent.name, path, page)}"
                            for path in months],
    }
    body = "\n\n".join(f"## {project.label(key)}\n\n" + ("\n".join(lines) or project.label("none"))
                         for key, lines in sections.items())
    with locked(project.lock_path("updates")):
        content = page.read_bytes().decode("utf-8") if page.exists() else f"# {project.label('catalogue')}\n"
        write_text(page, replace_block(content, "catalogue", body, len(content)))
    return page
