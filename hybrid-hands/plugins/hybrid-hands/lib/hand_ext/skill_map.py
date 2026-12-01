"""Render the repository's task-to-skill map for the brain."""
from __future__ import annotations

import json
import re
from pathlib import Path

SKILL_MAP_PATH = Path(".claude/skill-map.json")
SKILL_NAME = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*(?::[a-zA-Z0-9][a-zA-Z0-9_.-]*)*")
DEFAULT_SKILL_MAP: dict[str, dict] = {}  # No skill ships with every supported runtime.
BRIEF_FIELD = "SKILL BẮT BUỘC"


def skill_map_context(cwd: Path) -> str:
    cwd = cwd.resolve()
    root = next((path for path in (cwd, *cwd.parents) if (path / ".git").exists()), cwd)
    path = root / SKILL_MAP_PATH
    source = str(SKILL_MAP_PATH)
    try:
        rows = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(rows, dict) or not all(_valid_row(key, row) for key, row in rows.items()):
            raise ValueError("invalid skill map")
    except FileNotFoundError:
        rows, source = DEFAULT_SKILL_MAP, "mặc định plugin"
    except (OSError, ValueError):
        rows, source = DEFAULT_SKILL_MAP, f"mặc định plugin; cảnh báo: {source} không hợp lệ"
    lines = [f"Bảng skill bắt buộc theo loại việc ({source}):"]
    lines.extend(f"- {key} ({' '.join(row['description'].split())}): {', '.join(row['skills']) or 'KHÔNG'}"
                 for key, row in rows.items())
    if not rows:
        lines.append("- Không có skill mặc định cho mọi runtime.")
    lines.append(f"Brain gộp skill của mọi loại việc phù hợp vào mục {BRIEF_FIELD} của brief.")
    return "\n".join(lines)


def _valid_row(key: str, row: object) -> bool:
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", key) or not isinstance(row, dict):
        return False
    description, skills = row.get("description"), row.get("skills")
    return (isinstance(description, str) and bool(description.strip())
            and isinstance(skills, list)
            and all(isinstance(name, str) and SKILL_NAME.fullmatch(name) for name in skills))
