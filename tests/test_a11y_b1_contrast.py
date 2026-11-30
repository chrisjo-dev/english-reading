"""a11y-b1-contrast: .no 버튼 B1 크기와 WCAG AA 대비 검사."""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

# 확인할 언어별 대표 날짜
LANG_DAYS = {
    "en": "2026-11-02",
    "ja": "2026-10-27",
    "de": "2026-11-01",
}


def day_pages():
    """모든 언어의 생성된 날짜 페이지 경로 목록."""
    pages = []
    for lang in ["en", "ja", "de"]:
        lang_dir = ROOT / lang
        if not lang_dir.exists():
            continue
        for d in lang_dir.iterdir():
            if d.is_dir() and len(d.name) == 10 and d.name[4] == "-":
                p = d / "index.html"
                if p.exists():
                    pages.append(p)
    return pages


def list_pages():
    """아카이브/언어 목록 페이지 경로 목록."""
    pages = []
    for lang in ["en", "ja", "de"]:
        for sub in ("", "archive"):
            p = ROOT / lang / sub / "index.html"
            if p.exists():
                pages.append(p)
    return pages


class TestNoButtonSize(unittest.TestCase):
    """모든 날짜 페이지에서 .no 버튼이 B1 크기(32x32, radius 10)이어야 한다."""

    def test_no_button_css_32px_in_all_day_pages(self):
        pages = day_pages()
        self.assertGreater(len(pages), 0, "날짜 페이지가 없음")
        missing = []
        for p in pages:
            text = p.read_text(encoding="utf-8")
            # width/height 32px
            if "width: 32px; height: 32px" not in text:
                missing.append(str(p.relative_to(ROOT)))
        if missing:
            self.fail(f".no 32x32px 없음 ({len(missing)}개): {missing[:5]}")

    def test_no_before_hit_area_in_all_day_pages(self):
        pages = day_pages()
        self.assertGreater(len(pages), 0)
        missing = []
        for p in pages:
            text = p.read_text(encoding="utf-8")
            if ".no::before" not in text:
                missing.append(str(p.relative_to(ROOT)))
        if missing:
            self.fail(f".no::before(44px 터치 영역) 없음 ({len(missing)}개): {missing[:5]}")


class TestNoOldColors(unittest.TestCase):
    """날짜/목록 페이지에 구 컬러가 없어야 한다."""

    # CSS 변수 선언 안에만 있을 경우, 실제 사용 값으로 체크한다
    # vote CSS 안의 카테고리 칩 등 전체 범위 포함

    def _check_color(self, color_hex, pages, label):
        bad = []
        for p in pages:
            text = p.read_text(encoding="utf-8")
            if color_hex in text:
                bad.append(str(p.relative_to(ROOT)))
        if bad:
            self.fail(f"구 컬러 {color_hex}({label}) 잔류 ({len(bad)}개): {bad[:5]}")

    def test_no_8b95a1_muted_in_day_pages(self):
        self._check_color("#8b95a1", day_pages(), "muted grey")

    def test_no_8b95a1_muted_in_list_pages(self):
        self._check_color("#8b95a1", list_pages(), "muted grey")

    def test_no_3182f6_blue_in_day_pages(self):
        self._check_color("#3182f6", day_pages(), "blue link")

    def test_no_3182f6_blue_in_list_pages(self):
        self._check_color("#3182f6", list_pages(), "blue link")

    def test_no_e89a14_culture_in_day_pages(self):
        self._check_color("#e89a14", day_pages(), "culture text")

    def test_no_e89a14_culture_in_list_pages(self):
        self._check_color("#e89a14", list_pages(), "culture text")


class TestNewColors(unittest.TestCase):
    """새 컬러가 실제로 적용됐는지 대표 페이지로 확인한다."""

    def _page(self, lang, day):
        p = ROOT / lang / day / "index.html"
        if not p.exists():
            self.skipTest(f"페이지 없음: {lang}/{day}")
        return p.read_text(encoding="utf-8")

    def test_muted_var_updated(self):
        page = self._page("en", LANG_DAYS["en"])
        self.assertIn("--muted: #6b7684", page)
        self.assertNotIn("--muted: #8b95a1", page)

    def test_blue_var_updated(self):
        page = self._page("en", LANG_DAYS["en"])
        self.assertIn("--blue: #2a52d4", page)
        self.assertNotIn("--blue: #3182f6", page)

    def test_blue_press_var_updated(self):
        page = self._page("en", LANG_DAYS["en"])
        self.assertIn("--blue-press: #2143ad", page)

    def test_no_button_32x32(self):
        page = self._page("en", LANG_DAYS["en"])
        self.assertIn("width: 32px; height: 32px", page)
        self.assertIn("border-radius: 10px", page)
        self.assertIn(".no::before { content: ''; position: absolute; inset: -6px; }", page)


