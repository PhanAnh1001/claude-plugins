"""Kiểm chứng bộ quét bằng dữ liệu nhúng, không cần mạng."""

from datetime import UTC, date, datetime

from fixture import ProjectTest, SCRIPTS
import sys

sys.path.insert(0, str(SCRIPTS))
import feeds as scan


class DailyScanTest(ProjectTest):
    def test_rss_drops_old_item_and_deduplicates_publisher_suffix(self):
        feed = b"""<rss><channel>
        <item><title>Old pilot</title><link>https://news.google.com/old</link>
          <pubDate>Tue, 01 Dec 2026 12:00:00 GMT</pubDate><source>Robot Lab</source></item>
        <item><title>New pilot - Robot Lab</title><link>https://news.google.com/one</link>
          <pubDate>Wed, 02 Dec 2026 12:00:00 GMT</pubDate><source>Robot Lab</source></item>
        <item><title>New pilot! - ROBOT LAB.</title><link>https://news.google.com/two</link>
          <pubDate>Thu, 03 Dec 2026 12:00:00 GMT</pubDate><source>Robot Lab</source></item>
        </channel></rss>"""
        query = {"id": "pilots", "branch_hints": ["robotic/ai"]}
        rows = scan.parse_news(feed, query, datetime(2026, 12, 2, tzinfo=UTC), 15)
        self.assertEqual([item["url"] for item in scan.merge_items(rows)],
                         ["https://news.google.com/one"])

    def test_event_window_includes_lead_and_tail_boundaries(self):
        event = {"start": "2026-12-07", "end": "2026-12-13", "lead_days": 3, "tail_days": 2}
        days = (3, 4, 15, 16)
        self.assertEqual([bool(scan.open_events([event], date(2026, 12, day))) for day in days],
                         [False, True, True, False])

    def test_check_rejects_unknown_branch(self):
        config = {"defaults": {"window_days": 2, "max_items_per_query": 15, "pause_seconds": 0},
                  "editions": {"en": {"hl": "en-US", "gl": "US", "ceid": "US:en"}},
                  "queries": [{"id": "pilot", "branch": "robotic/missing", "lang": "en", "q": "pilot"}],
                  "hn_queries": [], "events": [], "login_sources": []}
        self.save("docs/sources/queries.json", config)
        result = self.cli("collect", "check", expected=1)
        self.assertIn("nhánh không tồn tại (robotic/missing)", result.stderr)
