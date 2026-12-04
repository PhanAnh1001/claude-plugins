"""Disposable SQLite index and equivalent in-memory filtering."""

import json
import re
import sqlite3
import unicodedata

from common import locked, temporary_path
from config import Project
from ledger import effective_rows, ledger_files

SEARCH_COLUMNS = ("title", "claim", "story", "entities", "publisher")
TOKEN_PATTERN = re.compile(r"[^\W_]+", re.UNICODE)


def search_values(row: dict) -> tuple[str, ...]:
    return (row["title"], row["claim"], row["story"], " ".join(row["entities"]),
            " ".join(source["publisher"] for source in row["sources"]))


def tokens(value: str) -> list[str]:
    normalized = "".join(char for char in unicodedata.normalize("NFD", value.casefold())
                         if not unicodedata.combining(char))
    return TOKEN_PATTERN.findall(normalized)


def signature(project: Project) -> str:
    return json.dumps([(str(path), path.stat().st_mtime_ns, path.stat().st_size)
                       for path in ledger_files(project)])


def build_index(project: Project) -> tuple[int, bool]:
    database = project.path("cache_dir") / "signals.db"
    with locked(project.lock_path("ledger")), temporary_path(database.parent) as path:
        versions = signature(project)
        rows = effective_rows(project)
        connection = sqlite3.connect(path)
        try:
            with connection:
                connection.execute("CREATE TABLE metadata (version TEXT NOT NULL)")
                connection.execute("INSERT INTO metadata VALUES (?)", (versions,))
                connection.execute("""
                    CREATE TABLE signals (
                        id TEXT PRIMARY KEY, date TEXT NOT NULL, branch TEXT NOT NULL,
                        story TEXT NOT NULL, rev INTEGER NOT NULL, payload TEXT NOT NULL
                    )
                """)
                connection.executemany("INSERT INTO signals VALUES (?, ?, ?, ?, ?, ?)", [
                    (row["id"], row["date"], row["branch"], row["story"], row["rev"],
                     json.dumps(row, ensure_ascii=False)) for row in rows
                ])
                try:
                    columns = ", ".join(SEARCH_COLUMNS)
                    connection.execute(f"CREATE VIRTUAL TABLE signal_search USING fts5(id UNINDEXED, {columns})")
                    connection.executemany("INSERT INTO signal_search VALUES (?, ?, ?, ?, ?, ?)", [
                        (row["id"], *(" ".join(tokens(value)) for value in search_values(row)))
                        for row in rows
                    ])
                    fts = True
                except sqlite3.OperationalError:
                    connection.execute("DROP TABLE IF EXISTS signal_search")
                    fts = False
        finally:
            connection.close()
        path.replace(database)
    return len(rows), fts


def indexed_rows(project: Project, term: str) -> list[dict] | None:
    database = project.path("cache_dir") / "signals.db"
    version = signature(project)
    for _ in range(2):
        if database.is_file():
            try:
                connection = sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)
                try:
                    if connection.execute("SELECT version FROM metadata").fetchone() == (version,):
                        if term:
                            records = connection.execute(
                                "SELECT payload FROM signals JOIN signal_search USING (id) "
                                "WHERE signal_search MATCH ?", (term,))
                        else:
                            records = connection.execute("SELECT payload FROM signals")
                        return [json.loads(record[0]) for record in records]
                finally:
                    connection.close()
            except sqlite3.Error:
                return None
        build_index(project)
    return None


def query(project: Project, args) -> list[dict]:
    terms = tokens(args.text) if args.text else []
    expression = " AND ".join(f'"{word}"' for word in terms)
    try:
        rows = indexed_rows(project, expression)
    except (OSError, sqlite3.Error):
        rows = None
    if rows is None:
        rows = effective_rows(project)
        if terms:
            rows = [row for row in rows
                    if set(terms) <= set(tokens(" ".join(search_values(row))))]
    if args.text and not terms:
        return []
    matches = []
    for row in rows:
        if args.decision and not any(item["id"] == args.decision for item in row["decisions"]):
            continue
        if (args.branch and row["branch"] != args.branch) or (args.story and row["story"] != args.story):
            continue
        if args.entity and args.entity not in row["entities"]:
            continue
        if (args.since and row["date"] < args.since) or (args.until and row["date"] > args.until):
            continue
        matches.append(row)
    matches.sort(key=lambda row: (row["date"], int(row["id"].rsplit("-", 1)[1])), reverse=True)
    return matches[:args.limit]
