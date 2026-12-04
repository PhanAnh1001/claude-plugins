"""Offline CLI fixtures shared by the collector and ledger tests."""

import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

DAILY = Path(__file__).resolve().parents[1] / "plugins/signal-listening/skills/daily-listening"
SCRIPTS = DAILY / "scripts"
DAY = "2026-12-04"


class ProjectTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.save(".claude/signal-listening.json", {"name": "fixture", "cache_dir": "cache"})
        self.save("docs/topic/overview/README.md", "# Branch\n")
        self.save("docs/decisions.md", '# Decisions\n\n## Summary\n\nText.\n\n## Details\n\n'
                  '### D1 Pilot\n<a id="d1"></a>\n\n<!-- signal-listening:log:D1:begin -->\n'
                  '<!-- signal-listening:log:D1:end -->\n')
        self.save("docs/sources/queries.json", (DAILY / "templates/queries.example.json").read_text())

    def save(self, path, value):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(value if isinstance(value, str) else json.dumps(value), encoding="utf-8")
        return target

    def cli(self, script, *args, data=None, expected=0):
        result = subprocess.run([sys.executable, "-B", "-I", str(SCRIPTS / f"{script}.py"), *args],
                                cwd=self.root, text=True, capture_output=True, timeout=15,
                                input=json.dumps(data) if data is not None else None)
        self.assertEqual(result.returncode, expected, result.stderr)
        return result
