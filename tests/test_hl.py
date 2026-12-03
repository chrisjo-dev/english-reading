"""해설 언어 페이지(tools/hls.py, 시안 design/hl-en): 덧씌우기 모양, 남은 한글, 페이지 표시."""
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import hls  # noqa: E402

# 영어 해설 페이지에 한글로 남겨 두는 것: 브랜드 이름과 같은 날 한국어 페이지로 가는 버튼
KEEP = ["독해한입", "한국어"]  # 브랜드 이름, 메뉴 언어 고르기의 '한국어'(언어 이름은 그 언어로 쓴다)


def visible(page):
    """주석(/* */, //)을 뺀 페이지. 주석의 한국어는 화면에 나오지 않는다."""
    page = re.sub(r"/\*[\s\S]*?\*/", "", page)
    page = re.sub(r"<!--[\s\S]*?-->", "", page)
    return re.sub(r"(?<![:'\"\\])//[^\n]*", "", page)


def overlays():
    for hl in hls.HLS:
        if hl == "ko":
            continue
        for lang_dir in sorted((ROOT / "i18n" / hl).glob("*")):
            for f in sorted(lang_dir.glob("*.json")):
                yield hl, lang_dir.name, f.stem


def built(hl, lang):
    """페이지까지 만든 영어판 날짜(새 날짜부터). 예약 작업은 지문과 덧씌우기를 먼저 push 하고 publish 가 뒤이어 페이지를 만든다.
    그 사이 push 에서 도는 ci 는 아직 안 만든 날을 빼고 본다. 한국어 페이지가 있는 날(이미 발행한 날)은 영어판도 있어야 한다."""
    return [d for d in hls.days(hl, lang) if (ROOT / lang / d / "index.html").exists()]


def built_overlays():
    for hl, lang, day in overlays():
        if day in built(hl, lang):
            yield hl, lang, day


class TestOverlay(unittest.TestCase):
    def test_some_overlays(self):
        self.assertGreaterEqual(len(list(overlays())), 7)

    def test_shape_matches_original(self):
        for hl, lang, day in overlays():
            with self.subTest(f"{hl}/{lang}/{day}"):
                c = json.loads((ROOT / "content" / lang / f"{day}.json").read_text(encoding="utf-8"))
                o = json.loads(hls.overlay(hl, lang, day).read_text(encoding="utf-8"))
                self.assertFalse(hls.HANGUL.search(json.dumps(o, ensure_ascii=False)), "덧씌우기에 한글이 남았다")
                self.assertEqual([w for w, _ in o["words"]], [w for w, _ in c["words"]])
                self.assertEqual(len(o["answers"]), len(c["answers"]))
                self.assertEqual(len(o["points"]), len(c["points"]))
                for a, b in zip(o["advanced"], c["advanced"]):
                    self.assertEqual((a["word"], a["example"]), (b["word"], b["example"]))
                if c.get("levels", {}).get("a"):
                    self.assertEqual(len(o["levels"]["a"]["answers"]), len(c["levels"]["a"]["answers"]))
                merged = hls.apply(c, hl, lang, day)  # 칸이 다 있으면 실패하지 않는다
                # 원문은 그대로, 덩어리(chunks)는 원문 조각이 같고 뜻만 바뀐다(독일어처럼 끊어 읽기가 있는 지문)
                pairs = [(c["sentences"], merged["sentences"])]
                if c.get("levels", {}).get("a"):
                    pairs.append((c["levels"]["a"]["sentences"], merged["levels"]["a"]["sentences"]))
                for orig, new in pairs:
                    self.assertEqual([x["en"] for x in new], [x["en"] for x in orig])
                    self.assertEqual([[e for e, _ in x.get("chunks") or []] for x in new], [[e for e, _ in x.get("chunks") or []] for x in orig])

    def test_missing_field_fails(self):
        hl, lang, day = next(overlays())
        c = json.loads((ROOT / "content" / lang / f"{day}.json").read_text(encoding="utf-8"))
        o = json.loads(hls.overlay(hl, lang, day).read_text(encoding="utf-8"))
        real = hls.overlay
        tmp = ROOT / "tests" / "_hl_tmp.json"
        o.pop("words")
        tmp.write_text(json.dumps(o, ensure_ascii=False), encoding="utf-8")
        hls.overlay = lambda *a: tmp
        try:
            with self.assertRaises(SystemExit):
                hls.apply(c, hl, lang, day)
        finally:
            hls.overlay = real
            tmp.unlink()


