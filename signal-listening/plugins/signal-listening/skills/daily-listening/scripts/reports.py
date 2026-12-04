"""Decision scores, candidate attribution and Markdown presentation."""

from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

from common import (candidate_files, locked, markdown_link, markdown_text, parse_date, read_candidates,
                    relative_link, write_text)
from config import Project
from ledger import decision_metadata

LATEST_LOG_SIZE = 10


def markdown_table(headers, rows, empty: str | None = None) -> str:
    """Return ``empty`` instead of a header-only table when there are no rows."""
    rows = list(rows)
    if not rows and empty is not None:
        return empty
    result = ["| " + " | ".join(headers) + " |", "| " + " | ".join("---" for _ in headers) + " |"]
    result.extend("| " + " | ".join(map(str, row)) + " |" for row in rows)
    return "\n".join(result)


def in_period(row: dict, start: str | None, end: str | None) -> bool:
    return (start is None or row["date"] >= start) and (end is None or row["date"] <= end)


def period_start(day: date, days: int) -> str:
    return (day - timedelta(days=days - 1)).isoformat()


def scorecard(project: Project, rows: list[dict], decisions: dict, day: date,
              windows: list[int] | None = None) -> dict:
    options = project["scorecard"]
    windows = options["windows"] if windows is None else windows
    review = options["review"]
    enums = project["enums"]
    end = day.isoformat()
    links = defaultdict(list)
    for row in rows:
        for decision in row["decisions"]:
            links[decision["id"]].append((decision["direction"], row))
    results = {}
    for identifier in decisions:
        records = links[identifier]
        by_window = {}
        for days in windows:
            stories = defaultdict(set)
            for direction, row in records:
                if in_period(row, period_start(day, days), end):
                    stories[direction, row["evidence"]].add(row["story"])
            by_window[str(days)] = {
                direction: {evidence: len(stories[direction, evidence]) for evidence in enums["evidence"]}
                for direction in enums["direction"]
            }
        qualifying = [row for direction, row in records
                      if direction in review["directions"] and row["evidence"] in review["evidence"]
                      and in_period(row, period_start(day, review["window_days"]), end)]
        publishers = {source["publisher"].strip().casefold() for row in qualifying for source in row["sources"]}
        results[identifier] = {
            "windows": by_window,
            "review_needed": len({row["story"] for row in qualifying}) >= review["min_stories"]
            and len(publishers) >= 2,
        }
    return {"date": end, "decisions": results}


def scorecard_md(project: Project, data: dict, page: Path, decisions: dict) -> str:
    """One row per decision; each window cell lists story counts per direction and evidence."""
    label = project.label
    windows = list(next(iter(data["decisions"].values()), {"windows": {}})["windows"])
    rows = []
    for identifier, result in data["decisions"].items():
        cells = []
        for days in windows:
            parts = []
            for direction, breakdown in result["windows"][days].items():
                found = [f"{count} {label(evidence).lower()}" for evidence, count in breakdown.items() if count]
                if found:
                    parts.append(f"{label(direction)}: {', '.join(found)}")
            cells.append("; ".join(parts) or "—")
        rows.append((decision_link(project, page, decisions, identifier), *cells,
                     f"**{label('yes')}**" if result["review_needed"] else label("no")))
    return markdown_table([label("decision"), *(f"{days} {label('days')}" for days in windows),
                           label("review_needed")], rows, label("none"))


def decision_link(project: Project, page: Path | None, decisions: dict, identifier: str) -> str:
    if page is None or identifier not in decisions:
        return markdown_text(identifier)
    target = project.path("decisions", "file")
    return relative_link(identifier, target, page, decisions[identifier])


def signal_line(project: Project, row: dict, page: Path | None, decisions: dict) -> str:
    label = project.label
    sources = ", ".join(f"{markdown_link(source['publisher'], source['url'])} ({source['date']})"
                        for source in row["sources"])
    impacts = ", ".join(" · ".join(filter(None, [decision_link(project, page, decisions, item["id"]),
                                                 markdown_text(label(item["direction"])),
                                                 markdown_text(item["note"])]))
                        for item in row["decisions"])
    title = markdown_text(row["title"]).rstrip(".")
    return " · ".join(filter(None, [
        f"**{title}.** {markdown_text(row['claim'])}",
        markdown_text(label("unknown") if row["metric"] == "unknown" else row["metric"]),
        f"{markdown_text(label(row['stage']))}/{markdown_text(label(row['site']))}",
        markdown_text(label(row["evidence"])), sources, impacts,
    ]))


