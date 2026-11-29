"""hand-ext profile on temporary configuration only."""
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugins/hybrid-hands/lib"))
from hand_ext.cli import main


class ProfileCmdTest(unittest.TestCase):
    def test_set_show_and_missing(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(
                "os.environ", {"HOME": tmp, "HYBRID_HANDS_CONFIG": str(Path(tmp) / "absent.json")}, clear=True):
            path = Path(tmp) / ".claude/hybrid-hands.json"
            path.parent.mkdir()
            path.write_text(json.dumps({"side_session": {"codex_effort": "xhigh"}}))
            with redirect_stderr(io.StringIO()):
                self.assertEqual(main(["profile", "--cwd", tmp]), 2)
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(["profile", "set", "hybrid", "--cwd", tmp]), 0)
            self.assertEqual(json.loads(path.read_text()),
                             {"side_session": {"codex_effort": "xhigh"}, "profile": "hybrid"})
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(main(["profile", "--cwd", tmp, "--json"]), 0)
            data = json.loads(out.getvalue())
            self.assertEqual((data["profile"], data["source"]), ("hybrid", "repo"))
            self.assertIn("super", data["roles"])
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                main(["profile", "set", "bogus", "--cwd", tmp])
            self.assertEqual(json.loads(path.read_text())["profile"], "hybrid")

    def test_set_with_account_and_session_profile(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / ".claude/hybrid-hands.json"
            path.parent.mkdir()
            base = {"HOME": tmp, "HYBRID_HANDS_CONFIG": str(Path(tmp) / "absent.json"),
                    "HYBRID_HANDS_STATE_DIR": str(Path(tmp) / "state"), "CLAUDECODE": "1"}

            def run(argv, sid="s1"):
                out = io.StringIO()
                with mock.patch.dict("os.environ", {**base, "CLAUDE_CODE_SESSION_ID": sid}, clear=True), \
                        redirect_stdout(out), redirect_stderr(io.StringIO()):
                    return main(argv + ["--cwd", tmp]), out.getvalue()
            self.assertEqual(run(["profile", "set", "claude-mono", "v2"])[0], 0)
            self.assertEqual(json.loads(path.read_text())["profile"], "claude-mono-v2")
            run(["profile", "set", "claude-mono", "v1"])
            code, out = run(["profile", "session", "gpt-mono"])
            self.assertEqual(code, 0)
            self.assertIn("profile phiên = gpt-mono (claude-s1)", out)
            self.assertIn("config: claude-mono [repo]", out)
            data = json.loads(run(["profile", "--json"])[1])
            self.assertEqual((data["profile"], data["source"], data["config_profile"], data["session_key"]),
                             ("gpt-mono", "session", "claude-mono", "claude-s1"))
            self.assertEqual(json.loads(run(["profile", "--json"], sid="s2")[1])["source"], "repo")
            self.assertIn("profile phiên: gpt-mono", run(["profile", "session"])[1])
            self.assertEqual(run(["profile", "session", "--clear"])[0], 0)
            self.assertEqual(json.loads(run(["profile", "--json"])[1])["profile"], "claude-mono")
            self.assertEqual(json.loads(path.read_text())["profile"], "claude-mono")
            self.assertEqual(run(["profile", "session", "hybrid"], sid="bad/id")[0], 2)
            self.assertFalse(any((Path(tmp) / "state/session-profiles").glob("*.json")))

    def test_target_and_gpt_session_preserve_configuration(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / '.claude/hybrid-hands.json'
            path.parent.mkdir()
            path.write_text(json.dumps({'profile': 'claude-mono', 'profiles': {
                'gpt-mono': {'brain': {'effort': 'medium'}},
                'gpt-mono-v1.1': {'brain': {'effort': 'xhigh'}}}}))
            env = {'HOME': tmp, 'HYBRID_HANDS_CONFIG': str(root / 'none.json'),
                   'HYBRID_HANDS_STATE_DIR': str(root / 'state'),
                   'CODEX_THREAD_ID': 'test-gpt', 'CODEX_CI': '1'}
            def run(*args):
                out = io.StringIO()
                with mock.patch.dict('os.environ', env, clear=True), redirect_stdout(out):
                    code = main(['profile', *args, '--cwd', tmp])
                self.assertEqual(code, 0)
                return out.getvalue()
            run('session', 'gpt-mono-v1.1')
            current = json.loads(run('--json'))
            self.assertEqual(current['profile'], 'gpt-mono-v1.1')
            self.assertEqual(current['source'], 'session')
            self.assertEqual(current['roles']['code']['model'], 'gpt-6.2-sol')
            self.assertEqual(current['roles']['code']['effort'], 'medium')
            before = {p: p.read_bytes() for p in root.rglob('*.json')}
            for name, canonical, model, effort in [
                ('gpt-mono-v1.0', 'gpt-mono', 'gpt-6.1-sol', 'medium'),
                ('gpt-mono-v1.1', 'gpt-mono-v1.1', 'gpt-6.2-sol', 'xhigh')]:
                data = json.loads(run('--target', name, '--json'))
                self.assertEqual(data['profile'], canonical)
                self.assertEqual(data['config_profile'], 'claude-mono')
                self.assertEqual(data['source'], 'target')
                self.assertEqual(data['roles']['brain']['model'], model)
                self.assertEqual(data['roles']['brain']['effort'], effort)
            self.assertEqual({p: p.read_bytes() for p in root.rglob('*.json')}, before)
            run('set', 'gpt-mono-v1.0')
            self.assertEqual(json.loads(path.read_text())['profile'], 'gpt-mono')


    def test_pick_target_keeps_caller_account_check_and_guard(self):
        import argparse
        from types import SimpleNamespace
        from hand_ext.profile_cmd import pick_role
        with tempfile.TemporaryDirectory() as tmp:
            env = {'HOME': tmp, 'HYBRID_HANDS_CONFIG': str(Path(tmp) / 'none.json'),
                   'CODEX_THREAD_ID': 'caller', 'CODEX_CI': '1'}
            args = argparse.Namespace(cwd=tmp, target='gpt-mono-v1.1', role='code', tier=None, json=True)
            with mock.patch.dict('os.environ', env, clear=True), \
                    mock.patch('hand_ext.profile_cmd._day_guard', return_value=None), \
                    mock.patch('hand_ext.native.role_native', return_value=(False, 'caller account different')) as native:
                out = io.StringIO()
                with redirect_stdout(out):
                    self.assertEqual(pick_role(SimpleNamespace(root=Path(tmp)), args), 0)
                effective, spec, caller = native.call_args.args
                self.assertEqual(effective['profile'], 'gpt-mono-v1.1')
                self.assertEqual(spec['model'], 'gpt-6.2-sol')
                self.assertEqual(caller['CODEX_THREAD_ID'], 'caller')
                self.assertFalse(json.loads(out.getvalue())['native'])
            with mock.patch.dict('os.environ', env, clear=True), \
                    mock.patch('hand_ext.profile_cmd._day_guard', return_value='guard blocked'), \
                    mock.patch('hand_ext.native.role_native') as native, redirect_stdout(io.StringIO()):
                self.assertNotEqual(pick_role(SimpleNamespace(root=Path(tmp)), args), 0)
                native.assert_not_called()


if __name__ == "__main__":
    unittest.main()
