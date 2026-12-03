#!/usr/bin/env python3
"""Mirror Claude plugin content into the matching Codex plugin package.

Registry: scripts/codex-sync.json maps a plugin name to its Claude source dir
(relative to this repo), its Codex package dir (relative to the codex-plugins
checkout), the sub-paths to mirror, the Codex marketplace name and optional
"files": single files mapped from this repo to the codex-plugins checkout (the
Codex README and CHANGELOG), so nothing in the Codex package is edited by hand.

Usage:
  codex_sync.py [NAME ...] [--changed-in REV] [--codex-root DIR] [--check] [--install] [--commit]

  NAME            plugins to sync (default: all in the registry)
  --changed-in    only plugins whose Claude source changed in commit REV
  --codex-root    codex-plugins checkout (default: sibling ../codex-plugins)
  --check         report drift, change nothing; exit 1 when there is drift
  --install       after copying, run `codex plugin add` and verify the cache
  --commit        commit the synced Codex paths in the codex-plugins checkout

Mirroring copies every file under each listed sub-path, deletes files that no
longer exist in the source, skips caches, and sets the Codex manifest version
to the Claude manifest version. Text files that take comments (.md, .py, .sh,
.js, .mjs) get one generated-copy note naming their source: in Markdown after
the frontmatter (or at the top), in scripts after the shebang (or at the top).
The Git hooks in .githooks/ call this script.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
REGISTRY = REPO / "scripts" / "codex-sync.json"
CLAUDE_ROOT = REPO  # overridable for tests (--claude-root)
SKIP = {"__pycache__", ".pytest_cache", ".DS_Store", ".ruff_cache"}
NOTE = "Bản sinh tự động từ claude-plugins: {origin}. Sửa ở nguồn đó, không sửa bản này."
COMMENT = {".md": ("<!-- ", " -->"), ".py": ("# ", ""), ".sh": ("# ", ""),
           ".js": ("// ", ""), ".mjs": ("// ", "")}
FRONTMATTER = re.compile(r"\A---\n.*?\n---\n", re.S)


def load_registry(path: Path = REGISTRY) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def files_under(root: Path) -> dict[str, Path]:
    out = {}
    if not root.exists():
        return out
    for path in root.rglob("*"):
        if any(part in SKIP for part in path.relative_to(root).parts) or path.suffix == ".pyc":
            continue
        if path.is_file():
            out[path.relative_to(root).as_posix()] = path
    return out


def render(path: Path, origin: str | None) -> bytes:
    """Content the Codex copy should hold: the source, plus the note when origin is given."""
    data = path.read_bytes()
    style = COMMENT.get(path.suffix)
    if origin is None or style is None:
        return data
    text = data.decode("utf-8")
    line = f"{style[0]}{NOTE.format(origin=origin)}{style[1]}\n"
    if path.suffix == ".md":
        head = FRONTMATTER.match(text)
        if head:
            return (text[: head.end()] + "\n" + line + text[head.end():]).encode()
        return (line + "\n" + text).encode()
    if text.startswith("#!"):
        first, _, rest = text.partition("\n")
        return f"{first}\n{line}{rest}".encode()
    return (line + text).encode()


def plan(src: Path, dst: Path, origin: str | None = None) -> list[tuple[str, str]]:
    """Return (action, relative path) pairs needed to make dst mirror src.

    origin (the source path shown in the note) turns the generated-copy note on;
    without it files are compared byte for byte (used to check the Codex cache).
    """
    s, d = files_under(src), files_under(dst)
    actions = [("copy", rel) for rel, p in sorted(s.items())
               if rel not in d or d[rel].read_bytes() != render(p, origin and f"{origin}/{rel}")]
    actions += [("delete", rel) for rel in sorted(set(d) - set(s))]
    return actions


def apply(src: Path, dst: Path, actions: list[tuple[str, str]], origin: str) -> None:
    for action, rel in actions:
        target = dst / rel
        if action == "copy":
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(render(src / rel, f"{origin}/{rel}"))
            shutil.copymode(src / rel, target)
        else:
            target.unlink()


def manifest_versions(entry: dict, codex_root: Path) -> tuple[Path, str, str]:
    claude = json.loads((CLAUDE_ROOT / entry["claude"] / ".claude-plugin/plugin.json").read_text())
    codex_path = codex_root / entry["codex"] / ".codex-plugin/plugin.json"
    codex = json.loads(codex_path.read_text())
    return codex_path, claude["version"], codex.get("version", "")


def set_version(path: Path, version: str) -> None:
    data = json.loads(path.read_text())
    data["version"] = version
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def changed_plugins(registry: dict, rev: str) -> list[str]:
    out = subprocess.run(
        ["git", "-C", str(REPO), "diff-tree", "--no-commit-id", "--name-only", "-r", "--root", rev],
        capture_output=True, text=True, check=True,
    ).stdout.splitlines()
    return [name for name, e in registry.items()
            if any(f.startswith(e["claude"] + "/") or f in e.get("files", {}) for f in out)]


def sync_files(entry: dict, codex_root: Path, write: bool) -> tuple[list[str], list[str]]:
    """Mirror the entry's single files (with the note). Returns (changes, errors)."""
    changes, errors = [], []
    for src_rel, dst_rel in entry.get("files", {}).items():
        src, dst = CLAUDE_ROOT / src_rel, codex_root / dst_rel
        if not src.is_file():
            errors.append(f"thiếu file nguồn {src_rel}")
            continue
        want = render(src, src_rel)
        if dst.is_file() and dst.read_bytes() == want:
            continue
        changes.append(f"copy {src_rel} -> {dst_rel}")
        if write:
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(want)
    return changes, errors


