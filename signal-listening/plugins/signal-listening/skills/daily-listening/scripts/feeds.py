"""Query validation and built-in news sources."""

from datetime import UTC, date, datetime, timedelta
from email.utils import parsedate_to_datetime
from hashlib import sha1
import json
from pathlib import Path
import re
from time import sleep
from urllib.parse import quote_plus, urlencode
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from xml.etree import ElementTree

from common import is_web_url, parse_date, read_json

USER_AGENT = "Mozilla/5.0 (compatible; research-digest)"
REQUEST_TIMEOUT = 10


def validate_config(config: dict, branches: set[str], label) -> list[str]:
    errors = []
    seen_ids = set()
    editions = config["editions"]
    for fields in editions.values():
        if any(not isinstance(fields[key], str) or not fields[key] for key in ("hl", "gl", "ceid")):
            errors.append(label('missing_edition'))

    defaults = config["defaults"]
    for key, minimum in (("window_days", 0), ("max_items_per_query", 1), ("pause_seconds", 0)):
        value = defaults[key]
        valid_type = type(value) is int or (key == "pause_seconds" and type(value) is float)
        if not valid_type or not minimum <= value < float("inf"):
            errors.append(f"{label('invalid_value')} · defaults.{key}")

    for section in ("queries", "hn_queries", "events", "login_sources"):
        if not isinstance(config[section], list):
            errors.append(f"{label('invalid_value')} · {section}")
            continue
        for row in config[section]:
            row_id = row["id"]
            if not isinstance(row_id, str) or not row_id or row_id in seen_ids:
                errors.append(f"{label('invalid_id')} ({row_id})")
            seen_ids.add(row_id)
            hints = [row["branch"]] if section in {"queries", "hn_queries"} else row["branches"]
            if not (section == "login_sources" and hints == "*"):
                if not isinstance(hints, list) or not hints:
                    errors.append(f"{row_id} · {label('missing_branches')}")
                else:
                    for branch in hints:
                        if branch not in branches:
                            errors.append(f"{row_id} · {label('unknown_branch')} ({branch})")
            if section == "events":
                try:
                    if parse_date(row["start"]) > parse_date(row["end"]):
                        errors.append(f"{row_id} · {label('event_dates')}")
                except (TypeError, ValueError) as exc:
                    errors.append(f"{row_id} · {label('invalid_value')} (date: {exc})")
                for key in ("lead_days", "tail_days"):
                    if type(row[key]) is not int or row[key] < 0:
                        errors.append(f"{row_id} · {label('invalid_value')} ({key})")
            if section == "login_sources" and "{q}" not in row["url"]:
                errors.append(f"{row_id} · {label('missing_query_slot')}")
            if section == "login_sources" and row.get("lang", "en") not in editions:
                errors.append(f"{row_id} · {label('invalid_edition')} ({row.get('lang')})")
            if section == "login_sources":
                max_tasks = row.get("max_tasks", 2)
                if type(max_tasks) is not int or max_tasks < 0:
                    errors.append(f"{row_id} · {label('invalid_value')} (max_tasks)")
                if not is_web_url(row["url"]):
                    errors.append(f"{row_id} · {label('invalid_value')} (url)")
            queries = row["queries"] if section == "events" else [row]
            if section != "login_sources":
                for query in queries:
                    if not isinstance(query["q"], str) or not query["q"].strip():
                        errors.append(f"{row_id} · {label('empty_query')}")
                    if section != "hn_queries" and query["lang"] not in editions:
                        errors.append(f"{row_id} · {label('invalid_edition')} ({query['lang']})")
    return errors


def query_errors(path: Path, branches: set[str], label) -> tuple[dict, list[str]]:
    try:
        config = read_json(path)
        return config, validate_config(config, branches, label)
    except (OSError, KeyError, TypeError, AttributeError, ValueError) as exc:
        return {}, [f"{label('invalid_config')} ({exc})"]


def open_events(events: list[dict], day: date) -> list[dict]:
    return [event for event in events
            if parse_date(event["start"]) - timedelta(days=event["lead_days"])
            <= day <= parse_date(event["end"]) + timedelta(days=event["tail_days"])]


def news_queries(config: dict, events: list[dict]) -> list[dict]:
    queries = [dict(row, branch_hints=[row["branch"]], event=None) for row in config["queries"]]
    for event in events:
        for index, row in enumerate(event["queries"], 1):
            queries.append(dict(row, id=f"{event['id']}/{index}",
                                branch_hints=event["branches"], event=event["id"]))
    return queries


def fetch(url: str, retry_after: float = 30) -> bytes:
    """GET once; on HTTP 429 wait `retry_after` seconds and try one more time."""
    request = Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urlopen(request, timeout=REQUEST_TIMEOUT) as response:
            return response.read()
    except HTTPError as exc:
        if exc.code != 429 or retry_after <= 0:
            raise
    sleep(retry_after)
    with urlopen(request, timeout=REQUEST_TIMEOUT) as response:
        return response.read()