class TestPages(unittest.TestCase):
    def test_hl_page(self):
        for hl, lang, day in built_overlays():
            with self.subTest(f"{lang}/{day}/{hl}"):
                page = (ROOT / lang / day / hl / "index.html").read_text(encoding="utf-8")
                self.assertIn(f'<html lang="{hls.HLS[hl]["html_lang"]}">', page)
                self.assertIn('<base href="../">', page)  # 음성, 사진은 한국어 페이지 폴더의 것을 쓴다
                self.assertNotIn('name="robots"', page)  # 검색에 노출한다
                self.assertIn(f'<link rel="alternate" hreflang="ko" href="https://dokhaehanip.com/{lang}/{day}/">', page)
                self.assertIn(f'hreflang="en" href="https://dokhaehanip.com/{lang}/{day}/en/"', page)
                self.assertIn('<script id="hl-auto">', page)
                self.assertNotIn("location.replace", page.split('<script id="hl-auto">')[1].split("</script>")[0])  # 해설 페이지는 넘기지 않는다
                self.assertIn(f'<meta property="og:image" content="https://dokhaehanip.com/{lang}/{day}/thumb.png">', page)
                self.assertIn(f'<a data-hl="ko" lang="ko" href="/{lang}/{day}/">', page)  # 메뉴 안 언어 고르기: 같은 날 한국어
                self.assertIn(f'<a data-hl="{hl}" lang="{hl}" href="/{lang}/{day}/{hl}/" aria-current="true">', page)
                self.assertIn('id="gnb-burger"', page)  # 한국어 페이지와 같은 ☰(시안 G17, G18)
                self.assertIn('<script id="hl-menu">', page)
                # 로고는 그 언어의 해설 목록으로(시안 G24). / 는 영어 사용자를 최신 영어판으로 다시 보내 제자리로 돌아왔다
                self.assertIn(f'<a class="gnb-brand" href="/{lang}/archive/{hl}/">', page)
                self.assertIn(f'<a class="gm-row" href="/{lang}/archive/{hl}/">', page)  # ☰ Past readings(시안 G25)
                if day in built(hl, lang)[:8]:  # 매일 발행은 최근 8일치만 다시 만든다(publish.py 하루 발행). 그보다 앞 페이지 메뉴는 그때 것
                    self.assertIn(f'<a class="gm-row" href="/{lang}/{built(hl, lang)[0]}/{hl}/"', page)  # ☰ Latest reading
                # 위 메뉴는 한국어 페이지와 같은 틀(로고, 언어 칩, ☰, 시안 G19, G20). 메일로 받기만 없다
                self.assertIn('id="gnb-chip"', page)
                sheet = page[page.index('id="gnb-sheet"'):page.index('id="gnb-menu"')]
                for code in ("en", "ja", "de"):
                    self.assertEqual(f'<span class="gs-badge" aria-hidden="true">{code.upper()}</span>' in sheet, bool(built(hl, code)), code)
                for gone in ('id="subscribe"', 'class="gnb-tap gnb-mail"', 'id="drill-data"', 'application/ld+json'):
                    self.assertNotIn(gone, page)
                rest = visible(page)
                for k in KEEP:
                    rest = rest.replace(k, "")
                left = sorted(set(m.group(0) for m in re.finditer(r"[^\n<>]{0,20}[가-힣]+[^\n<>]{0,20}", rest)))
                self.assertEqual(left, [], "tools/strings/%s.json 에 없는 문구" % hl)

    def test_hl_list_page(self):
        """해설 목록 /<lang>/archive/<hl>/ (시안 G26): 영어판이 있는 날을 새 날부터, 한글은 브랜드와 '한국어'만."""
        for hl in [h for h in hls.HLS if h != "ko"]:
            for lang in ("ja", "de"):
                if not built(hl, lang):
                    continue
                with self.subTest(f"{lang}/archive/{hl}"):
                    page = (ROOT / lang / "archive" / hl / "index.html").read_text(encoding="utf-8")
                    self.assertIn(f'<html lang="{hls.HLS[hl]["html_lang"]}">', page)
                    self.assertIn(f'<link rel="canonical" href="https://dokhaehanip.com/{lang}/archive/{hl}/">', page)
                    self.assertIn(f'<a class="gnb-brand" href="/{lang}/archive/{hl}/">', page)
                    self.assertIn(f'<a data-hl="ko" lang="ko" href="/{lang}/archive/">', page)
                    self.assertIn('<script id="hl-menu">', page)
                    items = re.findall(rf'<a class="item[^"]*" href="/{lang}/(\d{{4}}-\d\d-\d\d)/{hl}/">', page)
                    self.assertEqual(items, hls.days(hl, lang))
                    rest = visible(page)
                    for k in KEEP:
                        rest = rest.replace(k, "")
                    self.assertEqual(re.findall(r"[가-힣]+", rest), [])

    def test_missing_lists_days_without_matching_overlay(self):
        """빠진 날: 덧씌우기가 없는 날과, 있어도 원본과 맞지 않는 날(발행 직전 비축분으로 바뀐 날). 최근 3개 지문만 본다."""
        with tempfile.TemporaryDirectory() as t:
            old = hls.ROOT
            hls.ROOT = Path(t)
            try:
                (Path(t) / "content" / "ja").mkdir(parents=True)
                (Path(t) / "i18n" / "en" / "ja").mkdir(parents=True)
                src = ["2026-11-29", "2026-11-30", "2026-12-01", "2026-12-02"]
                for i, d in enumerate(["2026-11-30", "2026-12-01", "2026-12-02", "2026-12-03"]):
                    shutil.copy(old / "content" / "ja" / f"{src[i]}.json", Path(t) / "content" / "ja" / f"{d}.json")
                # 12-02 는 맞는 짝(원본 12-01 과 그 영어판), 12-01 은 다른 날 영어판이라 맞지 않는다, 12-03 은 없다
                shutil.copy(old / "i18n" / "en" / "ja" / "2026-12-01.json", Path(t) / "i18n" / "en" / "ja" / "2026-12-02.json")
                shutil.copy(old / "i18n" / "en" / "ja" / "2026-12-02.json", Path(t) / "i18n" / "en" / "ja" / "2026-12-01.json")
                self.assertEqual(hls.missing("en", "ja"), ["2026-12-03", "2026-12-01"])
            finally:
                hls.ROOT = old

    @unittest.skipUnless(shutil.which("node"), "node 없음")
    def test_scripts_still_parse(self):
        """문구를 바꾼 뒤에도 페이지 스크립트가 문법 오류 없이 읽혀야 한다(따옴표 든 번역이 JS 문자열을 끊은 일)."""
        for hl, lang, day in built_overlays():
            page = (ROOT / lang / day / hl / "index.html").read_text(encoding="utf-8")
            for i, js in enumerate(re.findall(r"<script(?![^>]*(?:src=|application/))[^>]*>([\s\S]*?)</script>", page)):
                with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
                    f.write(js)
                r = subprocess.run(["node", "--check", f.name], capture_output=True, text=True)
                Path(f.name).unlink()
                self.assertEqual(r.returncode, 0, f"{lang}/{day}/{hl} script {i}: {r.stderr[:300]}")

    def test_ko_page_links_only_when_overlay(self):
        for lang in ("ja",):
            for d in sorted((ROOT / lang).glob("20*-*-*"))[-10:]:
                page = (d / "index.html").read_text(encoding="utf-8")
                has = hls.overlay("en", lang, d.name).exists()
                self.assertEqual('class="hl-link" href="en/"' in page, has, d.name)
                self.assertEqual("location.replace('en/'" in page, has, d.name)  # 영어 기기 자동 전환
                self.assertEqual('<link rel="alternate" hreflang="en"' in page, has, d.name)

    def test_sitemap_and_latest(self):
        sitemap = (ROOT / "sitemap.xml").read_text(encoding="utf-8")
        latest = json.loads((ROOT / "latest.json").read_text(encoding="utf-8"))
        en_days = [(d, code) for code in latest["langs"] for d in built("en", code)]
        for d, code in en_days:
            self.assertIn(f"https://dokhaehanip.com/{code}/{d}/en/</loc>", sitemap)
        for code in {c for _, c in en_days}:  # 해설 목록(시안 G26)
            self.assertIn(f"<loc>https://dokhaehanip.com/{code}/archive/en/</loc><lastmod>{built('en', code)[0]}</lastmod>", sitemap)
        d, code = max(en_days)  # 언어를 가리지 않고 가장 새 영어판(publish.py 의 latest.json 과 같은 규칙)
        self.assertEqual(latest["hl"]["en"], f"/{code}/{d}/en/")

    def test_choice_is_kept(self):
        """고른 언어는 브라우저에 남긴다: 메뉴(gnb.SCRIPT)와 해설 페이지(auto_script) 모두 data-hl 을 누르면 저장한다."""
        import gnb
        self.assertIn("localStorage.setItem('hl',a.getAttribute('data-hl'))", gnb.SCRIPT)
        self.assertIn("s.setItem('hl',a.getAttribute('data-hl'))", hls.auto_script())
        self.assertIn('화면 언어 (Language)', gnb.LANG_PICK)
        self.assertIn('keepLang("en")', (ROOT / "landing/src/components/Nav.tsx").read_text(encoding="utf-8"))
        # 고른 값(p)이 있으면 기기 언어보다 먼저 따른다
        self.assertIn("(p==='en'||(!p&&", hls.auto_script("en/"))

    def test_bot_rule_catches_search_robots(self):
        bots = ["Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)",
                "Mozilla/5.0 (compatible; bingbot/2.0; +http://www.bing.com/bingbot.htm)",
                "Mozilla/5.0 (compatible; Yeti/1.1; +https://naver.me/spd)",
                "Mozilla/5.0 (compatible; Daum/4.1; +http://cs.daum.net/faq/15/4118.html)",
                "Mozilla/5.0 (compatible; Google-InspectionTool/1.0)"]
        for ua in bots:
            self.assertTrue(re.search(hls.BOT_RE, ua, re.I), ua)
        self.assertFalse(re.search(hls.BOT_RE, "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 Version/18.0 Mobile Safari/604.1", re.I))

    def test_landing_same_rule(self):
        src = (ROOT / "landing/src/lib/hl.ts").read_text(encoding="utf-8")
        self.assertIn(f'BOT_RE = "{hls.BOT_RE}"', src)
        self.assertIn('id="hl-auto"', (ROOT / "index.html").read_text(encoding="utf-8"))


