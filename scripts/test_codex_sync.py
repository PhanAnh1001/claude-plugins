"""Narrow tests for codex_sync.py on fake plugin trees (no Codex CLI, no real repos)."""
import json
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "codex_sync.py"


FM = "---\nname: a\ndescription: demo\n---\n"


def make_trees(tmp_path):
    claude, codex = tmp_path / "claude", tmp_path / "codex"
    c_plugin, x_plugin = claude / "demo/plugins/demo", codex / "demo/plugins/demo"
    (c_plugin / ".claude-plugin").mkdir(parents=True)
    (c_plugin / ".claude-plugin/plugin.json").write_text(json.dumps({"name": "demo", "version": "0.2.0"}))
    (c_plugin / "skills/a/scripts").mkdir(parents=True)
    (c_plugin / "skills/a/SKILL.md").write_text(FM + "new skill\n")
    (c_plugin / "skills/a/scripts/run.py").write_text("print(1)\n")
    (c_plugin / "skills/a/scripts/__pycache__").mkdir()
    (c_plugin / "skills/a/scripts/__pycache__/run.pyc").write_bytes(b"x")
    (x_plugin / ".codex-plugin").mkdir(parents=True)
    (x_plugin / ".codex-plugin/plugin.json").write_text(json.dumps({"name": "demo", "version": "0.1.0", "skills": "./skills/"}))
    (x_plugin / "skills/a").mkdir(parents=True)
    (x_plugin / "skills/a/SKILL.md").write_text("old skill\n")
    (x_plugin / "skills/stale.md").write_text("gone\n")
    registry = tmp_path / "reg.json"
    registry.write_text(json.dumps({"demo": {"claude": "demo/plugins/demo", "codex": "demo/plugins/demo",
                                             "paths": ["skills"], "marketplace": "demo-local"}}))
    return claude, codex, registry, x_plugin


def run(claude, codex, registry, *extra):
    return subprocess.run([sys.executable, "-I", str(SCRIPT), "--claude-root", str(claude),
                           "--codex-root", str(codex), "--registry", str(registry), *extra],
                          capture_output=True, text=True, timeout=60)


def test_check_reports_drift_without_writing(tmp_path):
    claude, codex, registry, x_plugin = make_trees(tmp_path)
    r = run(claude, codex, registry, "--check")
    assert r.returncode == 1
    assert "copy skills/a/SKILL.md" in r.stdout and "delete skills/stale.md" in r.stdout
    assert "version 0.1.0 -> 0.2.0" in r.stdout
    assert (x_plugin / "skills/a/SKILL.md").read_text() == "old skill\n"


def test_sync_mirrors_files_and_version(tmp_path):
    claude, codex, registry, x_plugin = make_trees(tmp_path)
    assert run(claude, codex, registry).returncode == 0
    note = "Bản sinh tự động từ claude-plugins: demo/plugins/demo/skills/a/SKILL.md."
    text = (x_plugin / "skills/a/SKILL.md").read_text()
    assert text.startswith(FM + f"\n<!-- {note}") and text.endswith(" -->\nnew skill\n")
    assert (x_plugin / "skills/a/scripts/run.py").read_text().startswith("# Bản sinh tự động")
    assert not (x_plugin / "skills/stale.md").exists()
    assert not (x_plugin / "skills/a/scripts/__pycache__").exists()
    manifest = json.loads((x_plugin / ".codex-plugin/plugin.json").read_text())
    assert manifest["version"] == "0.2.0" and manifest["skills"] == "./skills/"
    again = run(claude, codex, registry, "--check")
    assert again.returncode == 0 and "đã khớp" in again.stdout


def test_commit_only_synced_paths(tmp_path):
    claude, codex, registry, x_plugin = make_trees(tmp_path)
    git = ["git", "-C", str(codex)]
    subprocess.run(git + ["init", "-q"], check=True)
    subprocess.run(git + ["-c", "user.name=t", "-c", "user.email=t@t", "add", "."], check=True)
    subprocess.run(git + ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "init"], check=True)
    (codex / "demo/README.md").write_text("user draft\n")  # unrelated, must stay uncommitted
    subprocess.run(git + ["config", "user.name", "t"], check=True)
    subprocess.run(git + ["config", "user.email", "t@t"], check=True)
    r = run(claude, codex, registry, "--commit")
    assert r.returncode == 0, r.stderr
    assert "chore(demo)" in r.stdout
    status = subprocess.run(git + ["status", "--short"], capture_output=True, text=True).stdout
    assert status.strip() == "?? demo/README.md"


def test_note_after_frontmatter_and_shebang(tmp_path):
    claude, codex, registry, x_plugin = make_trees(tmp_path)
    skill = claude / "demo/plugins/demo/skills/a"
    (skill / "SKILL.md").write_text("---\nname: a\ndescription: d\n---\n\n# A\n")
    (skill / "scripts/run.py").write_text("#!/usr/bin/env python3\nprint(1)\n")
    (skill / "scripts/run.py").chmod(0o755)
    (skill / "data.json").write_text("{}\n")
    assert run(claude, codex, registry).returncode == 0
    md = (x_plugin / "skills/a/SKILL.md").read_text().splitlines()
    assert md[:5] == ["---", "name: a", "description: d", "---", ""] and md[5].startswith("<!-- Bản sinh tự động")
    assert md[6:] == ["", "# A"]
    py = (x_plugin / "skills/a/scripts/run.py")
    assert py.read_text().splitlines()[0] == "#!/usr/bin/env python3"
    assert py.read_text().splitlines()[1].startswith("# Bản sinh tự động") and py.stat().st_mode & 0o111
    assert (x_plugin / "skills/a/data.json").read_text() == "{}\n"


def test_files_mapping_copies_readme_with_note(tmp_path):
    claude, codex, registry, x_plugin = make_trees(tmp_path)
    (claude / "demo/README.codex.md").write_text("# demo (Codex)\n")
    reg = json.loads(registry.read_text())
    reg["demo"]["files"] = {"demo/README.codex.md": "demo/README.md"}
    registry.write_text(json.dumps(reg))
    assert run(claude, codex, registry).returncode == 0
    text = (codex / "demo/README.md").read_text()
    assert text.startswith("<!-- Bản sinh tự động từ claude-plugins: demo/README.codex.md.")
    assert text.endswith("\n\n# demo (Codex)\n")
    again = run(claude, codex, registry, "--check")
    assert again.returncode == 0 and "đã khớp" in again.stdout
