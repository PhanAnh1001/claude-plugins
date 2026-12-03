#!/usr/bin/env python3
"""Bring every Claude Code install of this repo's plugins up to the source version.

Usage:
  claude_refresh.py [NAME ...] [--changed-in REV] [--profile DIR ...] [--dry-run]

  NAME          plugin names (default: every plugin of every marketplace in this repo)
  --changed-in  only plugins whose source changed in commit REV
  --profile     Claude config dir to refresh; repeatable. "default" means ~/.claude
                (CLAUDE_CONFIG_DIR unset). Default: "default" plus ~/.claude-hand if it exists
  --dry-run     list what would be updated, change nothing

For each profile the script reads `claude plugin list --json`, picks installs of the
selected plugins whose version differs from the source plugin.json (every scope:
user, project, local), runs `claude plugin marketplace update` once per marketplace
and `claude plugin update <id> --scope <scope>` (from the project directory for
project/local scope). Installs whose project directory no longer exists are skipped
and counted. Claude Code reads these directory-marketplace plugins from the source
folder, so running sessions pick the new code up after a restart or /reload-plugins.
The post-commit hook in .githooks/ calls this script.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
LOCAL_SCOPES = {"project", "local"}


def repo_plugins(repo: Path = REPO) -> dict[str, dict]:
    """Plugin id (name@marketplace) -> {"name", "src" (repo-relative), "version"}."""
    out = {}
    for mp in sorted(repo.glob("*/.claude-plugin/marketplace.json")):
        data = json.loads(mp.read_text())
        root = mp.parent.parent
        for p in data.get("plugins", []):
            src = p.get("source")
            if not isinstance(src, str):
                continue
            src_dir = (root / src).resolve()
            manifest = src_dir / ".claude-plugin/plugin.json"
            if not manifest.is_file():
                continue
            out[f"{p['name']}@{data['name']}"] = {
                "name": p["name"],
                "src": src_dir.relative_to(repo.resolve()).as_posix(),
                "version": json.loads(manifest.read_text()).get("version", ""),
            }
    return out


def changed_files(rev: str) -> list[str]:
    return subprocess.run(
        ["git", "-C", str(REPO), "diff-tree", "--no-commit-id", "--name-only", "-r", "--root", rev],
        capture_output=True, text=True, check=True,
    ).stdout.splitlines()


def default_profiles() -> list[str]:
    hand = Path.home() / ".claude-hand"
    return ["default"] + ([str(hand)] if hand.is_dir() else [])


class Claude:
    def __init__(self, binary: str, profile: str):
        self.binary, self.profile = binary, profile
        self.label = "~/.claude" if profile == "default" else profile.replace(str(Path.home()), "~")

    def run(self, args: list[str], cwd: str | None = None) -> subprocess.CompletedProcess:
        env = os.environ.copy()
        env.pop("CLAUDE_CONFIG_DIR", None)
        if self.profile != "default":
            env["CLAUDE_CONFIG_DIR"] = self.profile
        return subprocess.run([self.binary, *args], cwd=cwd, env=env, capture_output=True,
                              text=True, timeout=180)

    def installs(self) -> list[dict]:
        res = self.run(["plugin", "list", "--json"])
        if res.returncode != 0:
            raise RuntimeError(f"claude plugin list lỗi: {res.stderr.strip()[:300]}")
        return json.loads(res.stdout)


def last_json(text: str) -> dict:
    for line in reversed(text.strip().splitlines()):
        try:
            return json.loads(line)
        except json.JSONDecodeError:
            continue
    return {}


def refresh(claude: Claude, plugins: dict[str, dict], dry_run: bool) -> tuple[int, int, list[str]]:
    """Return (updated, skipped stale, problems) for one profile."""
    todo, stale = [], 0
    for inst in claude.installs():
        want = plugins.get(inst.get("id"), {}).get("version")
        if not want or inst.get("version") == want:
            continue
        path = inst.get("projectPath")
        if inst.get("scope") in LOCAL_SCOPES and not (path and Path(path).is_dir()):
            stale += 1
            continue
        todo.append(inst)
    if not todo or dry_run:
        for inst in todo:
            print(f"claude-refresh {claude.label} {inst['id']} [{inst['scope']}] "
                  f"{inst.get('projectPath', '')} {inst['version']} -> {plugins[inst['id']]['version']} (dry-run)")
        return 0, stale, []
    problems = []
    for market in sorted({inst["id"].split("@", 1)[1] for inst in todo}):
        res = claude.run(["plugin", "marketplace", "update", market])
        if res.returncode != 0:
            problems.append(f"{claude.label} marketplace update {market}: {res.stderr.strip()[:200]}")
    updated = 0
    for inst in todo:
        want = plugins[inst["id"]]["version"]
        cwd = inst.get("projectPath") if inst["scope"] in LOCAL_SCOPES else None
        res = claude.run(["plugin", "update", inst["id"], "--scope", inst["scope"], "--json"], cwd=cwd)
        result = last_json(res.stdout)
        where = f"{inst['id']} [{inst['scope']}]" + (f" {cwd}" if cwd else "")
        if res.returncode == 0 and result.get("outcome") == "ok" and result.get("newVersion") == want:
            updated += 1
            print(f"claude-refresh {claude.label} {where}: {inst['version']} -> {want}")
        else:
            msg = result.get("message") or res.stderr.strip() or res.stdout.strip()
            problems.append(f"{claude.label} {where}: {msg[:200]}")
    return updated, stale, problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Update Claude Code installs of this repo's plugins.")
    ap.add_argument("names", nargs="*")
    ap.add_argument("--changed-in")
    ap.add_argument("--profile", action="append")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--claude-bin", default="claude", help=argparse.SUPPRESS)
    ap.add_argument("--repo", default=str(REPO), help=argparse.SUPPRESS)
    args = ap.parse_args(argv)

    plugins = repo_plugins(Path(args.repo))
    if args.names:
        plugins = {k: v for k, v in plugins.items() if v["name"] in args.names}
    if args.changed_in:
        files = changed_files(args.changed_in)
        plugins = {k: v for k, v in plugins.items()
                   if any(f.startswith(v["src"] + "/") for f in files)}
    if not plugins:
        return 0
    problems, stale = [], 0
    for profile in args.profile or default_profiles():
        claude = Claude(args.claude_bin, profile)
        try:
            _, skipped, errs = refresh(claude, plugins, args.dry_run)
        except (RuntimeError, OSError, json.JSONDecodeError, subprocess.TimeoutExpired) as exc:
            problems.append(f"{claude.label}: {exc}")
            continue
        stale += skipped
        problems += errs
    if stale:
        print(f"claude-refresh: bỏ qua {stale} bản cài project/local có thư mục không còn")
    for p in problems:
        print(f"claude-refresh LỖI {p}", file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
