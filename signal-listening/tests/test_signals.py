"""Exercise effective revisions, scorecards, and non-destructive rendering and archival."""

import gzip
import json

from fixture import DAY, ProjectTest

OLD_DAY = "2026-01-02"


def signal(story, publisher, **changes):
    return {"date": DAY, "data_date": DAY, "branch": "topic/overview", "story": story,
            "title": "Pilot results", "claim": "A field test delivered results", "stage": "trial",
            "site": "lab", "evidence": "self-reported", "sources": [
                {"publisher": publisher, "url": "https://example.org/report", "date": DAY, "access": "public"}],
            "decisions": [{"id": "D1", "direction": "weakens", "note": "Confirm the sample"}], **changes}


class SignalTest(ProjectTest):
    def test_revision_query_and_scorecard_use_effective_distinct_stories(self):
        inputs = [signal("first-pilot", "First"), signal("first-pilot", "First"),
                  signal("second-pilot", "Second")]
        ids = self.cli("signals", "add", "--file", "-", data=inputs).stdout.splitlines()
        self.assertEqual(ids, ["s-20261204-01", "s-20261204-02", "s-20261204-03"])
        self.assertEqual(self.cli("signals", "check").stdout.strip(), "OK")
        self.cli("signals", "query", "--text", "field test")
        self.cli("signals", "add", "--file", "-", data={"id": ids[0], "title": "Revised pilot"})
        matches = json.loads(self.cli("signals", "query", "--text", "revised", "--decision", "D1").stdout)
        self.assertEqual([(row["id"], row["rev"]) for row in matches], [(ids[0], 2)])
        result = self.cli("signals", "scorecard", "--date", DAY, "--write")
        card = json.loads(result.stdout)["decisions"]["D1"]
        self.assertEqual(card["windows"]["30"]["weakens"]["self-reported"], 2)
        self.assertTrue(card["review_needed"])

    def test_render_preserves_notes_and_archive_preserves_candidates(self):
        original = self.save(f"cache/daily/{OLD_DAY}/candidates.json", {
            "date": OLD_DAY, "items": [{"id": "candidate-1", "source": "news", "query_id": ["field-trials"]}],
        })
        done = self.save(f"cache/daily/{OLD_DAY}/done.json", {"finished": True})
        saved = original.read_bytes()
        self.save("cache/state.json", {"seen": {"prior": "2000-01-01"}})
        self.cli("signals", "add", "--file", "-", data=signal("first-pilot", "First",
                                                               candidate_ids=["candidate-1"]))
        self.cli("signals", "render", "daily", "--date", DAY)
        page = self.root / f"docs/updates/2026/12/{DAY}.md"
        marker = "<!-- signal-listening:notes:begin -->\n"
        page.write_text(page.read_text().replace(marker, marker + "Nhận định do người viết.\n"), encoding="utf-8")
        self.cli("signals", "render", "daily", "--date", DAY)
        self.assertIn(marker + "Nhận định do người viết.\n<!-- signal-listening:notes:end -->", page.read_text())
        self.assertIn("../../../decisions.md#d1", page.read_text())
        archived = self.cli("collect", "archive-raw", "--before-days", "0")
        self.assertEqual(json.loads(archived.stdout)["files"], 1)
        self.assertFalse(original.exists())
        self.assertTrue(done.exists())
        self.assertEqual(gzip.decompress(original.with_suffix(".json.gz").read_bytes()), saved)
        self.cli("collect", "mark-seen", "--date", OLD_DAY)
        state = json.loads((self.root / "cache/state.json").read_text())
        self.assertEqual(state["seen"], {"prior": "2000-01-01", "candidate-1": OLD_DAY})
        stats = json.loads(self.cli("signals", "source-stats", "--since", OLD_DAY, "--until", OLD_DAY).stdout)
        self.assertEqual((stats[0]["candidates"], stats[0]["signals"], stats[0]["signals_with_decisions"]), (1, 1, 1))

    def test_empty_sections_say_none_and_vietnamese_percent(self):
        self.save(f"cache/daily/{DAY}/candidates.json", {
            "date": DAY, "items": [{"id": "c-1", "source": "news", "query_id": "q"},
                                   {"id": "c-2", "source": "news", "query_id": "q"},
                                   {"id": "c-3", "source": "news", "query_id": "q"}],
        })
        self.cli("signals", "add", "--file", "-", data=signal("first-pilot", "First", candidate_ids=["c-1"]))
        self.cli("signals", "render", "daily", "--date", "2026-12-05")
        empty_day = (self.root / "docs/updates/2026/12/2026-12-05.md").read_text()
        self.assertIn("## Ảnh hưởng đến quyết định\n\nChưa có.\n", empty_day)
        self.cli("signals", "render", "monthly", "--month", "2026-12")
        month = (self.root / "docs/updates/2026/12/README.md").read_text()
        self.assertIn("## Câu chuyện xuất hiện nhiều ngày\n\nChưa có.\n", month)
        self.assertIn("| 33,3% |", month)
        self.cli("signals", "render", "catalogue")
        catalogue = (self.root / "docs/updates/README.md").read_text()
        self.assertIn("## Bản tin tuần\n\nChưa có.\n", catalogue)
