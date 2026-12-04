#!/usr/bin/env python3
"""Load and validate a project's signal-listening configuration."""

import argparse
from copy import deepcopy
from datetime import datetime
import os
from pathlib import Path
import re
import sys
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import KEBAB, json_text, read_json
from labels import labels

DEFAULT_PATH = Path(".claude/signal-listening.json")
TEMPLATES = Path(__file__).resolve().parent.parent / "templates"
BUILTIN_SOURCES = ("news", "hn")
DEFAULTS = {
    "language": "vi",
    "timezone": "Asia/Ho_Chi_Minh",
    "knowledge": {"root": "docs", "depth": 2, "catalogue": "README.md",
                  "skip": ["visual", "sources", "updates", "signals", "specs"]},
    "decisions": {"file": "docs/decisions.md", "id_pattern": "^D[0-9]+$"},
    "ledger": {"dir": "docs/signals", "entities": "docs/signals/entities.json"},
    "updates": {"dir": "docs/updates", "catalogue_days": 14},
    "sources": {"queries": "docs/sources/queries.json", "enabled": ["news", "hn"], "commands": []},
    "limits": {"max_signals_per_day": 25},
    "raw": {"compress_after_days": 7},
    "scorecard": {"windows": [7, 30, 90],
                  "review": {"window_days": 30, "min_stories": 2,
                             "directions": ["weakens", "new-option"],
                             "evidence": ["independently-verified", "self-reported"]}},
    "enums": {
        "stage": ["demo", "benchmark", "trial", "routine", "announcement", "market-data", "opinion"],
        "site": ["simulation", "lab", "customer-site", "exhibition", "unknown"],
        "evidence": ["independently-verified", "self-reported", "vendor-opinion",
                     "anecdotal", "inferred", "unverified"],
        "direction": ["supports", "weakens", "new-option"],
        "access": ["public", "mirror", "login"],
    },
}
PATH_FIELDS = {
    "knowledge": ("root",),
    "decisions": ("file",),
    "ledger": ("dir", "entities"),
    "updates": ("dir",),
    "sources": ("queries",),
}


def merge(base: dict, overrides: dict) -> dict:
    for key, value in overrides.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            merge(base[key], value)
        else:
            base[key] = value
    return base


def strings(value) -> bool:
    return isinstance(value, list) and all(isinstance(item, str) and item.strip() for item in value)


def require(condition: bool, field: str) -> None:
    if not condition:
        raise ValueError(field)


def validate_shape(config: dict, defaults: dict, prefix: str = "") -> None:
    for key, default in defaults.items():
        value = config[key]
        name = prefix + key
        require(type(value) is type(default), name)
        if isinstance(default, dict):
            validate_shape(value, default, name + ".")
        elif isinstance(default, str):
            require(bool(value.strip()) and "\0" not in value, name)
        elif isinstance(default, int):
            require(value >= (0 if key == "compress_after_days" else 1), name)


class Project:
    def __init__(self, root: Path, data: dict):
        self.root = root
        self.data = data
        self.label = labels(data["language"])
        self.zone = ZoneInfo(data["timezone"])

    def __getitem__(self, key: str):
        return self.data[key]

    def path(self, *keys: str) -> Path:
        value = self.data
        for key in keys:
            value = value[key]
        return Path(value)

    def lock_path(self, name: str) -> Path:
        return self.path("cache_dir") / "locks" / f"{name}.lock"

    def today(self):
        return datetime.now(self.zone).date()

    def branches(self) -> set[str]:
        knowledge = self["knowledge"]
        root = self.path("knowledge", "root")
        pattern = "*/" * knowledge["depth"] + knowledge["catalogue"]
        branches = set()
        for path in root.glob(pattern):
            relative = path.parent.relative_to(root)
            if path.is_file() and not set(relative.parts).intersection(knowledge["skip"]):
                branches.add(relative.as_posix())
        return branches

    def source_ids(self) -> list[str]:
        sources = self["sources"]
        return sources["enabled"] + [command["id"] for command in sources["commands"]]