class TestIdempotent(unittest.TestCase):
    """patch_page 두 번 실행 결과가 같아야 한다."""

    def test_patch_page_is_idempotent(self):
        sys.path.insert(0, str(ROOT / "tools"))
        import publish  # noqa: E402
        lang, day = "en", LANG_DAYS["en"]
        p = ROOT / lang / day / "index.html"
        if not p.exists():
            self.skipTest("페이지 없음")
        # 실제 페이지를 고치지 않도록 임시 폴더 사본에서 실행한다
        import shutil, tempfile  # noqa: E401
        tmp = Path(tempfile.mkdtemp())
        orig = publish.ROOT
        try:
            (tmp / lang / day).mkdir(parents=True)
            shutil.copy(p, tmp / lang / day / "index.html")
            (tmp / "content").symlink_to(ROOT / "content")
            p = tmp / lang / day / "index.html"
            publish.ROOT = tmp
            publish.patch_page(lang, day)
            first = p.read_text(encoding="utf-8")
            publish.patch_page(lang, day)
            second = p.read_text(encoding="utf-8")
        finally:
            publish.ROOT = orig
            shutil.rmtree(tmp, ignore_errors=True)
        self.assertEqual(first, second, "patch_page 두 번 실행 결과가 다름")


class TestNoOldBlue(unittest.TestCase):
    """색 통일(#2a52d4) 뒤 사이트 어디에도 옛 파랑이 남지 않는다."""

    OLD = ("#3182f6", "#1b64da", "#1550b8", "#e8f3ff")

    def test_site_html_and_assets(self):
        import subprocess
        files = subprocess.run(["git", "ls-files", "*.html", "*.css", "*.js"], cwd=ROOT,
                               capture_output=True, text=True, check=True).stdout.split()
        bad = [f for f in files
               if not f.startswith(("design/", "tests/", "landing/node_modules/"))
               and any(c in (ROOT / f).read_text(encoding="utf-8", errors="ignore").lower() for c in self.OLD)]
        self.assertEqual(bad, [])

    def test_gnb_badges_meet_aa(self):
        import gnb
        self.assertNotIn("#f04452", gnb.CSS)  # 배지 빨강은 흰 바탕과 #ffeeee 모두 4.5:1 이상인 #d12c38


class TestCssDeclarations(unittest.TestCase):
    """만든 페이지 CSS 에 세미콜론이 빠져 두 선언이 붙은 곳이 없다(붙으면 둘 다 버려진다, 2026-11-30 리뷰에서 잡힌 일)."""

    def test_no_merged_declarations(self):
        import subprocess
        pat = re.compile(r"(?<![-\w])[a-z-]+:\s[^;{}]*?\s[a-z][a-z-]+:\s")
        files = subprocess.run(["git", "ls-files", "*.html"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
        bad = []
        for f in files:
            if f.startswith(("design/", "tests/")):
                continue
            text = (ROOT / f).read_text(encoding="utf-8", errors="ignore")
            for style in re.findall(r"<style[^>]*>(.*?)</style>", text, re.S):
                bad += [f"{f}: {d.strip()[:80]}" for blk in re.findall(r"\{([^{}]*)\}", style) for d in blk.split(";") if pat.search(d)]
        self.assertEqual(bad, [])


class TestReviewPagesOutOfSearch(unittest.TestCase):
    """주간 복습은 지난 지문 단어를 모은 페이지라 검색 제외, 광고 없음, 사이트맵에 없음(애드센스 대비, 2026-11-30 사용자 결정)."""

    def test_review_pages(self):
        pages = sorted(ROOT.glob("*/review/20*/index.html"))
        self.assertTrue(pages)
        for p in pages:
            t = p.read_text(encoding="utf-8")
            self.assertIn('<meta name="robots" content="noindex, follow">', t, p)
            self.assertNotIn("adsbygoogle", t, p)
        self.assertNotIn("/review/", (ROOT / "sitemap.xml").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
