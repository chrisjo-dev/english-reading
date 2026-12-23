"""행동 기록(계획 docs/funnel-analytics-plan.md): 예전 구역 측정 스크립트는 지우고, 모든 페이지 로더가 assets/track.js 를 붙인다."""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import late3p  # noqa: E402
import track  # noqa: E402

OLD = '<script id="track-js">\n(function(){ gtag("event","section_view") })();\n</script>\n'


class TestTrack(unittest.TestCase):
    def test_old_script_removed_and_idempotent(self):
        page = '<section class="card" id="passage"></section>\n' + OLD + '</body></html>'
        once = track.apply(page)
        self.assertNotIn('track-js', once)
        self.assertEqual(track.apply(once), once)

    def test_loader_adds_track_js_and_respects_opt_out(self):
        page = "<head>\n" + late3p.GA_OLD + late3p.AD_OLD + late3p.CLARITY_OLD + "</head>"
        out = late3p.apply(page)
        self.assertIn(late3p.TRACK_SRC, out)
        js = re.search(r'<script id="late-3p">(.*?)</script>', out, re.S).group(1)
        # 끈 기기(o)에서는 GA4 와 Clarity 를 부르지 않고 광고는 개인 맞춤 없이
        self.assertIn("if(!o){a('" + late3p.GA_SRC, js)
        self.assertLess(js.index("if(!o){"), js.index("clarity.ms/tag"))
        self.assertIn("requestNonPersonalizedAds=1", js)
        self.assertIn("globalPrivacyControl", js)

    def test_landing_uses_same_loader(self):
        # 첫 화면은 랜딩 빌드라 layout.tsx 에 같은 로더를 둔다(계획 10절 끄기 (다))
        tsx = (ROOT / "landing" / "src" / "app" / "layout.tsx").read_text(encoding="utf-8")
        js = late3p.loader(True, True, True)[len('<script id="late-3p">'):-len("</script>\n")]
        self.assertIn(js.replace('"', '\\"'), tsx)

    def test_hand_written_404_uses_current_loader(self):
        page = (ROOT / "404.html").read_text(encoding="utf-8")
        self.assertEqual(late3p.apply(page), page)
        self.assertIn(late3p.TRACK_SRC, page)

    def test_weekly_mail_links_have_utm(self):
        import weekly  # noqa: E402
        ends = sorted(p.name for p in (ROOT / "en" / "review").iterdir() if p.is_dir())
        body = weekly.build_email("en", ends[-1])["body"]
        self.assertIn(f"utm_campaign=weekly-en-{ends[-1]}", body)
        self.assertNotIn("utm_campaign=weekly-en-" + ends[-1] + "&amp;utm", body)


if __name__ == "__main__":
    unittest.main()
