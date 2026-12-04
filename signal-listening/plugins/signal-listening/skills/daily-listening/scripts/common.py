"""Shared storage, date and Markdown helpers."""

from contextlib import contextmanager
from datetime import date
import fcntl
import gzip
import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from urllib.parse import quote, urlsplit


KEBAB = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def json_text(data) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


@contextmanager
def temporary_path(directory: Path):
    directory.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=directory, delete=False) as handle:
        path = Path(handle.name)
    path.chmod(0o644)
    try:
        yield path
    finally:
        path.unlink(missing_ok=True)


def write_text(path: Path, content: str) -> None:
    with temporary_path(path.parent) as scratch:
        if path.exists():
            scratch.chmod(path.stat().st_mode & 0o777)
        with scratch.open("w", encoding="utf-8") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        scratch.replace(path)


def write_json(path: Path, data) -> None:
    write_text(path, json_text(data))


@contextmanager
def locked(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        yield


def parse_date(value: str) -> date:
    day = date.fromisoformat(value)
    if day.isoformat() != value:
        raise ValueError(f"YYYY-MM-DD: {value}")
    return day


def candidate_files(directory: Path):
    for plain in sorted({p.with_suffix("") if p.suffix == ".gz" else p
                         for p in directory.rglob("candidates.json*")
                         if p.name in {"candidates.json", "candidates.json.gz"}}):
        if plain.is_file():
            yield plain
        else:
            yield plain.with_suffix(".json.gz")


def read_candidates(path: Path) -> dict:
    if path.suffix == ".gz":
        with gzip.open(path, "rt", encoding="utf-8") as handle:
            return json.load(handle)
    return read_json(path)


def is_web_url(value: str) -> bool:
    parts = urlsplit(value)
    return parts.scheme in {"http", "https"} and bool(parts.hostname)


def markdown_text(value: str) -> str:
    return re.sub(r"([\\\[\]<>\x60*_|])", r"\\\1", " ".join(value.split()))


def markdown_link(title: str, url: str) -> str:
    if not is_web_url(url):
        return markdown_text(title)
    return f"[{markdown_text(title)}]({quote(url, safe=':/?#%&=+@!$,;~')})"


def relative_link(title: str, target: Path, page: Path, anchor: str = "") -> str:
    url = quote(Path(os.path.relpath(target, page.parent)).as_posix(), safe="/")
    if anchor:
        url += "#" + quote(anchor)
    return f"[{markdown_text(title)}]({url})"
