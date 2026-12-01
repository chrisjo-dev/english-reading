"""지문 페이지 문구 정리(시안 design/page-declutter D02)."""
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import declutter  # noqa: E402

DAY = "en/2026-11-30/index.html"


def old_page():
    """정리 전 판(이 모듈을 넣기 전 커밋의 같은 페이지)."""
    r = subprocess.run(["git", "show", f"ce500f09:{DAY}"], cwd=ROOT, capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


class TestDeclutter(unittest.TestCase):
    def setUp(self):
        self.old = old_page()
        if not self.old:
            self.skipTest("정리 전 커밋 없음")

    def test_old_page_gets_cleaned_once(self):
        p = declutter.apply(self.old)
        self.assertEqual(declutter.apply(p), p)  # 여러 번 돌려도 같다
        self.assertNotIn('class="intro"', p)
        self.assertNotIn("card guide", p)
        self.assertEqual(re.findall(r'<div class="step"[^>]*>(STEP \d)', p), ["STEP 1", "STEP 2", "STEP 3", "STEP 4"])
        tools = p[p.index('<div class="tools">'):p.index('id="tools-x"')]
        self.assertIn('id="play"', tools)
        self.assertIn('id="kobtn"', tools)
        self.assertIn('id="morebtn"', tools)
        self.assertNotIn('id="copy"', tools)
        hidden = re.search(r'<div class="tools tools-x" id="tools-x" hidden>.*?</div>', p, re.S).group(0)
        self.assertIn('id="copy"', hidden)
        self.assertIn('id="chunkbtn"', hidden)
        self.assertEqual(p.count('<script id="declutter-js">'), 1)
        self.assertRegex(p, r'<p class="sum-b">[^<]*요\.</p>')  # 요약은 첫 문장만

    def test_committed_pages_are_cleaned(self):
        p = (ROOT / DAY).read_text(encoding="utf-8")
        self.assertEqual(declutter.apply(p), p)


if __name__ == "__main__":
    unittest.main()
