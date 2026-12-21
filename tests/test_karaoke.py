import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import karaoke  # noqa: E402
import seek  # noqa: E402
import timing  # noqa: E402


def page():
    return seek.apply((ROOT / "tools" / "template.html").read_text(encoding="utf-8"))


class Apply(unittest.TestCase):
    def test_hooks_exist(self):
        p = page()
        for old, _ in karaoke.HOOKS:
            self.assertEqual(p.count(old), 1, old)

    def test_apply_once_and_idempotent(self):
        once = karaoke.apply(page(), "en")
        self.assertEqual(once.count("// karaoke-js\n"), 1)
        self.assertEqual(once.count("/* karaoke-css */"), 1)
        for _, new in karaoke.HOOKS:
            self.assertEqual(once.count(new), 1)
        self.assertEqual(karaoke.apply(once, "en"), once)

    def test_lang_filled_and_js_parses(self):
        js = karaoke.JS.replace("{{lang}}", "ja")
        self.assertNotIn("{{", js)
        r = subprocess.run(["node", "--check", "-"], input="(function(){" + js + "})", text=True, capture_output=True)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_page_without_player_untouched(self):
        self.assertEqual(karaoke.apply("<html></html>", "en"), "<html></html>")


class Align(unittest.TestCase):
    def test_words_keep_text_and_order(self):
        text = "Scientists in Colorado have found a new shrew."
        heard = [("Scientists", 0.0, 0.5), ("in", 0.5, 0.7), ("Colorado", 0.7, 1.2), ("have", 1.2, 1.4),
                 ("found", 1.4, 1.7), ("a", 1.7, 1.8), ("new", 1.8, 2.0), ("shrew.", 2.0, 2.6)]
        w = timing.align(text, heard, "en")
        self.assertEqual([x[0] for x in w], text.split())
        self.assertEqual(w[2][1:], [0.7, 1.2])
        self.assertEqual(w[-1][2], 2.6)

    def test_misheard_word_is_filled_between_neighbours(self):
        text = "The Tanezumi rat runs fast."
        heard = [("The", 0.0, 0.2), ("Tunisia", 0.2, 0.9), ("rat", 0.9, 1.1), ("runs", 1.1, 1.4), ("fast.", 1.4, 1.8)]
        w = timing.align(text, heard, "en")
        self.assertEqual(len(w), 5)
        starts = [x[1] for x in w]
        self.assertEqual(starts, sorted(starts))
        self.assertTrue(0.2 <= w[1][1] <= 0.9)
        for x in w:
            self.assertLessEqual(x[1], x[2])

    def test_japanese_keeps_ruby_groups_together(self):
        raw = "{気象庁|きしょうちょう}は{東京|とうきょう}で"
        text = "気象庁は東京で"
        heard = [("気", 0.0, 0.2), ("象", 0.2, 0.4), ("庁", 0.4, 0.6), ("は", 0.6, 0.7), ("東", 0.7, 0.9), ("京", 0.9, 1.1), ("で", 1.1, 1.2)]
        w = timing.align(text, heard, "ja", timing.ruby_spans(raw))
        self.assertEqual([x[0] for x in w], ["気象庁", "は", "東京", "で"])

    def test_saved_files_match_text(self):
        # 만들어 둔 시각 파일의 단어를 이으면 그 문장 글과 같다(띄어쓰기 빼고)
        from audio import plain
        f = ROOT / "en" / "2026-12-21" / "audio" / "s1.json"
        if not f.exists():
            self.skipTest("시각 파일 없음")
        c = json.loads((ROOT / "content" / "en" / "2026-12-21.json").read_text(encoding="utf-8"))
        words = [x[0] for x in json.loads(f.read_text(encoding="utf-8"))["w"]]
        self.assertEqual("".join(words), plain(c["sentences"][0]["en"]).replace(" ", ""))


if __name__ == "__main__":
    unittest.main()
