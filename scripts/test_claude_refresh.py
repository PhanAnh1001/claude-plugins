"""Narrow tests for claude_refresh.py with a fake `claude` CLI (no real profiles touched)."""
import json
import os
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "claude_refresh.py"
FAKE = """#!/usr/bin/env python3
import json, os, sys
log = os.environ["FAKE_LOG"]
with open(log, "a") as fh:
    fh.write(json.dumps({"argv": sys.argv[1:], "cwd": os.getcwd(),
                         "profile": os.environ.get("CLAUDE_CONFIG_DIR")}) + "\\n")
if sys.argv[1:3] == ["plugin", "list"]:
    print(open(os.environ["FAKE_LIST"]).read())
elif sys.argv[1:3] == ["plugin", "update"]:
    print(json.dumps({"outcome": "ok", "newVersion": "0.2.0"}))
"""


def setup(tmp_path):
    repo = tmp_path / "repo"
    (repo / "demo/.claude-plugin").mkdir(parents=True)
    (repo / "demo/.claude-plugin/marketplace.json").write_text(json.dumps(
        {"name": "demo-local", "plugins": [{"name": "demo", "source": "./plugins/demo"}]}))
    (repo / "demo/plugins/demo/.claude-plugin").mkdir(parents=True)
    (repo / "demo/plugins/demo/.claude-plugin/plugin.json").write_text(json.dumps({"name": "demo", "version": "0.2.0"}))
    project = tmp_path / "project"
    project.mkdir()
    installs = [
        {"id": "demo@demo-local", "scope": "user", "version": "0.1.0"},
        {"id": "demo@demo-local", "scope": "project", "version": "0.1.0", "projectPath": str(project)},
        {"id": "demo@demo-local", "scope": "local", "version": "0.1.0", "projectPath": str(tmp_path / "gone")},
        {"id": "other@other-local", "scope": "user", "version": "9.0.0"},
    ]
    (tmp_path / "list.json").write_text(json.dumps(installs))
    fake = tmp_path / "claude"
    fake.write_text(FAKE)
    fake.chmod(0o755)
    env = dict(os.environ, FAKE_LOG=str(tmp_path / "log.jsonl"), FAKE_LIST=str(tmp_path / "list.json"))
    return repo, project, fake, env


def run(repo, fake, env, *extra):
    return subprocess.run([sys.executable, "-I", str(SCRIPT), "--repo", str(repo), "--claude-bin", str(fake),
                           *extra], capture_output=True, text=True, env=env, timeout=60)


def calls(tmp_path):
    return [json.loads(line) for line in (tmp_path / "log.jsonl").read_text().splitlines()]


def test_updates_outdated_installs_in_every_scope(tmp_path):
    repo, project, fake, env = setup(tmp_path)
    r = run(repo, fake, env, "--profile", "default", "--profile", str(tmp_path / "hand"))
    assert r.returncode == 0, r.stderr
    updates = [c for c in calls(tmp_path) if c["argv"][:2] == ["plugin", "update"]]
    assert len(updates) == 4  # user + project, in each of the two profiles; stale local skipped
    project_runs = [c for c in updates if "project" in c["argv"]]
    assert all(Path(c["cwd"]).resolve() == project.resolve() for c in project_runs)
    assert {c["profile"] for c in updates} == {None, str(tmp_path / "hand")}
    assert "bỏ qua 2 bản cài" in r.stdout
    assert not any("other@other-local" in c["argv"] for c in updates)


def test_dry_run_changes_nothing(tmp_path):
    repo, _, fake, env = setup(tmp_path)
    r = run(repo, fake, env, "--profile", "default", "--dry-run")
    assert r.returncode == 0 and "(dry-run)" in r.stdout
    assert [c["argv"][:2] for c in calls(tmp_path)] == [["plugin", "list"]]
