"""Validate and append revisions to the source-of-truth JSONL ledger."""

from collections import Counter, defaultdict
from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path
import json
import os
import re
import shutil

from common import KEBAB, is_web_url, locked, parse_date, read_json, temporary_path, write_json
from config import Project, require, strings

SIGNAL_FIELDS = (
    "id", "rev", "date", "data_date", "branch", "story", "entities", "claim", "stage", "site",
    "metric", "evidence", "sources", "decisions", "candidate_ids", "title",
)
ID_PATTERN = re.compile(r"s-([0-9]{8})-([0-9]{2,})")
ENTITY_FIELDS = ("id", "name", "type", "aliases")
SOURCE_FIELDS = ("url", "publisher", "date", "access")
DECISION_FIELDS = ("id", "direction", "note")
DATA_ERRORS = (TypeError, KeyError, ValueError)


def text(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


def canonical_id(pattern: re.Pattern, value: str) -> str | None:
    for candidate in (value, value.upper(), value.lower()):
        if pattern.fullmatch(candidate):
            return candidate
    return None


def decision_metadata(project: Project, content: str | None = None) -> dict[str, str]:
    path = project.path("decisions", "file")
    if content is None:
        content = path.read_text(encoding="utf-8")
    pattern = re.compile(project["decisions"]["id_pattern"])
    decisions, anchors = {}, {}
    for line in content.splitlines():
        if heading := re.match(r"^###\s+([^\s:]+)(.*)$", line):
            if identifier := canonical_id(pattern, heading[1]):
                title = (heading[1] + heading[2]).strip().lower()
                slug = re.sub(r"[^\w -]", "", title).replace(" ", "-")
                decisions.setdefault(identifier, slug)
        for anchor in re.findall(r'\bid="([^"]+)"', line):
            if identifier := canonical_id(pattern, anchor):
                anchors[identifier] = anchor
    return decisions | anchors


def read_entities(project: Project) -> dict[str, dict]:
    path = project.path("ledger", "entities")
    try:
        rows = read_json(path)["entities"]
    except FileNotFoundError:
        return {}
    require(isinstance(rows, list), "entities")
    entities = {}
    for row in rows:
        require(isinstance(row, dict), "entities")
        require(all(text(row.get(key)) for key in ENTITY_FIELDS[:-1]), "entities.id/name/type")
        require(strings(row.get("aliases")), "entities.aliases")
        identifier = row["id"]
        require(identifier not in entities, f"entities.id: {identifier}")
        entities[identifier] = row
    return entities


def list_entities(project: Project) -> list[dict]:
    entities = read_entities(project)
    return [entities[key] for key in sorted(entities)]


def add_entity(project: Project, identifier: str, name: str, kind: str, aliases: list[str]) -> dict:
    path = project.path("ledger", "entities")
    with locked(project.lock_path("entities")):
        entities = read_entities(project)
        require(all(map(text, (identifier, name, kind))) and strings(aliases), "entities.id/name/type/aliases")
        require(identifier not in entities, f"entities.id: {identifier}")
        entity = {"id": identifier, "name": name, "type": kind, "aliases": list(dict.fromkeys(aliases))}
        entities[identifier] = entity
        write_json(path, {"entities": [entities[key] for key in sorted(entities)]})
        return entity


@dataclass
class References:
    branches: set[str]
    entities: dict[str, dict]
    decisions: dict[str, str]
    enums: dict[str, list[str]]

    @classmethod
    def load(cls, project: Project):
        return cls(project.branches(), read_entities(project), decision_metadata(project), project["enums"])


def validate_signal(row: dict, refs: References) -> dict:
    require(isinstance(row, dict), "signal")
    for key in ("title", "claim", "metric", "date", "data_date", "id", "story", "branch"):
        require(text(row.get(key)), key)
    for key in ("date", "data_date"):
        parse_date(row[key])
    match = ID_PATTERN.fullmatch(row["id"])
    require(bool(match) and match[1] == row["date"].replace("-", "") and int(match[2]) > 0, "id/date")
    require(type(row.get("rev")) is int and row["rev"] > 0, "rev")
    require(row["branch"] in refs.branches, f"branch: {row['branch']}")
    require(bool(KEBAB.fullmatch(row["story"])), "story")
    require(strings(row.get("entities")) and set(row["entities"]) <= refs.entities.keys(), "entities")
    require(strings(row.get("candidate_ids")), "candidate_ids")
    for key in ("stage", "site", "evidence"):
        require(row.get(key) in refs.enums[key], key)
    require(isinstance(row.get("sources"), list) and bool(row["sources"]), "sources")
    for source in row["sources"]:
        require(isinstance(source, dict) and all(text(source.get(key)) for key in SOURCE_FIELDS), "sources")
        require(is_web_url(source["url"]), "sources.url")
        parse_date(source["date"])
        require(source["access"] in refs.enums["access"], "sources.access")
    require(isinstance(row.get("decisions"), list), "decisions")
    for decision in row["decisions"]:
        require(isinstance(decision, dict) and all(key in decision for key in DECISION_FIELDS), "decisions")
        require(isinstance(decision["note"], str), "decisions.note")
        require(decision["id"] in refs.decisions, f"decisions.id: {decision['id']}")
        require(decision["direction"] in refs.enums["direction"], "decisions.direction")
    result = {key: row[key] for key in SIGNAL_FIELDS}
    result["sources"] = [{key: source[key] for key in SOURCE_FIELDS} for source in row["sources"]]
    result["decisions"] = [{key: item[key] for key in DECISION_FIELDS} for item in row["decisions"]]
    return result


def ledger_files(project: Project) -> list[Path]:
    return sorted(project.path("ledger", "dir").rglob("*.jsonl"))


def month_file(project: Project, day: str) -> Path:
    return project.path("ledger", "dir") / day[:4] / f"{day[:7]}.jsonl"


def ledger_rows(project: Project, refs: References | None = None) -> tuple[list[dict], list[str]]:
    rows, errors, seen = [], [], set()
    for path in ledger_files(project):
        with path.open(encoding="utf-8") as handle:
            for line_number, line in enumerate(handle, 1):
                try:
                    row = json.loads(line)
                    if refs is not None:
                        row = validate_signal(row, refs)
                    require(month_file(project, row["date"]) == path, "date / JSONL path")
                    key = (row["id"], row["rev"])
                    require(key not in seen, f"duplicate id/rev: {key}")
                    seen.add(key)
                    rows.append(row)
                except DATA_ERRORS as exc:
                    errors.append(f"{path}:{line_number} · {exc}")
    return rows, errors


def latest_rows(rows: list[dict]) -> dict[str, dict]:
    latest = {}
    for row in rows:
        identifier = row["id"]
        if row["rev"] > latest.get(identifier, {}).get("rev", 0):
            latest[identifier] = row
    return latest


def effective_rows(project: Project) -> list[dict]:
    rows, errors = ledger_rows(project)
    if errors:
        raise ValueError("\n".join(errors))
    return list(latest_rows(rows).values())


def prepare_signals(project: Project, incoming: list, existing: list[dict], refs: References,
                    force: bool) -> tuple[list[dict], list[str]]:
    latest = latest_rows(existing)
    counts = Counter(row["date"] for row in latest.values())
    sequence = defaultdict(int)
    for row in latest.values():
        sequence[row["date"]] = max(sequence[row["date"]], int(row["id"].rsplit("-", 1)[1]))
    pending, errors = [], []
    for index, payload in enumerate(incoming, 1):
        try:
            require(isinstance(payload, dict), "signal")
            identifier = payload.get("id")
            if "id" in payload:
                require(text(identifier) and identifier in latest, f"id: {identifier}")
                prior = latest[identifier]
                row = {**prior, **payload, "rev": prior["rev"] + 1}
            else:
                row = {"metric": "unknown", "entities": [], "decisions": [], "candidate_ids": [], **payload}
                day = parse_date(row["date"]).isoformat()
                row.update(id=f"s-{day.replace('-', '')}-{sequence[day] + 1:02d}", rev=1)
            row = validate_signal(row, refs)
            day = row["date"]
            if identifier is None:
                require(force or counts[day] < project["limits"]["max_signals_per_day"],
                        f"limits.max_signals_per_day: {day} (--force)")
                counts[day] += 1
                sequence[day] += 1
            latest[row["id"]] = row
            pending.append(row)
        except DATA_ERRORS as exc:
            errors.append(f"[{index}] {exc}")
    return pending, errors


def append_signals(project: Project, incoming: list, force: bool) -> list[str]:
    with locked(project.lock_path("ledger")):
        refs = References.load(project)
        existing, errors = ledger_rows(project, refs)
        if errors:
            raise ValueError("\n".join(errors))
        pending, errors = prepare_signals(project, incoming, existing, refs, force)
        if errors:
            raise ValueError("\n".join(errors))
        batches = defaultdict(list)
        for row in pending:
            batches[month_file(project, row["date"])].append(json.dumps(row, ensure_ascii=False))
        with ExitStack() as staging:
            files = {}
            for path, lines in batches.items():
                require(not path.exists() or path.is_file(), str(path))
                scratch = staging.enter_context(temporary_path(path.parent))
                with scratch.open("wb") as handle:
                    if path.is_file():
                        scratch.chmod(path.stat().st_mode & 0o777)
                        with path.open("rb") as original:
                            shutil.copyfileobj(original, handle)
                            if original.tell() > 0:
                                original.seek(-1, os.SEEK_END)
                                if original.read(1) != b"\n":
                                    handle.write(b"\n")
                    handle.write(("\n".join(lines) + "\n").encode())
                    handle.flush()
                    os.fsync(handle.fileno())
                files[path] = scratch
            for path, scratch in files.items():
                scratch.replace(path)
    return [row["id"] for row in pending]
