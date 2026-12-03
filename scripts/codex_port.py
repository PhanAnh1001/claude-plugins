"""Helpers for codex_sync.py: the generated-copy note and "port" mode.

Port mode is for Codex packages that are adapted ports of a Claude plugin
(different paths, `$skill` syntax, Codex-only hooks and scripts). Plain mirroring
would erase those adaptations, so each file is merged three ways:

  base   = the Claude source at the commit the Codex copy was last synced from
           (recorded in <codex marketplace dir>/.codex-sync-base)
  ours   = the Codex copy as it is now
  theirs = the Claude source at HEAD

Before merging, Markdown in base and theirs goes through the entry's "rewrite"
rules (regex, for mechanical adaptations such as ${CLAUDE_PLUGIN_ROOT}), every
SKILL.md gets the entry's "preamble" paragraph after its frontmatter, and all
three get the port note, so only real content changes are compared. Rules per file:
theirs unchanged -> keep ours; ours unchanged -> take theirs (add/update/delete);
ours dropped a file the source still has -> stays dropped; otherwise
`git merge-file`. Any conflict stops the sync for that plugin.
"""
from __future__ import annotations

import re
import subprocess
import tempfile
from pathlib import Path

COMMENT = {".md": ("<!-- ", " -->"), ".py": ("# ", ""), ".sh": ("# ", ""),
           ".js": ("// ", ""), ".mjs": ("// ", "")}
FRONTMATTER = re.compile(r"\A---\n.*?\n---\n", re.S)
PORT_NOTE = ("Bản port tự động từ claude-plugins: {origin}. Phần chung sửa ở nguồn đó; "
             "chỉ sửa ở đây phần riêng cho Codex.")
DESCRIPTION_MAX = 1024  # Codex skips a skill whose description is longer
NAME_MAX = 64


def annotate(data: bytes, suffix: str, note: str) -> bytes:
    """Insert one comment line holding note (idempotent; unknown types unchanged)."""
    style = COMMENT.get(suffix)
    if style is None:
        return data
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return data
    line = f"{style[0]}{note}{style[1]}\n"
    if line in text:
        return data
    if suffix == ".md":
        head = FRONTMATTER.match(text)
        if head:
            return (text[: head.end()] + "\n" + line + text[head.end():]).encode()
        return (line + "\n" + text).encode()
    if text.startswith("#!"):
        first, _, rest = text.partition("\n")
        return f"{first}\n{line}{rest}".encode()
    return (line + text).encode()


def add_preamble(data: bytes, preamble: str) -> bytes:
    """Insert preamble after the SKILL.md frontmatter and its blank line (idempotent)."""
    text = data.decode("utf-8")
    head = FRONTMATTER.match(text)
    if not preamble or preamble in text or not head:
        return data
    at = head.end() + (1 if text[head.end():head.end() + 1] == "\n" else 0)
    return (text[:at] + preamble + "\n\n\n" + text[at:]).encode()


def rewrite(data: bytes, rules: list[list[str]]) -> bytes:
    if not rules:
        return data
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return data
    for pattern, repl in rules:
        text = re.sub(pattern, repl, text)
    return text.encode()


def git_tree(repo: Path, rev: str, prefix: str) -> dict[str, bytes]:
    """Files under prefix at rev, keyed by path relative to prefix."""
    names = subprocess.run(["git", "-C", str(repo), "ls-tree", "-r", "--name-only", rev, "--", prefix],
                           capture_output=True, text=True, check=True).stdout.splitlines()
    out = {}
    for name in names:
        rel = name[len(prefix) + 1:]
        if "__pycache__" in rel.split("/") or rel.endswith(".pyc"):
            continue
        out[rel] = subprocess.run(["git", "-C", str(repo), "show", f"{rev}:{name}"],
                                  capture_output=True, check=True).stdout
    return out


def merge3(ours: bytes, base: bytes, theirs: bytes, rel: str) -> tuple[bytes, bool]:
    """git merge-file; returns (result, conflicted)."""
    with tempfile.TemporaryDirectory() as tmp:
        paths = []
        for label, data in (("ours", ours), ("base", base), ("theirs", theirs)):
            p = Path(tmp) / label
            p.write_bytes(data)
            paths.append(str(p))
        res = subprocess.run(["git", "merge-file", "-p", "-L", f"codex/{rel}", "-L", "base",
                              "-L", f"claude/{rel}", *paths], capture_output=True)
    if res.returncode < 0 or res.returncode > 127:
        raise RuntimeError(f"git merge-file lỗi ở {rel}")
    return res.stdout, res.returncode != 0


def port_tree(base: dict[str, bytes], ours: dict[str, bytes], theirs: dict[str, bytes],
              origin: str, rules: list[list[str]], preamble: str = ""):
    """Return (result, conflicts, notes). result maps rel -> bytes or None (delete)."""
    def prep(rel: str, data: bytes | None, rewrite_it: bool) -> bytes | None:
        if data is None:
            return None
        if rewrite_it and rel.endswith(".md"):
            data = rewrite(data, rules)
        if rel.endswith("SKILL.md"):
            data = add_preamble(data, preamble)
        return annotate(data, Path(rel).suffix, PORT_NOTE.format(origin=f"{origin}/{rel}"))

    result, conflicts, notes = {}, [], []
    for rel in sorted(set(base) | set(ours) | set(theirs)):
        if rel not in base and rel not in theirs:
            continue  # Codex-only file: not ours to touch
        b = prep(rel, base.get(rel), True)
        o = prep(rel, ours.get(rel), False)
        t = prep(rel, theirs.get(rel), True)
        if t == o or b == t:
            new = o
        elif b == o:
            new = t
            if b is None:
                notes.append(f"file mới từ nguồn, rà phần riêng Codex: {rel}")
        elif o is None and b is not None:
            notes.append(f"Codex đã bỏ file này, nguồn có đổi: {rel}")
            new = None
        elif b is None or o is None or t is None:
            conflicts.append(rel)
            continue
        else:
            new, conflicted = merge3(o, b, t, rel)
            if conflicted:
                conflicts.append(rel)
        if new != ours.get(rel):
            result[rel] = new
    return result, conflicts, notes


def check_skills(root: Path) -> list[str]:
    """Problems that make Codex skip a skill: missing name/description or too long."""
    problems = []
    for skill in sorted(root.glob("**/SKILL.md")):
        text = skill.read_text(encoding="utf-8")
        head = FRONTMATTER.match(text)
        fields = dict(re.findall(r"^(name|description):\s*(.*)$", head.group(0), re.M)) if head else {}
        rel = skill.relative_to(root).as_posix()
        if not fields.get("name") or not fields.get("description"):
            problems.append(f"{rel}: thiếu name hoặc description")
            continue
        if len(fields["name"]) > NAME_MAX:
            problems.append(f"{rel}: name dài {len(fields['name'])} > {NAME_MAX}")
        if len(fields["description"]) > DESCRIPTION_MAX:
            problems.append(f"{rel}: description dài {len(fields['description'])} > {DESCRIPTION_MAX}")
    return problems