def utc_text(value: datetime) -> str:
    return value.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def candidate(source: str, key: str, query: dict, title: str, url: str, publisher: str,
              published: datetime, *, snippet: str = "", handle: str | None = None,
              extra: dict | None = None) -> dict:
    return {
        "id": sha1(f"{source}:{key}".encode()).hexdigest()[:16],
        "source": source, "query_id": [query["id"]], "branch_hints": list(query["branch_hints"]),
        "event": query.get("event"), "title": title, "url": url, "publisher": publisher,
        "published": utc_text(published), "snippet": snippet, "handle": handle, "extra": extra or {},
    }


def normalized(value: str) -> str:
    return " ".join(re.findall(r"[^\W_]+", value.casefold()))


def parse_news(payload: bytes, query: dict, cutoff: datetime, limit: int) -> list[dict]:
    channel = ElementTree.fromstring(payload).find("channel")
    if channel is None:
        raise ValueError("RSS: channel")
    items = []
    for row in channel.findall("item"):
        title = row.findtext("title", "").strip()
        url = row.findtext("link", "").strip()
        source = row.find("source")
        publisher = row.findtext("source", "").strip()
        try:
            published = parsedate_to_datetime(row.findtext("pubDate", ""))
        except ValueError:
            continue
        if published.tzinfo is None:
            published = published.replace(tzinfo=UTC)
        if not title or not url or published < cutoff:
            continue
        key_title = title
        if publisher:
            base, separator, suffix = title.rpartition(" - ")
            if separator and normalized(suffix) == normalized(publisher):
                key_title = base
        items.append(candidate("news", f"{normalized(key_title)}|{normalized(publisher)}",
                               query, title, url, publisher, published,
                               extra={"publisher_url": source.get("url", "") if source is not None else ""}))
        if len(items) == limit:
            break
    return items


def fetch_news(query: dict, edition: dict, day: date, cutoff: datetime, limit: int) -> list[dict]:
    days = max(1, (day - cutoff.date()).days)
    params = urlencode({"q": f"{query['q']} when:{days}d", **edition})
    return parse_news(fetch(f"https://news.google.com/rss/search?{params}"), query, cutoff, limit)


def fetch_hn(query: dict, cutoff: datetime, limit: int) -> list[dict]:
    params = urlencode({"query": query["q"], "tags": "story", "hitsPerPage": limit,
                        "numericFilters": f"created_at_i>{int(cutoff.timestamp())}"})
    payload = json.loads(fetch(f"https://hn.algolia.com/api/v1/search_by_date?{params}"))
    items = []
    for row in payload["hits"][:limit]:
        if not row.get("title"):
            continue
        story_id = row["objectID"]
        discussion = f"https://news.ycombinator.com/item?id={story_id}"
        items.append(candidate("hn", story_id, query, row["title"], row.get("url") or discussion,
                               "Hacker News", datetime.fromisoformat(row["created_at"]),
                               extra={"points": row.get("points"), "num_comments": row.get("num_comments"),
                                      "discussion_url": discussion}))
    return items


def merge_items(items: list[dict]) -> list[dict]:
    merged = {}
    for item in items:
        stored = merged.setdefault(item["id"], item)
        for key in ("branch_hints", "query_id"):
            stored[key] = list(dict.fromkeys(stored[key] + item[key]))
        stored["event"] = stored["event"] or item["event"]
    return sorted(merged.values(), key=lambda item: item["published"], reverse=True)


def login_tasks(config: dict, queries: list[dict], branches: set[str]) -> list[dict]:
    """A few searches per login-only source: open-event queries first, then one query per branch.

    Each source reads queries in its own `lang` (default en) and keeps at most `max_tasks` (default 2).
    """
    tasks = []
    for source in config["login_sources"]:
        max_tasks = source.get("max_tasks", 2)
        if not max_tasks:
            continue
        lang = source.get("lang", "en")
        eligible = branches if source["branches"] == "*" else branches.intersection(source["branches"])
        rows = sorted((row for row in queries if row["lang"] == lang), key=lambda row: row["event"] is None)
        picked, used = [], set()
        for row in rows:
            hits = sorted(eligible.intersection(row["branch_hints"]))
            if not hits or (row["event"] is None and hits[0] in used):
                continue
            picked.append((hits[0], row["q"]))
            used.add(hits[0])
            if len(picked) >= max_tasks:
                break
        tasks.extend({"source_id": source["id"], "name": source["name"], "branch": branch, "query": term,
                      "url": source["url"].replace("{q}", quote_plus(term))} for branch, term in picked)
    return tasks


