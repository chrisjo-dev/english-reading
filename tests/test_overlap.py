"""tools/check_content.overlap 단위 테스트: 주제는 같아도 되고, 최근 14일 안에 같은 이야기를 반복하면 오류.

실행: python -m pytest -q tests/test_overlap.py
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))
import check_content as cc  # noqa: E402

REPAIR_A = ["Every month a small hall turns into a repair cafe where volunteers fix broken lamps and toasters for free.",
            "Retired engineers help people reduce waste instead of throwing things away."]
REPAIR_B = ["On Saturday people carried broken lamps and noisy fans into a repair cafe.",
            "Volunteers fixed them for free, hoping to reduce waste in the city."]
REPAIR_NEW = ["Ten years after the first event, the city has opened a permanent workshop with paid staff.",
              "Officials now plan a law that forces companies to sell spare parts for seven years."]
OTHER = ["Scientists found that octopus brains grew by folding their genetic code in new ways.",
         "The study suggests that loops in long molecules decide which genes turn on."]


def doc(topic, sents, words, url=None):
    return {"topic": topic, "sentences": [{"en": s} for s in sents], "words": [[w, "뜻"] for w in words],
            "source": {"title": "t", "url": url} if url else None}


class OverlapTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp()) / "content" / "en"
        self.dir.mkdir(parents=True)
        self.write("2026-10-17", doc("수리 카페", REPAIR_A, ["repair", "volunteers", "reduce"], "https://a.example/1"))

    def write(self, day, c):
        p = self.dir / f"{day}.json"
        p.write_text(json.dumps(c, ensure_ascii=False))
        return p

    def check(self, day, c):
        return cc.overlap(self.write(day, c), c)

    def test_same_article_is_error(self):
        errs = self.check("2026-10-21", doc("다른 주제", OTHER, ["octopus"], "https://a.example/1"))
        self.assertTrue(errs and "같은 기사" in errs[0], errs)

    def test_shared_keywords_is_error(self):
        errs = self.check("2026-10-21", doc("수리 카페", REPAIR_B, ["volunteers", "reduce", "lamps"]))
        self.assertTrue(errs and "형광펜" in errs[0], errs)

    def test_repeated_explanation_is_error(self):
        errs = self.check("2026-10-21", doc("고장 난 물건", REPAIR_B, ["carried"]))
        self.assertTrue(errs and "겹쳐요" in errs[0], errs)

    def test_same_topic_new_development_is_ok(self):
        self.assertEqual(self.check("2026-10-21", doc("수리 카페", REPAIR_NEW, ["permanent", "spare"])), [])

    def test_different_story_is_ok(self):
        self.assertEqual(self.check("2026-10-21", doc("문어의 뇌", OTHER, ["octopus", "loops"])), [])

    def test_older_than_window_is_ok(self):
        errs = self.check("2026-11-05", doc("수리 카페", REPAIR_B, ["volunteers", "reduce"]))
        self.assertEqual(errs, [])

    def test_pool_files_are_not_compared(self):
        pool = Path(tempfile.mkdtemp()) / "pool" / "en"
        pool.mkdir(parents=True)
        p = pool / "2026-10-21.json"
        c = doc("수리 카페", REPAIR_B, ["volunteers", "reduce"])
        p.write_text(json.dumps(c, ensure_ascii=False))
        self.assertEqual(cc.overlap(p, c), [])


STORY = "https://news.example/story?id=42"


class SameArticleUrlTest(unittest.TestCase):
    """추적 매개변수(utm_*)나 텍스트 조각(#:~:text=)만 다른 주소는 같은 기사. 본문과 단어는 일부러 다르게 쓴다."""

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp()) / "content" / "en"
        self.dir.mkdir(parents=True)
        self.base = self.dir / "2026-10-17.json"
        self.base.write_text(json.dumps(doc("수리 카페", REPAIR_A, ["repair", "volunteers", "reduce"], STORY), ensure_ascii=False))

    def check(self, day, url):
        c = doc("문어의 뇌", OTHER, ["octopus", "loops"], url)
        if url == "":
            c["source"] = {"title": "t", "url": ""}
        p = self.dir / f"{day}.json"
        p.write_text(json.dumps(c, ensure_ascii=False))
        before = json.dumps(c, ensure_ascii=False)
        base_before = self.base.read_text()
        errs = cc.overlap(p, c)
        self.assertEqual(json.dumps(c, ensure_ascii=False), before)  # 원본 주소 표기는 그대로
        self.assertEqual(self.base.read_text(), base_before)
        p.unlink()  # 다음 검사가 이 지문과 비교하지 않도록
        return errs

    def assert_same(self, errs):
        self.assertTrue(len(errs) == 1 and "같은 기사" in errs[0] and "2026-10-17" in errs[0], errs)

    def test_tracking_params_are_same_article(self):
        for url in (STORY + "&utm_source=newsletter", STORY + "#:~:text=sample",
                    STORY + "&utm_source=newsletter&UTM_Campaign=x#:~:text=sample",
                    "https://news.example/story?utm_medium=mail&id=42"):
            with self.subTest(url=url):
                self.assert_same(self.check("2026-10-21", url))

    def test_tracking_params_within_14_days_only(self):
        url = STORY + "&utm_source=newsletter"
        self.assert_same(self.check("2026-10-31", url))
        self.assertEqual(self.check("2026-11-01", url), [])
        url = STORY + "#:~:text=sample"
        self.assert_same(self.check("2026-10-31", url))
        self.assertEqual(self.check("2026-11-01", url), [])

    def test_other_articles_are_not_same(self):
        for url in ("https://news.example/story?id=43", "https://news.example/story?id=43&utm_source=newsletter",
                    STORY + "&page=2", STORY + "#/a"):
            with self.subTest(url=url):
                self.assertEqual(self.check("2026-10-21", url), [])

    def test_different_hash_routes_are_not_same(self):
        self.base.write_text(json.dumps(doc("수리 카페", REPAIR_A, ["repair"], "https://news.example/#/story/1"), ensure_ascii=False))
        self.assertEqual(self.check("2026-10-21", "https://news.example/#/story/2"), [])
        self.assert_same(self.check("2026-10-21", "https://news.example/#/story/1:~:text=sample"))

    def test_empty_urls_are_not_same(self):
        self.base.write_text(json.dumps({**doc("수리 카페", REPAIR_A, ["repair"]), "source": {"title": "t", "url": ""}}, ensure_ascii=False))
        self.assertEqual(self.check("2026-10-21", ""), [])

    def test_article_key(self):
        self.assertEqual(cc._article_key(STORY + "&utm_source=newsletter#:~:text=sample"), STORY)
        self.assertEqual(cc._article_key("https://News.example/a?b=%20c&utm_x=1#sec:~:text=y"), "https://News.example/a?b=%20c#sec")
        self.assertIsNone(cc._article_key(""))
        self.assertIsNone(cc._article_key(None))


