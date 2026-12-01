"""Check skill evidence in structured hand CLI events, without copying log content."""
from __future__ import annotations

import json
import re
import shlex
from pathlib import Path

from .constants import EVENTS_FILE
from .skill_map import BRIEF_FIELD, SKILL_NAME

HEADER = re.compile(rf"(?m)^[ \t]*(?:[-*] +)?(?:\*\*)?{BRIEF_FIELD}(?:\*\*)?:(?:\*\*)?[ \t]*(.*)$")
SKILL_FILE = re.compile(r"(?:^|/)skills/([a-zA-Z0-9][a-zA-Z0-9_.-]*)/SKILL\.md\Z")
SHELL_WRAPPERS = {"bash", "sh", "zsh"}
AUDIT_FIELD = "skill_check"


def _file_skill(path: object) -> str:
    match = SKILL_FILE.search(path) if isinstance(path, str) else None
    return match[1] if match else ""


def _claude_skill(block: dict) -> str:
    inputs = block.get("input")
    if not isinstance(inputs, dict):
        return ""
    if block.get("name") == "Skill":
        name = inputs.get("skill")
        return name if isinstance(name, str) and SKILL_NAME.fullmatch(name) else ""
    if block.get("name") == "Read" and not {"offset", "limit"} & inputs.keys():
        return _file_skill(inputs.get("file_path"))
    return ""


def _codex_skill(event: dict) -> str:
    item = event.get("item")
    if not (event.get("type") == "item.completed" and isinstance(item, dict)
            and item.get("type") == "command_execution" and item.get("status") == "completed"
            and item.get("exit_code") == 0 and isinstance(item.get("command"), str)):
        return ""
    try:
        argv = shlex.split(item["command"])
        if len(argv) == 3 and Path(argv[0]).name in SHELL_WRAPPERS and argv[1] in ("-c", "-lc"):
            argv = shlex.split(argv[2])
    except ValueError:
        return ""
    if len(argv) == 3 and argv[1] == "--":
        argv.pop(1)
    if (len(argv) == 2 and argv[0] in ("cat", "/bin/cat") and not argv[1].startswith("#")
            and not re.search(r"[`$*?\[\]<>;|&()\n]", argv[1])):
        return _file_skill(argv[1])
    return ""


def _loaded_skills(path: Path) -> set[str]:
    loaded: set[str] = set()
    pending: dict[str, str] = {}
    try:
        with path.open(encoding="utf-8", errors="replace") as stream:
            for line in stream:
                try:
                    event = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(event, dict):
                    continue
                if name := _codex_skill(event):
                    loaded.add(name)
                message = event.get("message")
                blocks = message.get("content") if isinstance(message, dict) else None
                if not isinstance(blocks, list):
                    continue
                for block in blocks:
                    if not isinstance(block, dict):
                        continue
                    if (event.get("type") == "assistant" and block.get("type") == "tool_use"
                            and isinstance(block.get("id"), str) and (name := _claude_skill(block))):
                        pending[block["id"]] = name
                    if (event.get("type") == "user" and block.get("type") == "tool_result"
                            and isinstance(block.get("tool_use_id"), str)):
                        name = pending.pop(block["tool_use_id"], "")
                        if name and not block.get("is_error"):
                            loaded.add(name)
    except OSError:
        pass  # Unavailable evidence leaves the requirements unverified.
    return loaded


def check_skills(brief: str, run_dir: Path) -> dict:
    fields = HEADER.findall(brief)
    if not fields:
        return {}
    raw_names = [part.strip().strip("`") for field in fields for part in field.split(",")]
    required = list(dict.fromkeys(name for name in raw_names if SKILL_NAME.fullmatch(name)))
    invalid = any(not SKILL_NAME.fullmatch(name) for name in raw_names) and raw_names != ["KHÔNG"]
    loaded = _loaded_skills(run_dir / EVENTS_FILE) if required else set()
    loaded |= {name.rsplit(":", 1)[-1] for name in loaded}
    missing = [name for name in required if name not in loaded]
    return {"status": "warning" if missing or invalid else "ok", "required": required,
            "verified": [name for name in required if name in loaded], "missing": missing,
            "invalid_brief": invalid}


def skill_check_line(check: dict) -> str:
    if not check:
        return ""
    verified = ", ".join(check["verified"]) or "không có"
    line = f"Kiểm skill bắt buộc: đã xác minh {verified}."
    if check["missing"]:
        line += " Cảnh báo thiếu bằng chứng nạp: " + ", ".join(check["missing"]) + "."
    if check["invalid_brief"]:
        line += f" Cảnh báo mục {BRIEF_FIELD} sai định dạng."
    return line
