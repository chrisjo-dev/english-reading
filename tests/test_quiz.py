"""내용 확인 문제(시안 design/reading-habit H01~H03)와 마이페이지 달력(H09)."""
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import check_content  # noqa: E402
import quiz  # noqa: E402

PAGE = ROOT / "en" / "2026-11-30" / "index.html"
QUIZ = [
    {"q": "중심 내용은?", "options": ["A <b>", "B", "C"], "answer": 0, "ref": [1, 9], "why": "1번 문장에 나와요."},
    {"q": "확인된 날은?", "options": ["11월", "10월 8일", "없음"], "answer": 1, "ref": [5], "why": "5번 문장이에요."},
    {"q": "8번 문장에서 알 수 있는 것은?", "options": ["가", "나", "다"], "answer": 2, "ref": [8], "why": "다시 못 봐요."},
]


def content(n=10, **extra):
    c = {"sentences": [{"en": f"s{i}"} for i in range(n)]}
    c.update(extra)
    return c


def run_check(c, day="2026-12-02", folder="content/en"):
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / folder / f"{day}.json"
        p.parent.mkdir(parents=True)
        return check_content.check_quiz(c, p)


class TestCheckQuiz(unittest.TestCase):
    def test_valid_quiz_passes(self):
        self.assertEqual(run_check(content(quiz=QUIZ)), ([], []))

    def test_missing_quiz_and_short_passage_warn_only_from_new_days(self):
        e, w = run_check(content(n=6))
        self.assertEqual(e, [])
        self.assertEqual(len(w), 2)
        self.assertEqual(run_check(content(n=6), day="2026-12-01"), ([], []))  # 지난 지문은 그대로
        self.assertEqual(run_check(content(n=6), folder="pool/en"), ([], []))  # 비축분은 검사하지 않는다

    def test_english_b2_count_from_dec3(self):
        def c(k):
            return {"sentences": [{"en": f"s{i}", "b2": i < k} for i in range(10)], "quiz": QUIZ}
        self.assertEqual(len(run_check(c(1), day="2026-12-03")[1]), 1)
        self.assertEqual(run_check(c(3), day="2026-12-03"), ([], []))
        self.assertEqual(run_check(c(1), day="2026-12-02"), ([], []))  # 오늘 지문까지는 예전 기준
        for lang in ("ja", "de"):  # 일본어, 독일어도 같은 기준
            self.assertEqual(len(run_check(c(1), day="2026-12-03", folder=f"content/{lang}")[1]), 1)
            self.assertEqual(run_check(c(3), day="2026-12-03", folder=f"content/{lang}"), ([], []))

    def test_short_passage_from_dec27(self):
        quiz5 = json.loads(json.dumps(QUIZ))
        for q in quiz5:
            q["ref"] = [1]

        def c(n, k):
            return {"sentences": [{"en": f"s{i}", "b2": i < k} for i in range(n)], "quiz": quiz5}
        for n, k in ((5, 1), (6, 2), (6, 3)):
            self.assertEqual(run_check(c(n, k), day="2026-12-27"), ([], []))
        for n, k in ((4, 2), (7, 2), (10, 3), (6, 0), (6, 4)):  # 문장 수나 B2 수 하나씩만 벗어남
            self.assertEqual(len(run_check(c(n, k), day="2026-12-27")[1]), 1, (n, k))
        self.assertEqual(run_check(c(10, 3), day="2026-12-26"), ([], []))  # 그 전날까지는 8~10문장
        self.assertEqual(len(run_check(c(6, 2), day="2026-12-26")[1]), 1)

    def test_malformed_quiz_is_error(self):
        bad = json.loads(json.dumps(QUIZ))
        bad[0]["options"] = ["A", "A", "B"]
        bad[1]["answer"] = 3
        bad[2]["ref"] = [11]
        bad[2]["why"] = " "
        e, _ = run_check(content(quiz=bad))
        self.assertEqual(len(e), 4, e)
        self.assertEqual(run_check(content(quiz=QUIZ[:2]))[0], ["quiz: 문제는 3개여야 해요."])
        bad = json.loads(json.dumps(QUIZ))
        bad[0]["answer"] = True  # bool 은 0, 1 로 통과하면 안 된다
        self.assertEqual(len(run_check(content(quiz=bad))[0]), 1)


class TestQuizApply(unittest.TestCase):
    def setUp(self):
        if not PAGE.exists():
            self.skipTest("렌더 HTML 없음")
        self.page = PAGE.read_text(encoding="utf-8")

    def apply(self, page, q=QUIZ):
        with mock.patch.object(quiz, "load", return_value=q):
            return quiz.apply(page, "en", "2026-11-30")

    def steps(self, page):
        return re.findall(r'<div class="step"[^>]*>(STEP \d+)</div>', page)

    def test_card_goes_after_passage_and_steps_shift(self):
        p = self.apply(self.page)
        self.assertEqual(p.count('id="quiz"'), 1)
        self.assertLess(p.index('id="passage"'), p.index('id="quiz"'))
        self.assertLess(p.index('id="quiz"'), p.index('id="step-words"'))
        self.assertEqual(self.steps(p), [f"STEP {i}" for i in range(1, len(self.steps(p)) + 1)])
        self.assertRegex(p, r'id="quiz" data-v="\d+">\s*<div class="step">STEP 2</div>')
        self.assertRegex(p, r'id="step-words">STEP 3<')
        self.assertIn('data-ref="1">근거: 1, 9번 문장 다시 읽기</a>', p)
        self.assertIn("A &lt;b&gt;", p)  # 보기 글은 이스케이프
        self.assertEqual(p.count('<script id="quiz-js">'), 1)
        self.assertEqual(p.count("/* quiz-css */"), 1)

    def test_idempotent(self):
        once = self.apply(self.page)
        self.assertEqual(self.apply(once), once)

    def test_malformed_quiz_is_skipped_not_crashing(self):
        bad = json.loads(json.dumps(QUIZ))
        bad[0]["options"].append("D")
        self.assertFalse(quiz.valid(bad))
        self.assertFalse(quiz.valid([QUIZ[0], QUIZ[1], "x"]))
        no_ans = json.loads(json.dumps(QUIZ)); del no_ans[1]["answer"]
        self.assertFalse(quiz.valid(no_ans))
        bad_ref = json.loads(json.dumps(QUIZ)); bad_ref[2]["ref"] = ["5"]
        self.assertFalse(quiz.valid(bad_ref))
        self.assertTrue(quiz.valid(QUIZ))
        with tempfile.TemporaryDirectory() as d, mock.patch.object(quiz, "ROOT", Path(d)):
            p = Path(d) / "content" / "en" / "2026-12-02.json"
            p.parent.mkdir(parents=True)
            p.write_text(json.dumps({"quiz": bad}), encoding="utf-8")
            self.assertIsNone(quiz.load("en", "2026-12-02"))

    def test_no_quiz_leaves_page_alone(self):
        self.assertEqual(self.apply(self.page, q=None), self.page)
        self.assertEqual(quiz.apply(self.page, "en", "2026-11-30"), self.page)  # 지난 지문 JSON 에는 quiz 가 없다


class TestMeCalendar(unittest.TestCase):
    def test_me_page_has_month_calendar(self):
        p = (ROOT / "me" / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="cal"', p)
        self.assertIn('id="calT"', p)
        self.assertNotIn('id="week"', p)
        js = (ROOT / "assets" / "me.js").read_text(encoding="utf-8")
        self.assertIn('$("cal")', js)
        self.assertNotIn('$("week")', js)


if __name__ == "__main__":
    unittest.main()