def validate_values(data: dict) -> None:
    validate_shape(data, DEFAULTS)
    require(isinstance(data["cache_dir"], str) and bool(data["cache_dir"].strip()), "cache_dir")
    catalogue = data["knowledge"]["catalogue"]
    require(Path(catalogue).name == catalogue and catalogue not in {".", ".."}
            and not any(char in catalogue for char in "*?[]"), "knowledge.catalogue")
    require(strings(data["knowledge"]["skip"]), "knowledge.skip")
    re.compile(data["decisions"]["id_pattern"])
    for key, values in data["enums"].items():
        require(strings(values) and bool(values) and len(set(values)) == len(values)
                and all(KEBAB.fullmatch(value) for value in values), f"enums.{key}")
    review = data["scorecard"]["review"]
    for key, enum in (("directions", "direction"), ("evidence", "evidence")):
        require(strings(review[key]) and set(review[key]) <= set(data["enums"][enum]), f"scorecard.review.{key}")
    windows = data["scorecard"]["windows"]
    require(bool(windows) and all(type(days) is int and days > 0 for days in windows)
            and len(set(windows)) == len(windows), "scorecard.windows")
    ids = set(data["sources"]["enabled"]) if strings(data["sources"]["enabled"]) else set()
    require(ids <= set(BUILTIN_SOURCES) and len(ids) == len(data["sources"]["enabled"]), "sources.enabled")
    for command in data["sources"]["commands"]:
        require(isinstance(command, dict), "sources.commands")
        command_id, argv = command.get("id"), command.get("argv")
        require(isinstance(command_id, str) and bool(KEBAB.fullmatch(command_id))
                and command_id not in ids and command_id not in BUILTIN_SOURCES, "sources.commands.id")
        require(strings(argv) and bool(argv) and any("{out}" in arg for arg in argv), "sources.commands.argv")
        timeout = command.setdefault("timeout_s", 3600)
        require(type(timeout) is int and timeout > 0, "sources.commands.timeout_s")
        ids.add(command_id)


def resolve_path(root: Path, value: str) -> Path:
    require("\0" not in value, value)
    return (root / Path(value).expanduser()).resolve()


def load_config(config_path: str | None = None) -> Project:
    path = Path(config_path or os.environ.get("SIGNAL_LISTENING_CONFIG") or DEFAULT_PATH).expanduser().absolute()
    try:
        overrides = read_json(path)
    except FileNotFoundError:
        raise ValueError(f"{labels('vi')('missing_config')} {TEMPLATES / 'signal-listening.example.json'} → {path}") from None
    require(isinstance(overrides, dict), str(path))
    name = overrides.get("name")
    require(isinstance(name, str) and bool(KEBAB.fullmatch(name)), "name (kebab-case)")
    root = next((parent.parent for parent in path.parents if parent.name == ".claude"), None)
    if root is None:
        root = next((parent for parent in (Path.cwd(), *Path.cwd().parents)
                     if (parent / ".claude").is_dir()), Path.cwd())
    data = merge(deepcopy(DEFAULTS), {"cache_dir": f"~/.cache/signal-listening/{name}", **overrides})
    validate_values(data)
    data["cache_dir"] = str(resolve_path(root, data["cache_dir"]))
    for category, keys in PATH_FIELDS.items():
        for key in keys:
            data[category][key] = str(resolve_path(root, data[category][key]))
    return Project(root, data)


def check_paths(project: Project) -> None:
    for keys in (("cache_dir",), ("knowledge", "root"), ("ledger", "dir"), ("updates", "dir")):
        path = project.path(*keys)
        require(not path.exists() or path.is_dir(), str(path))
    for keys in (("decisions", "file"), ("ledger", "entities"), ("sources", "queries")):
        path = project.path(*keys)
        require(not path.exists() or path.is_file(), str(path))
    for keys in (("knowledge", "root"), ("decisions", "file"), ("sources", "queries")):
        path = project.path(*keys)
        require(path.exists(), str(path))


def add_config_option(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--config", default=argparse.SUPPRESS)


CONFIG_ERRORS = (OSError, ValueError, TypeError, KeyError, RuntimeError, re.error, ZoneInfoNotFoundError)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    add_config_option(parser)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("show", "check"):
        add_config_option(commands.add_parser(name))
    args = parser.parse_args()
    label = labels("vi")
    try:
        project = load_config(getattr(args, "config", None))
        label = project.label
        if args.command == "show":
            print(json_text(project.data), end="")
        else:
            check_paths(project)
            print(label("ok"))
    except CONFIG_ERRORS as exc:
        print(f"{label('error')} · {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