ONIGIRI = ["「おにぎり」を知っていますか。", "ごはんの中に、梅干しや魚を入れます。", "外は、のりで巻きます。",
           "コンビニで、朝ごはんにおにぎりを2つ買う人もいます。", "家で作るのも、とても簡単です。"]
ONIGIRI_RETOLD = ["日本のコンビニでは、いろいろなおにぎりを売っています。", "中には梅干しや魚が入っていて、外はのりで巻いてあります。",
                  "朝ごはんにおにぎりを買う人がたくさんいます。", "家で作るのも簡単です。"]
ONIGIRI_NEW = ["今年、おにぎりの店が海外で人気になっています。", "パリには、毎朝長い列ができる店があります。", "店の人は、日本の味を守りたいと話しています。"]
LIBRARY = ["わたしは本が好きですが、高いのであまり買いません。", "それで、きのう初めて町の図書館へ行きました。", "カードを作って、本を3冊借りました。"]


class JapaneseOverlapTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp()) / "content" / "ja"
        self.dir.mkdir(parents=True)
        (self.dir / "2026-10-20.json").write_text(json.dumps(doc("주먹밥", ONIGIRI, ["おにぎり"]), ensure_ascii=False))

    def check(self, day, c):
        p = self.dir / f"{day}.json"
        p.write_text(json.dumps(c, ensure_ascii=False))
        return cc.overlap(p, c)

    def test_retold_story_is_error(self):
        errs = self.check("2026-10-22", doc("편의점 주먹밥", ONIGIRI_RETOLD, ["売っています"]))
        self.assertTrue(errs and "겹쳐요" in errs[0], errs)

    def test_same_topic_new_story_is_ok(self):
        self.assertEqual(self.check("2026-10-22", doc("주먹밥", ONIGIRI_NEW, ["海外"])), [])

    def test_different_story_is_ok(self):
        self.assertEqual(self.check("2026-10-22", doc("도서관 카드", LIBRARY, ["図書館"])), [])


if __name__ == "__main__":
    unittest.main()
