import datetime as dt
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import fetch_rss as f  # noqa: E402

RSS2 = b"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel><title>t</title>
<item><title>Tin A &amp; B</title><link>https://ex.com/a</link><pubDate>Sat, 28 Nov 2026 09:00:00 +0700</pubDate></item>
<item><title><![CDATA[ Tin  C ]]></title><link>https://ex.com/c</link><pubDate>Sat, 28 Nov 2026 08:00:00 GMT</pubDate></item>
<item><title>Tin A &amp; B</title><link>https://ex.com/dup</link></item>
<item><title></title><link>https://ex.com/empty</link></item>
<item><title>Tin D</title><link>https://ex.com/d</link></item>
</channel></rss>"""

ATOM = b"""<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
<entry><title>Atom 1</title><link href="https://ex.com/x1"/><published>2026-11-28T02:00:00Z</published></entry>
<entry><title>Atom 2</title><link href="https://ex.com/x2"/><updated>2026-11-28T01:00:00Z</updated></entry>
</feed>"""

NOW = dt.datetime(2026, 11, 28, 12, 0, tzinfo=dt.timezone.utc)


class Parse(unittest.TestCase):
    def test_rss2_titles_links_dedup_and_limit(self):
        items = f.parse_feed(RSS2, 10)
        self.assertEqual([i["title"] for i in items], ["Tin A & B", "Tin C", "Tin D"])
        self.assertEqual(items[0]["link"], "https://ex.com/a")
        self.assertEqual(items[0]["published"], "2026-11-28T02:00+00:00")
        self.assertEqual(items[1]["published"], "2026-11-28T08:00+00:00")

    def test_limit_is_respected(self):
        self.assertEqual(len(f.parse_feed(RSS2, 2)), 2)

    def test_atom_href_and_published_or_updated(self):
        items = f.parse_feed(ATOM, 5)
        self.assertEqual(items[0]["link"], "https://ex.com/x1")
        self.assertEqual(items[1]["published"], "2026-11-28T01:00+00:00")

    def test_invalid_xml_raises(self):
        with self.assertRaises(Exception):
            f.parse_feed(b"<rss><channel>", 5)


class Due(unittest.TestCase):
    def test_no_previous_is_due(self):
        self.assertTrue(f.is_due(None, 30, NOW))

    def test_interval_boundary(self):
        prev = {"generated_at": (NOW - dt.timedelta(minutes=29)).isoformat()}
        self.assertFalse(f.is_due(prev, 30, NOW))
        prev = {"generated_at": (NOW - dt.timedelta(minutes=30)).isoformat()}
        self.assertTrue(f.is_due(prev, 30, NOW))

    def test_bad_timestamp_is_due(self):
        self.assertTrue(f.is_due({"generated_at": "không phải ngày"}, 30, NOW))


class Build(unittest.TestCase):
    CFG = {"items_domestic": 5, "items_intl": 3, "sources": [
        {"id": "a", "name": "A", "url": "https://a/rss", "scope": "domestic", "enabled": True},
        {"id": "b", "name": "B", "url": "https://b/rss", "scope": "intl", "enabled": True},
        {"id": "off", "name": "Off", "url": "https://off/rss", "scope": "intl", "enabled": False},
    ]}

    def test_disabled_source_skipped_and_limit_is_max_of_both(self):
        seen = []

        def fetch(url):
            seen.append(url)
            return RSS2

        data = f.build(self.CFG, None, fetch, NOW)
        self.assertEqual([s["id"] for s in data["sources"]], ["a", "b"])
        self.assertNotIn("https://off/rss", seen)
        self.assertEqual(len(data["sources"][0]["items"]), 3)  # RSS2 có 3 tiêu đề hợp lệ
        self.assertIsNone(data["sources"][0]["error"])

    def test_failed_source_keeps_old_items_and_records_error(self):
        prev = {"generated_at": "2026-11-28T10:00:00+00:00", "sources": [
            {"id": "a", "items": [{"title": "Cũ", "link": "", "published": ""}]}]}

        def fetch(url):
            if url == "https://a/rss":
                raise OSError("timeout")
            return RSS2

        data = f.build(self.CFG, prev, fetch, NOW)
        a = data["sources"][0]
        self.assertEqual(a["items"][0]["title"], "Cũ")
        self.assertIn("timeout", a["error"])

    def test_empty_feed_counts_as_error(self):
        data = f.build(self.CFG, None, lambda u: b"<rss><channel></channel></rss>", NOW)
        self.assertTrue(data["sources"][0]["error"])


class Main(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        shutil.copy(ROOT / "config" / "rss.json", self.dir / "rss.json")
        self.out = self.dir / "tin.json"

    def tearDown(self):
        shutil.rmtree(self.dir)

    def run_main(self, now, fetch=lambda u: RSS2):
        return f.main(fetch=fetch, now=now, config_path=self.dir / "rss.json", out_path=self.out)

    def test_writes_then_skips_until_due(self):
        self.run_main(NOW)
        first = json.loads(self.out.read_text(encoding="utf-8"))
        self.assertEqual(first["generated_at"], NOW.isoformat(timespec="seconds"))
        self.assertEqual([s["id"] for s in first["sources"]], ["cafef", "vietstock", "cnbc-top", "cnbc-market"])
        self.run_main(NOW + dt.timedelta(minutes=10))
        self.assertEqual(json.loads(self.out.read_text(encoding="utf-8"))["generated_at"], first["generated_at"])
        self.run_main(NOW + dt.timedelta(minutes=31))
        self.assertNotEqual(json.loads(self.out.read_text(encoding="utf-8"))["generated_at"], first["generated_at"])

    def test_force_env_bypasses_schedule(self):
        import os
        self.run_main(NOW)
        os.environ["FORCE"] = "1"
        try:
            self.run_main(NOW + dt.timedelta(minutes=1))
        finally:
            del os.environ["FORCE"]
        self.assertEqual(json.loads(self.out.read_text(encoding="utf-8"))["generated_at"],
                         (NOW + dt.timedelta(minutes=1)).isoformat(timespec="seconds"))

    def test_utf8_titles_are_written_unescaped(self):
        self.run_main(NOW)
        self.assertIn("Tin A & B", self.out.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