def install(name: str, entry: dict, codex_root: Path, version: str) -> str:
    selector = f"{name}@{entry['marketplace']}"
    res = subprocess.run(["codex", "plugin", "add", selector, "--json"], capture_output=True, text=True)
    if res.returncode != 0:
        return f"codex plugin add {selector} lỗi: {res.stderr.strip()[:300]}"
    cache = Path.home() / ".codex/plugins/cache" / entry["marketplace"] / name / version
    for sub in entry["paths"]:
        if plan(codex_root / entry["codex"] / sub, cache / sub):
            return f"cache {cache} chưa khớp nguồn ở {sub}"
    return ""


def commit(codex_root: Path, entries: dict[str, dict], rev: str) -> str:
    paths = []
    for e in entries.values():
        paths += [f"{e['codex']}/{sub}" for sub in e["paths"]]
        paths.append(f"{e['codex']}/.codex-plugin/plugin.json")
        paths += list(e.get("files", {}).values())
    git = ["git", "-C", str(codex_root)]
    subprocess.run(git + ["add", "--", *paths], check=True)
    if subprocess.run(git + ["diff", "--cached", "--quiet", "--", *paths]).returncode == 0:
        return "không có gì để commit"
    msg = f"chore({','.join(entries)}): đồng bộ từ claude-plugins {rev}"
    subprocess.run(git + ["commit", "-q", "-m", msg, "--", *paths], check=True)
    return msg


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Mirror Claude plugin content into Codex packages.")
    ap.add_argument("names", nargs="*")
    ap.add_argument("--changed-in")
    ap.add_argument("--codex-root", default=str(REPO.parent / "codex-plugins"))
    ap.add_argument("--registry", default=str(REGISTRY), help=argparse.SUPPRESS)
    ap.add_argument("--claude-root", default=str(REPO), help=argparse.SUPPRESS)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--install", action="store_true")
    ap.add_argument("--commit", action="store_true")
    args = ap.parse_args(argv)

    global CLAUDE_ROOT
    CLAUDE_ROOT = Path(args.claude_root).resolve()
    registry = load_registry(Path(args.registry))
    codex_root = Path(args.codex_root).resolve()
    names = args.names or list(registry)
    if args.changed_in:
        names = [n for n in names if n in changed_plugins(registry, args.changed_in)]
    unknown = [n for n in names if n not in registry]
    if unknown:
        print(f"codex-sync: không có trong registry: {', '.join(unknown)}", file=sys.stderr)
        return 2
    if not names:
        return 0
    if not codex_root.is_dir():
        print(f"codex-sync: không thấy checkout Codex {codex_root}", file=sys.stderr)
        return 2

    drift, problems, synced = False, [], {}
    for name in names:
        entry = registry[name]
        changes = []
        for sub in entry["paths"]:
            src, dst = CLAUDE_ROOT / entry["claude"] / sub, codex_root / entry["codex"] / sub
            origin = f"{entry['claude']}/{sub}"
            actions = plan(src, dst, origin)
            changes += [f"{a} {sub}/{rel}" for a, rel in actions]
            if actions and not args.check:
                apply(src, dst, actions, origin)
        manifest, want, have = manifest_versions(entry, codex_root)
        if want != have:
            changes.append(f"version {have} -> {want}")
            if not args.check:
                set_version(manifest, want)
        package_changed = bool(changes)  # skills or version: Codex must reinstall
        file_changes, file_errors = sync_files(entry, codex_root, write=not args.check)
        changes += file_changes
        problems += [f"{name}: {e}" for e in file_errors]
        drift |= bool(changes)
        print(f"codex-sync {name}: " + ("; ".join(changes) if changes else "đã khớp"))
        if args.check:
            continue
        synced[name] = entry
        if args.install and package_changed:
            err = install(name, entry, codex_root, want)
            if err:
                problems.append(f"{name}: {err}")
            else:
                print(f"codex-sync {name}: đã cài lại Codex {want}, cache khớp nguồn")
    if args.commit and synced and not args.check:
        rev = subprocess.run(["git", "-C", str(REPO), "rev-parse", "--short", "HEAD"],
                             capture_output=True, text=True).stdout.strip()
        print("codex-sync: " + commit(codex_root, synced, rev))
    for p in problems:
        print(f"codex-sync LỖI {p}", file=sys.stderr)
    if problems:
        return 1
    return 1 if (args.check and drift) else 0


if __name__ == "__main__":
    sys.exit(main())