class TestDaily(unittest.TestCase):
    """매일 영어판(tools/ROUTINE.en-notes.md): 밑그림, 확인, 원본과 안 맞는 덧씌우기 막기."""

    def test_skeleton_then_check(self):
        import shutil
        import tempfile
        from unittest import mock
        hl, lang, day = "en", "de", "2026-11-28"
        with tempfile.TemporaryDirectory() as t, mock.patch.object(hls, "ROOT", Path(t)):
            (Path(t) / "content" / lang).mkdir(parents=True)
            shutil.copy(ROOT / "content" / lang / f"{day}.json", Path(t) / "content" / lang / f"{day}.json")
            out = hls.skeleton(hl, lang, day)
            left = hls.problems(hl, lang, day)  # 밑그림은 한국어 그대로, 남은 칸의 경로를 알려 준다
            self.assertIn("한글이 남아 있음: words[0][1]", left)
            self.assertIn("한글이 남아 있음: sentences[0].chunks[0][1]", left)
            self.assertFalse(hls.has(hl, lang, day))
            shutil.copy(ROOT / "i18n" / hl / lang / f"{day}.json", out)  # 다 옮긴 판
            self.assertEqual(hls.problems(hl, lang, day), [])
            self.assertEqual(hls.days(hl, lang), [day])

    def test_swapped_passage_is_not_published(self):
        """발행 직전 비축분으로 바뀐 날: 덧씌우기가 다른 지문을 설명하므로 영어판을 내지 않는다."""
        import shutil
        import tempfile
        from unittest import mock
        hl, lang = "en", "ja"
        with tempfile.TemporaryDirectory() as t, mock.patch.object(hls, "ROOT", Path(t)):
            (Path(t) / "content" / lang).mkdir(parents=True)
            (Path(t) / "i18n" / hl / lang).mkdir(parents=True)
            shutil.copy(ROOT / "content" / lang / "2026-11-28.json", Path(t) / "content" / lang / "2026-11-29.json")  # 다른 지문
            shutil.copy(ROOT / "i18n" / hl / lang / "2026-11-29.json", Path(t) / "i18n" / hl / lang / "2026-11-29.json")
            self.assertIn("words 의 단어(첫 칸)가 원본과 다름", hls.problems(hl, lang, "2026-11-29"))
            self.assertFalse(hls.has(hl, lang, "2026-11-29"))
            self.assertEqual(hls.days(hl, lang), [])

    def test_broken_overlay_does_not_stop_publishing(self):
        """모양이 깨진 덧씌우기(칸 하나짜리 단어 등)는 예외 없이 '맞지 않음'이 되어 영어판만 빠진다(한국어 발행은 이어진다)."""
        import shutil
        import tempfile
        from unittest import mock
        hl, lang, day = "en", "de", "2026-11-28"
        good = json.loads((ROOT / "i18n" / hl / lang / f"{day}.json").read_text(encoding="utf-8"))
        broken = [
            ("words", lambda o: o["words"].__setitem__(1, [o["words"][1][0]])),
            ("chunks", lambda o: o["sentences"][0]["chunks"].__setitem__(0, ["x"])),
            ("advanced", lambda o: o["advanced"].__setitem__(0, "x")),
            ("chips", lambda o: o.__setitem__("chips", [])),
            ("meaning", lambda o: o["words"][0].__setitem__(1, " ")),
            ("points body", lambda o: o["points"][0].pop("body")),
            ("title number", lambda o: o.__setitem__("title_ko", 3)),
        ]
        with tempfile.TemporaryDirectory() as t, mock.patch.object(hls, "ROOT", Path(t)):
            (Path(t) / "content" / lang).mkdir(parents=True)
            (Path(t) / "i18n" / hl / lang).mkdir(parents=True)
            shutil.copy(ROOT / "content" / lang / f"{day}.json", Path(t) / "content" / lang / f"{day}.json")
            for name, spoil in broken:
                with self.subTest(name):
                    o = json.loads(json.dumps(good))
                    spoil(o)
                    (Path(t) / "i18n" / hl / lang / f"{day}.json").write_text(json.dumps(o, ensure_ascii=False), encoding="utf-8")
                    self.assertTrue(hls.problems(hl, lang, day))
                    self.assertFalse(hls.has(hl, lang, day))

    def test_top_level_not_object(self):
        import tempfile
        from unittest import mock
        with tempfile.TemporaryDirectory() as t, mock.patch.object(hls, "overlay", lambda *a: Path(t) / "x.json"):
            for bad in ("null", "3", "[]"):
                (Path(t) / "x.json").write_text(bad, encoding="utf-8")
                self.assertEqual(hls.problems("en", "de", "2026-11-28"), ["모양이 원본과 다름: 맨 위가 객체가 아님"])

    def test_english_failure_does_not_stop_korean_publish(self):
        """publish_day: 영어판 만들기가 무슨 예외를 내도 한국어 페이지는 이어서 만든다."""
        import publish
        from unittest import mock
        calls = []
        with mock.patch.object(publish, "publish_hl", side_effect=AttributeError("boom")), \
             mock.patch.object(publish.hls, "has", return_value=True), \
             mock.patch.object(publish.hls, "days", return_value=[]), \
             mock.patch.object(publish.thumb, "build"), \
             mock.patch.object(publish, "patch_page", side_effect=lambda *a: calls.append(a)), \
             mock.patch.object(publish, "neighbors", return_value=[]), \
             mock.patch.object(publish, "rebuild_lists"), mock.patch.object(publish, "rebuild_root"):
            publish.publish_day("ja", "2026-11-29", "life")
        self.assertIn(("ja", "2026-11-29"), calls)

    def test_routines_write_en_notes(self):
        for lang in ("ja", "de"):
            r = (ROOT / "tools" / f"ROUTINE.{lang}.md").read_text(encoding="utf-8")
            self.assertIn("tools/ROUTINE.en-notes.md", r)
            self.assertIn(f"git add content/{lang}/YYYY-MM-DD.json i18n/en/{lang}/YYYY-MM-DD.json", r)


class TestTranslate(unittest.TestCase):
    def test_rules_before_strings(self):
        out = hls.translate("<time>2026년 11월 29일 일요일</time> 약 4분 <b>3번 문장 듣기</b>", "en")
        self.assertEqual(out, "<time>Sunday, November 29, 2026</time> About 4 min <b>Play sentence 3</b>")


if __name__ == "__main__":
    unittest.main()