def markers(name: str) -> tuple[str, str]:
    return tuple(f"<!-- signal-listening:{name}:{edge} -->" for edge in ("begin", "end"))


def block(name: str, body: str) -> str:
    begin, end = markers(name)
    return f"{begin}\n{body.rstrip()}\n{end}" if body else f"{begin}\n{end}"


def replace_block(content: str, name: str, body: str, insert_at: int | None = None) -> str | None:
    begin, end = markers(name)
    if begin in content or end in content:
        if content.count(begin) != 1 or content.count(end) != 1 or content.index(begin) > content.index(end):
            raise ValueError(f"markers: {name}")
        start = content.index(begin)
        finish = content.index(end) + len(end)
        return content[:start] + block(name, body) + content[finish:]
    if insert_at is None:
        return None
    prefix, suffix = content[:insert_at], content[insert_at:]
    separator = "" if not prefix or prefix.endswith("\n\n") else "\n" if prefix.endswith("\n") else "\n\n"
    return prefix + separator + block(name, body) + ("\n\n" if suffix else "\n") + suffix


def write_scorecard(project: Project, rows: list[dict], day: date) -> tuple[dict, list[str]]:
    page = project.path("decisions", "file")
    with locked(project.lock_path("decisions")):
        content = page.read_bytes().decode("utf-8")
        decisions = decision_metadata(project, content)
        data = scorecard(project, rows, decisions, day)
        headings = [offset for offset, line in line_offsets(content) if line.startswith("## ")]
        position = headings[1] if len(headings) >= 2 else len(content)
        body = f"## {project.label('scorecard')}\n\n{scorecard_md(project, data, page, decisions)}"
        updated = replace_block(content, "scorecard", body, position)
        warnings = []
        ordered = sorted(rows, key=lambda row: (row["date"], int(row["id"].rsplit("-", 1)[1])), reverse=True)
        for identifier in decisions:
            recent = [row for row in ordered if row["date"] <= day.isoformat()
                      and any(item["id"] == identifier for item in row["decisions"])][:LATEST_LOG_SIZE]
            log = "\n".join(f"- {row['date']} · {signal_line(project, row, page, decisions)}" for row in recent)
            replacement = replace_block(updated, f"log:{identifier}", log)
            if replacement is None:
                warnings.append(identifier)
            else:
                updated = replacement
        write_text(page, updated)
    return data, warnings


def line_offsets(content: str):
    offset = 0
    for line in content.splitlines(keepends=True):
        yield offset, line
        offset += len(line)


def source_stats(project: Project, signals: list[dict], since: str | None, until: str | None) -> list[dict]:
    directory = project.path("cache_dir") / "daily"
    groups = defaultdict(set)
    if directory.is_dir():
        with locked(directory / ".raw.lock"):
            for day in sorted(directory.iterdir()):
                if not day.is_dir():
                    continue
                try:
                    stamp = parse_date(day.name).isoformat()
                except ValueError:
                    continue
                if not in_period({"date": stamp}, since, until):
                    continue
                for path in candidate_files(day):
                    for item in read_candidates(path)["items"]:
                        query_ids = item["query_id"]
                        for query_id in [query_ids] if isinstance(query_ids, str) else query_ids:
                            groups[item["source"], query_id].add(item["id"])
    attributed = defaultdict(set)
    decisions = set()
    for row in signals:
        for candidate_id in row["candidate_ids"]:
            attributed[candidate_id].add(row["id"])
        if row["decisions"]:
            decisions.add(row["id"])
    result = []
    for (source, query_id), candidates in sorted(groups.items()):
        matched = set().union(*(attributed[candidate] for candidate in candidates))
        result.append({"source": source, "query_id": query_id, "candidates": len(candidates),
                       "signals": len(matched), "signals_with_decisions": len(matched & decisions),
                       "rate": len(matched) / len(candidates)})
    return result


def percent(project: Project, value: float) -> str:
    text = f"{value:.1%}"
    return text.replace(".", ",") if project["language"] == "vi" else text


def source_stats_md(project: Project, rows: list[dict]) -> str:
    return markdown_table(
        [project.label(key) for key in ("source", "query", "candidates", "signals", "with_decisions", "rate")],
        [(markdown_text(row["source"]), markdown_text(row["query_id"]), row["candidates"],
          row["signals"], row["signals_with_decisions"], percent(project, row["rate"])) for row in rows],
        project.label("none"),
    )
