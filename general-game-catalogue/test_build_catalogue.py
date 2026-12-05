import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from build_catalogue import build, normalize, rss_rows


class ImportTests(unittest.TestCase):
    def test_csv_json_dedup_and_dates(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "items.csv").write_text("title,platform,url,audience,tags\nExample,itch.io,https://example.itch.io/demo/,general,puzzle\n", encoding="utf-8")
            (root / "items.json").write_text(json.dumps([{"title":"Example","platform":"itch.io","url":"https://example.itch.io/demo#info","audience":"general","tags":["cozy"],"release_date":"2025-01-01"}]), encoding="utf-8")
            config = {"sources":[{"id":"csv","enabled":True,"type":"csv","path":"items.csv"},{"id":"json","enabled":True,"type":"json","path":"items.json"}]}
            result = build(config, root)
            self.assertEqual(result["count"], 1)
            self.assertEqual(result["items"][0]["tags"], ["puzzle", "cozy"])
            self.assertEqual(result["items"][0]["release_date"], "2025-01-01")
            self.assertEqual(json.loads((root / "import-report.json").read_text())["sources"][1]["duplicates"], 1)

    def test_audience_and_artwork_validation(self):
        row = {"title":"Example","platform":"itch.io","url":"https://example.itch.io/demo","audience":"general","cover_url":"https://example.org/image.png"}
        self.assertNotIn("cover_url", normalize(row, {}, "2026-01-01"))
        with self.assertRaises(ValueError):
            normalize(dict(row, adult=True), {}, "2026-01-01")
        with self.assertRaises(ValueError):
            normalize(dict(row, audience="unknown"), {}, "2026-01-01")
        with self.assertRaises(ValueError):
            normalize(dict(row, url="https://user:pass@example.org"), {}, "2026-01-01")

    def test_rss(self):
        rows = list(rss_rows(b"<rss><channel><item><title>Demo</title><link>https://example.org/game</link><category>Puzzle</category></item></channel></rss>"))
        self.assertEqual(rows[0]["tags"], ["Puzzle"])
        self.assertEqual(rows[0]["url"], "https://example.org/game")

    def test_api_mapping_and_failure_preserves_output(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            config = {"sources":[{"id":"api","type":"api","enabled":True,"authorized":True,"audience":"general","platform":"itch.io","url":"https://example.org/api","items_path":"games","fields":{"title":"name","url":"links.site"}}]}
            with patch("build_catalogue.fetch", return_value=b'{"games":[{"name":"Demo","links":{"site":"https://example.itch.io/demo"}}]}'):
                self.assertEqual(build(config, root)["count"], 1)
            before = (root / "catalogue.json").read_bytes()
            with patch("build_catalogue.fetch", side_effect=OSError):
                with self.assertRaises(RuntimeError):
                    build(config, root)
            self.assertEqual((root / "catalogue.json").read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
