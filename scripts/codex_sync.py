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
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import codex_port  # noqa: E402  (sibling module; -I drops the script dir from sys.path)

REPO = Path(__file__).resolve().parents[1]
REGISTRY = REPO / "scripts" / "codex-sync.json"
CLAUDE_ROOT = REPO  # overridable for tests (--claude-root)
SKIP = {"__pycache__", ".pytest_cache", ".DS_Store", ".ruff_cache"}
BASE_FILE = ".codex-sync-base"  # port mode: Claude commit the Codex copy was synced from
NOTE = "Bản sinh tự động từ claude-plugins: {origin}. Sửa ở nguồn đó, không sửa bản này."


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
    if origin is None:
        return data
    return codex_port.annotate(data, path.suffix, NOTE.format(origin=origin))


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
            if any(f.startswith(tuple(d + "/" for d in [e["claude"], *e.get("port_dirs", {})]))
                   or f in e.get("files", {}) for f in out)]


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
        if e.get("mode") == "port":
            paths.append(str(Path(e["codex"]).parent.parent / BASE_FILE))
            paths += list(e.get("port_dirs", {}).values())
    git = ["git", "-C", str(codex_root)]
    subprocess.run(git + ["add", "--", *paths], check=True)
    if subprocess.run(git + ["diff", "--cached", "--quiet", "--", *paths]).returncode == 0:
        return "không có gì để commit"
    msg = f"chore({','.join(entries)}): đồng bộ từ claude-plugins {rev}"
    subprocess.run(git + ["commit", "-q", "-m", msg, "--", *paths], check=True)
    return msg


def mirror_entry(entry: dict, codex_root: Path, write: bool) -> list[str]:
    changes = []
    for sub in entry["paths"]:
        src, dst = CLAUDE_ROOT / entry["claude"] / sub, codex_root / entry["codex"] / sub
        origin = f"{entry['claude']}/{sub}"
        actions = plan(src, dst, origin)
        changes += [f"{a} {sub}/{rel}" for a, rel in actions]
        if actions and write:
            apply(src, dst, actions, origin)
    return changes


def head_sha() -> str:
    return subprocess.run(["git", "-C", str(CLAUDE_ROOT), "rev-parse", "HEAD"],
                          capture_output=True, text=True, check=True).stdout.strip()


def port_entry(entry: dict, codex_root: Path, write: bool, keep_conflicts: bool):
    """Three-way merge (see codex_port). Returns (changes, conflicts, notes, new_base or None)."""
    base_path = codex_root / Path(entry["codex"]).parent.parent / BASE_FILE
    if not base_path.is_file():
        raise RuntimeError(f"thiếu {base_path}; đặt mốc bằng --set-base <sha>")
    base_sha, head = base_path.read_text().strip(), head_sha()
    changes, conflicts, notes, pending = [], [], [], []
    pairs = [(f"{entry['claude']}/{sub}", f"{entry['codex']}/{sub}") for sub in entry["paths"]]
    for prefix, codex_dir in pairs + list(entry.get("port_dirs", {}).items()):
        sub = codex_dir
        dst = codex_root / codex_dir
        ours = {rel: p.read_bytes() for rel, p in files_under(dst).items()}
        result, c, n = codex_port.port_tree(codex_port.git_tree(CLAUDE_ROOT, base_sha, prefix), ours,
                                            codex_port.git_tree(CLAUDE_ROOT, "HEAD", prefix),
                                            prefix, entry.get("rewrite", []), entry.get("preamble", ""))
        conflicts += [f"{sub}/{r}" for r in c]
        notes += [f"{sub}/{x}" if ":" not in x else x.replace(": ", f": {sub}/") for x in n]
        changes += [("delete" if v is None else "port") + f" {sub}/{rel}" for rel, v in result.items()]
        pending.append((dst, CLAUDE_ROOT / prefix, result))
    if write and (not conflicts or keep_conflicts):
        for dst, src, result in pending:
            for rel, data in result.items():
                target = dst / rel
                if data is None:
                    target.unlink()
                    continue
                is_new = not target.exists()
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
                if is_new and (src / rel).exists():
                    shutil.copymode(src / rel, target)
    new_base = None
    if not conflicts and base_sha != head:
        new_base = head
        if write:
            base_path.write_text(head + "\n")
    return changes, conflicts, notes, new_base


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
    ap.add_argument("--set-base", metavar="SHA", help="port mode: record SHA as the synced Claude commit")
    ap.add_argument("--keep-conflicts", action="store_true",
                    help="port mode: write files with conflict markers for manual resolution")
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
    if args.set_base:
        sha = subprocess.run(["git", "-C", str(CLAUDE_ROOT), "rev-parse", "--verify", args.set_base + "^{commit}"],
                             capture_output=True, text=True, check=True).stdout.strip()
        for name in names:
            path = codex_root / Path(registry[name]["codex"]).parent.parent / BASE_FILE
            path.write_text(sha + "\n")
            print(f"codex-sync {name}: mốc đồng bộ = {sha[:7]}")
        return 0

    drift, problems, synced = False, [], {}
    for name in names:
        entry = registry[name]
        write = not args.check
        conflicts, notes, new_base = [], [], None
        try:
            if entry.get("mode") == "port":
                changes, conflicts, notes, new_base = port_entry(entry, codex_root, write, args.keep_conflicts)
            else:
                changes = mirror_entry(entry, codex_root, write)
        except (RuntimeError, subprocess.CalledProcessError, OSError) as exc:
            problems.append(f"{name}: {exc}")
            continue
        if conflicts:
            drift = True
            how = "đã ghi file kèm dấu xung đột" if args.keep_conflicts and write else "chưa ghi gì"
            problems.append(f"{name}: xung đột cần port tay ({how}): {', '.join(conflicts)}. Sửa xong chạy "
                            f"--set-base HEAD rồi --install --commit")
            continue
        manifest, want, have = manifest_versions(entry, codex_root)
        if want != have:
            changes.append(f"version {have} -> {want}")
            if write:
                set_version(manifest, want)
        package_changed = bool(changes)  # content or version: Codex must reinstall
        file_changes, file_errors = sync_files(entry, codex_root, write=write)
        changes += file_changes
        problems += [f"{name}: {e}" for e in file_errors]
        drift |= bool(changes)
        if new_base:
            changes.append(f"mốc -> {new_base[:7]}")
        print(f"codex-sync {name}: " + ("; ".join(changes) if changes else "đã khớp"))
        for note in notes:
            print(f"codex-sync {name}: lưu ý {note}")
        if args.check:
            continue
        skill_problems = codex_port.check_skills(codex_root / entry["codex"])
        if skill_problems:
            problems += [f"{name}: Codex sẽ bỏ qua skill {p}" for p in skill_problems]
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
