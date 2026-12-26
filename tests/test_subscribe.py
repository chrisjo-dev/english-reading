"""매일 알림 칸(sub_html, 시안 design/no-mail N02) 단위 테스트와 patch_page 교체/멱등성 테스트.
아침 메일은 2026-12 에 끝나서 예전 메일 받기 카드는 앱 받기 칸으로 바뀐다.

실행: python -m pytest -q tests/test_subscribe.py
"""
import re
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))
import publish  # noqa: E402


# 최소한의 day page HTML — OG/thumb/footer 는 이미 있다고 표시해 patch_page 의 카드 삽입 로직만 테스트한다.
MINIMAL_PAGE = """<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta property="og:image" content="https://dokhaehanip.com/en/2026-10-22/thumb.png">
<title>테스트</title><link rel="canonical" href="https://dokhaehanip.com/en/2026-10-22/"><link rel="stylesheet" href="../shared/style.css">
<style>
  .gnb { display: flex; }
</style>
</head>
<body>
<main>
  <header class="gnb"><a>홈</a></header>
  <div class="top">
    <img class="thumb" src="thumb.png" width="76" height="76" alt="">
    <div class="date">2026-10-22</div>
  </div>
  <p class="intro">소개</p>

  <section class="card" id="passage">
    <div class="sent"><div class="en">Test sentence.</div><div class="ko" hidden>테스트 문장.</div></div>
  </section>
</main>
<footer class="site-footer"><a href="https://www.wspace.ai.kr/">wspace 홈</a></footer>
</body></html>
"""

# 이전 버전 카드 (data-v="2" 없음)
OLD_CARD = (
    '  <section class="card sub" id="subscribe">\n'
    '    <h2>매일 아침 영어 지문 받기</h2>\n'
    '    <p>새 영어 지문이 올라오면 아침에 메일로 보내 드려요.</p>\n'
    '    <form action="https://buttondown.com/api/emails/embed-subscribe/dokhaehanip" method="post" target="_blank">\n'
    '      <input type="hidden" name="metadata__lang" value="en">\n'
    '      <input type="email" name="email" required placeholder="이메일 주소" autocomplete="email" aria-label="이메일 주소">\n'
    '      <button type="submit">구독하기</button>\n'
    '    </form>\n'
    '    <p class="note">지금은 이메일 주소 하나로 한 언어만 구독할 수 있어요.</p>\n'
    '  </section>\n'
)

PAGE_WITH_OLD_CARD = MINIMAL_PAGE.replace("</main>", OLD_CARD + "</main>").replace(
    "  .gnb {",
    "  .sub { scroll-margin-top: 84px; }\n  .sub h2 { margin-bottom: 4px; }\n  .sub .note { margin: 10px 0 0; }\n  .gnb {",
)


class SubHtmlTest(unittest.TestCase):
    def test_app_card(self):
        for lang, name in (("en", "영어"), ("ja", "일본어"), ("de", "독일어")):
            h = publish.sub_html(lang)
            self.assertIn('id="subscribe" data-v="9"', h)  # 예전 링크(#subscribe)가 이 칸으로 온다
            self.assertIn(f"매일 아침 {name} 지문 알림", h)
            self.assertIn('href="https://apps.apple.com/kr/app/id6848535254"', h)
            self.assertIn("안드로이드 앱은 준비 중이에요", h)
            for gone in ("<form", 'type="email"', "/join/", "메일 받기", "선착순", "buttondown"):
                self.assertNotIn(gone, h)
            self.assertNotIn("·", h)


class PatchPageTest(unittest.TestCase):
    """patch_page 가 예전 메일 카드를 앱 칸으로 바꾸고 멱등적으로 동작하는지 확인한다."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        (self.tmp / "en" / "2026-10-22").mkdir(parents=True)
        self.page_path = self.tmp / "en" / "2026-10-22" / "index.html"

    def _patch(self, page_content: str) -> str:
        original_root = publish.ROOT
        try:
            publish.ROOT = self.tmp
            self.page_path.write_text(page_content, encoding="utf-8")
            publish.patch_page("en", "2026-10-22")
            return self.page_path.read_text(encoding="utf-8")
        finally:
            publish.ROOT = original_root

    def test_fresh_page_gets_card(self):
        result = self._patch(MINIMAL_PAGE)
        self.assertEqual(result.count('class="card sub"'), 1)
        self.assertIn('data-v="9"', result)

    def test_old_card_replaced(self):
        result = self._patch(PAGE_WITH_OLD_CARD)
        self.assertEqual(result.count('class="card sub"'), 1)
        self.assertIn('data-v="9"', result)
        self.assertNotIn("buttondown", result)
        self.assertNotIn('type="email"', result)

    def test_idempotent(self):
        first = self._patch(MINIMAL_PAGE)
        self.assertEqual(self._patch(first), first)


if __name__ == "__main__":
    unittest.main()
