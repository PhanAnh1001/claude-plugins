"""Test new-agent-paseo bằng PATH giả: fake paseo và hand-ext ghi argv vào log, không gọi bản thật."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "plugins" / "hybrid-hands" / "bin" / "new-agent-paseo"
WORKSPACE_ID = "ws-1"
AGENT_ID = "agent-42"
ORIGINAL_CFG = {"profile": "hybrid", "other": {"keep": 1}}

FAKE_HAND_EXT = """#!/usr/bin/env python3
import json, os, sys
args = sys.argv[1:]
open(os.environ["FAKE_LOG"], "a").write("hand-ext " + " ".join(args) + "\\n")
root = args[args.index("--cwd") + 1]
if args[:2] == ["profile", "set"]:
    path = os.path.join(root, ".claude", "hybrid-hands.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    data = json.load(open(path)) if os.path.exists(path) else {}
    data["profile"] = args[2]
    json.dump(data, open(path, "w"))
elif args[0] == "pick":
    reason = os.environ.get("FAKE_NATIVE_REASON")
    print(json.dumps({"native": reason is None, "native_reason": reason or "native eligible"}))
elif args[0] == "profile":
    print(json.dumps({"roles": {"brain": {"provider": "codex", "account": "v1",
                                          "model": os.environ.get("FAKE_MODEL", "gpt-6.2-sol" if "gpt-mono-v1.1" in args else "gpt-6.1-sol"), "effort": "high"}}}))
"""

FAKE_PASEO = """#!/usr/bin/env python3
import json, os, sys
args = sys.argv[1:]
open(os.environ["FAKE_LOG"], "a").write("paseo " + " ".join(args) + "\\n")
if args[:2] == ["agent", "inspect"]:
    print(json.dumps({"ParentAgentId": None}))
elif args[:2] == ["workspace", "ls"]:
    print(json.dumps([{"workspaceId": "%s", "name": "main", "cwd": os.environ["FAKE_ROOT"], "background": False}]))
elif args[0] == "run":
    if os.environ.get("FAKE_RUN_EXIT"):
        sys.exit(int(os.environ["FAKE_RUN_EXIT"]))
    print("%s")
""" % (WORKSPACE_ID, AGENT_ID)


def _write_exec(path: Path, content: str) -> None:
    path.write_text(content)
    path.chmod(0o755)


@pytest.fixture
def env_setup(tmp_path: Path) -> tuple[dict[str, str], Path, Path]:
    root = tmp_path / "repo"
    root.mkdir()
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    (root / ".claude").mkdir()
    (root / ".claude" / "hybrid-hands.json").write_text(json.dumps(ORIGINAL_CFG))
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    _write_exec(bin_dir / "paseo", FAKE_PASEO)
    _write_exec(bin_dir / "hand-ext", FAKE_HAND_EXT)
    log = tmp_path / "calls.log"
    env = {k: v for k, v in os.environ.items() if k not in ("PASEO_AGENT_ID", "HAND_EXT")}
    env.update(PATH=f"{bin_dir}{os.pathsep}{env['PATH']}", FAKE_LOG=str(log),
               FAKE_ROOT=str(root.resolve()), HAND_EXT=str(bin_dir / "hand-ext"))
    return env, root, log


def _run(env: dict[str, str], root: Path, *args: str, script: Path = SCRIPT) -> subprocess.CompletedProcess[str]:
    return subprocess.run([str(script), "--cwd", str(root), *args], env=env, text=True, capture_output=True)


def _calls(log: Path, prefix: str) -> list[str]:
    return [line for line in log.read_text().splitlines() if line.startswith(prefix)] if log.exists() else []


def _cfg(root: Path) -> str:
    return (root / ".claude" / "hybrid-hands.json").read_text()


def test_gpt_brain_writes_profile_and_runs_paseo(env_setup) -> None:
    env, root, log = env_setup
    result = _run(env, root, "--brain", "gpt-v1")
    assert result.returncode == 0, result.stderr
    cfg = json.loads(_cfg(root))
    assert cfg["profile"] == "gpt-mono"
    assert cfg["ext_hand"]["native"] == {"claude": "auto", "codex": "auto"}
    assert cfg["other"] == {"keep": 1}
    [run_call] = _calls(log, "paseo run")
    assert "--provider codex/gpt-6.1-sol --thinking high --mode full-access" in run_call
    assert f"--workspace {WORKSPACE_ID}" in run_call
    assert not _calls(log, "paseo agent detach")


def test_claude_v2_brain_uses_opus_bypass(env_setup) -> None:
    env, root, log = env_setup
    assert _run(env, root, "--brain", "claude-v2").returncode == 0
    [run_call] = _calls(log, "paseo run")
    assert "--provider claude-v2/claude-opus-5-5" in run_call
    assert "--mode bypassPermissions" in run_call


def test_rollback_when_paseo_run_fails(env_setup) -> None:
    env, root, _ = env_setup
    before = _cfg(root)
    result = _run({**env, "FAKE_RUN_EXIT": "1"}, root, "--brain", "gpt-v1")
    assert result.returncode != 0
    assert _cfg(root) == before


def test_dry_run_changes_nothing(env_setup) -> None:
    env, root, log = env_setup
    before = _cfg(root)
    assert _run(env, root, "--brain", "claude-v1", "--dry-run").returncode == 0
    assert _cfg(root) == before
    assert not _calls(log, "paseo run")


def test_symlink_uses_hand_ext_next_to_real_script(env_setup, tmp_path: Path) -> None:
    env, root, log = env_setup
    plugin_bin = tmp_path / "plugin-bin"
    plugin_bin.mkdir()
    shutil.copy2(SCRIPT, plugin_bin / "new-agent-paseo")
    _write_exec(plugin_bin / "hand-ext", FAKE_HAND_EXT)
    link_dir = tmp_path / "links"
    link_dir.mkdir()
    (link_dir / "ogb").symlink_to(plugin_bin / "new-agent-paseo")
    del env["HAND_EXT"]
    (tmp_path / "bin" / "hand-ext").unlink()  # hand-ext trên PATH không được dùng
    result = _run(env, root, "--brain", "sol", script=link_dir / "ogb")
    assert result.returncode == 0, result.stderr
    assert _calls(log, "hand-ext profile set gpt-mono")


def test_missing_brain_without_tty_lists_choices(env_setup) -> None:
    env, root, log = env_setup
    before = _cfg(root)
    result = subprocess.run([str(SCRIPT), "--cwd", str(root)], env=env, text=True,
                            capture_output=True, stdin=subprocess.DEVNULL)
    assert result.returncode != 0
    assert "gpt-v1" in result.stderr and "claude-v2" in result.stderr
    assert _cfg(root) == before
    assert not _calls(log, "paseo run")


def test_native_false_from_other_caller_provider_still_opens(env_setup) -> None:
    env, root, log = env_setup
    env = {**env, "FAKE_NATIVE_REASON": "caller provider unknown, ambiguous or different"}
    result = _run(env, root, "--brain", "gpt-v1")
    assert result.returncode == 0, result.stderr
    assert _calls(log, "paseo run")


def test_native_blocked_for_other_reason_rolls_back(env_setup) -> None:
    env, root, log = env_setup
    before = _cfg(root)
    result = _run({**env, "FAKE_NATIVE_REASON": "day guard blocked"}, root, "--brain", "gpt-v1")
    assert result.returncode != 0
    assert "day guard blocked" in result.stderr
    assert _cfg(root) == before
    assert not _calls(log, "paseo run")


def test_context_current_embeds_handoff_file(env_setup, tmp_path: Path) -> None:
    env, root, log = env_setup
    handoff = tmp_path / "handoff.md"
    handoff.write_text("Đang làm: tính năng X; việc tiếp theo: viết test Y")
    result = _run(env, root, "--brain", "gpt-v1", "--context", "current", "--context-file", str(handoff))
    assert result.returncode == 0, result.stderr
    text = log.read_text()
    assert "--- Bàn giao từ phiên trước ---" in text
    assert "viết test Y" in text
    assert "tiếp nối phiên" in text


def test_context_new_sends_no_handoff(env_setup) -> None:
    env, root, log = env_setup
    assert _run(env, root, "--brain", "claude-v1", "--context", "new").returncode == 0
    assert "Bàn giao từ phiên trước" not in log.read_text()


def test_context_current_without_file_fails_before_writing(env_setup) -> None:
    env, root, log = env_setup
    before = _cfg(root)
    result = _run(env, root, "--brain", "gpt-v1", "--context", "current")
    assert result.returncode != 0
    assert "--context-file" in result.stderr
    assert _cfg(root) == before
    assert not _calls(log, "paseo run")


@pytest.mark.parametrize("choice,profile,model", [
    ("gpt-v1.0", "gpt-mono", "gpt-6.1-sol"), ("gpt-v1", "gpt-mono", "gpt-6.1-sol"),
    ("gpt", "gpt-mono", "gpt-6.1-sol"), ("sol", "gpt-mono", "gpt-6.1-sol"),
    ("gpt-v1.1", "gpt-mono-v1.1", "gpt-6.2-sol")])
def test_versions_target_profile_prompt_title(env_setup, choice, profile, model):
    env, root, log = env_setup
    result = _run(env, root, "--brain", choice)
    assert result.returncode == 0, result.stderr
    assert json.loads(_cfg(root))["profile"] == profile
    [call] = _calls(log, "paseo run")
    assert f"codex/{model}" in call and f"profile {profile}" in call
    assert f"--title main brain gpt-v1." in call
    assert _calls(log, f"hand-ext profile --target {profile}")


@pytest.mark.parametrize("choice,profile,model", [("gpt-v1.0", "gpt-mono", "gpt-6.1-sol"),
                                                   ("gpt-v1.1", "gpt-mono-v1.1", "gpt-6.2-sol")])
def test_dry_run_resolves_target_without_writes(env_setup, choice, profile, model):
    env, root, log = env_setup
    before = _cfg(root)
    result = _run(env, root, "--brain", choice, "--dry-run")
    assert result.returncode == 0, result.stderr
    assert f"codex/{model}" in result.stdout
    assert _cfg(root) == before
    assert not _calls(log, "paseo run") and not _calls(log, "hand-ext profile set")
    assert _calls(log, f"hand-ext profile --target {profile}")


def test_v11_guard_block_rolls_back(env_setup):
    env, root, log = env_setup
    before = _cfg(root)
    result = _run({**env, "FAKE_MODEL": "gpt-6.2-sol", "FAKE_NATIVE_REASON": "guard blocked"}, root,
                  "--brain", "gpt-v1.1")
    assert result.returncode != 0
    assert _cfg(root) == before
    assert not _calls(log, "paseo run")


def test_v11_paseo_failure_restores_exact_config(env_setup):
    env, root, log = env_setup
    before = _cfg(root)
    result = _run({**env, "FAKE_RUN_EXIT": "1"}, root, "--brain", "gpt-v1.1")
    assert result.returncode != 0
    assert _cfg(root) == before


@pytest.mark.parametrize("choice,profile,model", [("gpt-v1.0", "gpt-mono", "gpt-6.1-sol"),
                                                   ("gpt-v1.1", "gpt-mono-v1.1", "gpt-6.2-sol")])
def test_real_target_dry_run_keeps_overrides_and_session(env_setup, choice, profile, model):
    env, root, log = env_setup
    path = root / '.claude/hybrid-hands.json'
    path.write_text(json.dumps({"profile": "claude-mono", "profiles": {
        profile: {"brain": {"effort": "xhigh"}}}}))
    state = root / 'state/session-profiles'
    state.mkdir(parents=True)
    session = state / 'codex-caller.json'
    session.write_text(json.dumps({"profile": "hybrid"}))
    env.update(HAND_EXT=str(SCRIPT.parent / 'hand-ext'), HOME=str(root),
               HYBRID_HANDS_CONFIG=str(root / 'absent.json'), HYBRID_HANDS_STATE_DIR=str(root / 'state'),
               CODEX_THREAD_ID='caller', CODEX_CI='1')
    before = path.read_bytes(), session.read_bytes()
    result = _run(env, root, '--brain', choice, '--dry-run')
    assert result.returncode == 0, result.stderr
    assert f'codex/{model}, thinking xhigh' in result.stdout
    assert (path.read_bytes(), session.read_bytes()) == before
    assert not _calls(log, 'paseo run')


def test_launcher_pick_passes_target_and_preserves_identity(env_setup):
    env, root, log = env_setup
    result = _run({**env, 'CODEX_THREAD_ID': 'caller'}, root, '--brain', 'gpt-v1.1')
    assert result.returncode == 0, result.stderr
    assert _calls(log, 'hand-ext pick --role code --target gpt-mono-v1.1')
    assert 'env -u CODEX_THREAD_ID' not in SCRIPT.read_text()
