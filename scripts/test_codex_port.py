"""Narrow tests for the port-mode three-way merge in codex_port.py."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import codex_port as cp  # noqa: E402

RULES = [[r"\$\{CLAUDE_PLUGIN_ROOT\}", "${DEV_WORKFLOW_ROOT}"]]
BASE = b"line1\nrun ${CLAUDE_PLUGIN_ROOT}/dw\nline3\nline4\nline5\n"


def port(base, ours, theirs):
    return cp.port_tree(base, ours, theirs, "p/skills", RULES)


def test_keeps_codex_adaptation_and_takes_source_change():
    ours = {"a.txt": b"line1\nrun ${DEV_WORKFLOW_ROOT}/dw\nCodex only\nline4\nline5\n"}
    theirs = {"a.txt": BASE.replace(b"line5", b"line5 changed")}
    result, conflicts, _ = port({"a.txt": BASE}, ours, theirs)
    assert not conflicts
    assert result["a.txt"] == b"line1\nrun ${DEV_WORKFLOW_ROOT}/dw\nCodex only\nline4\nline5 changed\n"


def test_new_source_file_is_rewritten_noted_and_added():
    theirs = {"new/SKILL.md": b"---\nname: n\ndescription: d\n---\nuse ${CLAUDE_PLUGIN_ROOT}/x\n"}
    result, conflicts, notes = port({}, {}, theirs)
    text = result["new/SKILL.md"].decode()
    assert not conflicts and "${DEV_WORKFLOW_ROOT}/x" in text and "Bản port tự động" in text
    assert any("new/SKILL.md" in n for n in notes)


def test_dropped_file_stays_dropped():
    result, conflicts, notes = port({"old.sh": b"a\n"}, {}, {"old.sh": b"b\n"})
    assert not conflicts and "old.sh" not in result and any("bỏ file" in n for n in notes)


def test_same_line_changed_on_both_sides_conflicts():
    ours = {"a.txt": BASE.replace(b"line3", b"codex line3")}
    theirs = {"a.txt": BASE.replace(b"line3", b"claude line3")}
    result, conflicts, _ = port({"a.txt": BASE}, ours, theirs)
    assert conflicts == ["a.txt"] and b"<<<<<<<" in result["a.txt"]


def test_unchanged_source_keeps_codex_only_files():
    result, conflicts, _ = port({"a.txt": BASE}, {"a.txt": BASE, "codex.py": b"x = 1\n"}, {"a.txt": BASE})
    assert not conflicts
    assert "codex.py" not in result


def test_check_skills_flags_long_description(tmp_path):
    (tmp_path / "s").mkdir()
    (tmp_path / "s/SKILL.md").write_text("---\nname: s\ndescription: " + "x" * 1025 + "\n---\n")
    assert cp.check_skills(tmp_path) == ["s/SKILL.md: description dài 1025 > 1024"]
