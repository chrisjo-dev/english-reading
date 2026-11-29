"""단어 암기 반복(이슈 #16): 카드 자료와 페이지 삽입."""
import json
import re
import sys
import unittest
import unittest.mock
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import drill  # noqa: E402

PAGE = ROOT / "en" / "2026-10-29" / "index.html"


def data_of(page):
    m = re.search(r'<script type="application/json" id="drill-data">(.*?)</script>', page, re.S)
    return json.loads(m.group(1))


class TestCards(unittest.TestCase):
    def test_en_words_with_example_audio_and_alts(self):
        cs = drill.cards("en", "2026-10-29")
        self.assertEqual([c["w"] for c in cs][:3], ["humanoid", "range from A to B", "wires"])
        insp = cs[3]
        self.assertEqual(insp["m"], "검사, 점검")
        self.assertIn("<b>inspection</b>", insp["ex"])
        self.assertTrue(insp["ek"].startswith("그 로봇들은"))
        self.assertIn("<b>inspection</b>", insp["sh"])
        self.assertEqual(insp["au"], "/en/2026-10-29/audio/w4.mp3")
        self.assertEqual(len(insp["alts"]), len(cs) - 1)
        self.assertNotIn(insp["m"], insp["alts"])

    def test_example_audio_is_the_sentence_of_the_example(self):
        """빈칸 채우기 판정 뒤 읽는 예문 음성(sa)은 카드 예문과 같은 문장의 s{k+1}.mp3 다(이슈 #23)."""
        d = json.loads((ROOT / "content" / "en" / "2026-10-29.json").read_text(encoding="utf-8"))
        plain = [re.sub(r"\*\*", "", s["en"]) for s in d["sentences"]]
        for c in drill.cards("en", "2026-10-29"):
            text = re.sub(r"<[^>]+>", "", c["ex"])
            k = plain.index(text)
            self.assertEqual(c["sa"], f"/en/2026-10-29/audio/s{k + 1}.mp3", c["w"])

    def test_example_audio_only_when_file_exists(self):
        """음성 파일이 없으면 sa 를 넣지 않는다(브라우저 음성으로 읽는다)."""
        real = Path.exists
        with unittest.mock.patch.object(Path, "exists", lambda self: False if self.name.startswith("s") and self.suffix == ".mp3" else real(self)):
            cs = drill.cards("en", "2026-10-29")
        self.assertTrue(cs)
        self.assertTrue(all("sa" not in c for c in cs))
        self.assertTrue(all("au" in c for c in cs))

    def test_ja_word_has_reading_and_ruby_example(self):
        cs = drill.cards("ja", "2026-10-29")
        c = next(x for x in cs if x["w"] == "集中する")
        self.assertEqual(c["r"], "しゅうちゅうする")
        self.assertIn("<ruby>集中<rt>しゅうちゅう</rt></ruby>", c["ex"])
        self.assertNotIn("{", c["ex"])

    def test_de_word_found_without_bold(self):
        c = next(x for x in drill.cards("de", "2026-10-29") if x["w"] == "Betrieb")
        self.assertIn("Betrieb", c["ex"])

    def test_double_s_plural_is_same_word(self):
        self.assertTrue(drill._inflected("ersatzbusse", "ersatzbus"))
        self.assertTrue(drill._inflected("ergebnissen", "ergebnis"))
        self.assertTrue(drill._inflected("wasserabweisendem", "wasserabweisend"))  # 형용사 어미 -em(3격)
        self.assertFalse(drill._inflected("bäckerei", "bäcker"))
        self.assertFalse(drill._inflected("these", "the"))

    def test_de_participle_with_ge_is_same_word(self):
        self.assertTrue(drill._inflected("festgelegt", "festlegen"))
        self.assertTrue(drill._inflected("gemacht", "machen"))
        self.assertFalse(drill._inflected("gehen", "hen"))
        self.assertFalse(drill._inflected("genau", "nau"))
        c = next(x for x in drill.cards("de", "2026-11-10") if x["w"] == "festlegen")
        self.assertIn("<b>festgelegt</b>", c["ex"])

    def test_de_present_participle_is_same_word(self):
        self.assertTrue(drill._inflected("sinkende", "sinken"))
        self.assertTrue(drill._inflected("folgenden", "folgen"))
        self.assertFalse(drill._inflected("legende", "legen"))
        c = next(x for x in drill.cards("de", "2026-11-25") if x["w"] == "sinken")
        self.assertIn("<b>sinkende</b>", c["ex"])
        self.assertEqual(c["ca"], "sinkende")

    def test_forms_find_changed_word(self):
        """규칙으로 못 맞추는 본문 꼴(treten → tritt, ziehen → gezogen)은 forms 로 찾는다."""
        c = next(x for x in drill.cards("de", "2026-11-28") if x["w"] == "treten")
        self.assertIn("<b>tritt</b>", c["ex"])
        c = next(x for x in drill.cards("de", "2026-11-29") if x["w"] == "ziehen")
        self.assertIn("<b>gezogen</b>", c["ex"])
        import check_content  # noqa: PLC0415
        bad = {"words": [["treten", "밟다"]], "sentences": [{"en": "Er **tritt** ins Wasser."}]}
        path = ROOT / "content" / "de" / "2099-01-01.json"
        self.assertEqual(len(check_content.check_word_found(bad, path)), 1)
        self.assertEqual(check_content.check_word_found({**bad, "forms": {"treten": ["tritt"]}}, path), [])
        sents = [{"en": "Er **tritt** ins Wasser."}]
        self.assertIsNone(drill._find_forms("treten", "밟다", sents)[0])
        self.assertEqual(drill._find_forms("treten", "밟다", sents, ["tritt"])[:2], (0, "tritt"))

    def test_every_word_has_an_example(self):
        for f in sorted((ROOT / "content").glob("*/*.json")):
            for c in drill.cards(f.parent.name, f.stem):
                self.assertIn("ex", c, f"{f.parent.name}/{f.stem} {c['w']}")

    def test_example_highlights_the_word_itself_and_cloze_blanks_it(self):
        c = next(x for x in drill.cards("de", "2026-10-30") if x["w"] == "Blatt")
        self.assertEqual(re.findall(r"<b>(.*?)</b>", c["ex"]), ["Blatt"])  # 전에는 Farbstoffe 를 강조했다
        self.assertEqual(c["ca"], "Blatt")
        self.assertEqual(c["cz"].count('<span class="dr-blank"></span>'), 1)
        self.assertNotIn("Blatt", c["cz"].replace("Blätter", ""))

    def test_ja_inflected_verb_cloze_drops_trailing_connective(self):
        cs = {x["w"]: x for x in drill.cards("ja", "2026-10-30")}
        self.assertEqual(cs["含む"]["ca"], "含まれています")
        self.assertEqual(cs["逃げる"]["ca"], "逃げてしまう")
        self.assertEqual(cs["滑る"]["ca"], "滑らない")

    def test_cloze_answer_must_be_a_form_of_the_word(self):
        self.assertTrue(drill._fits("teaming", "team up"))
        self.assertTrue(drill._fits("Farbstoffe", "Farbstoff"))
        self.assertFalse(drill._fits("Bäckerei", "Bäcker"))
        self.assertFalse(drill._fits("紅葉", "葉"))

    def test_every_cloze_has_one_blank_and_an_answer(self):
        for f in sorted((ROOT / "content").glob("*/*.json")):
            for c in drill.cards(f.parent.name, f.stem):
                if "cz" in c:
                    self.assertEqual(c["cz"].count("dr-blank"), 1, f"{f.stem} {c['w']}")
                    self.assertTrue(c["ca"].strip())
                    self.assertNotIn("*", c["cz"])

    def test_no_cloze_when_answer_still_shows_in_sentence(self):
        c = next(x for x in drill.cards("ja", "2026-10-30") if x["w"] == "地面")  # 문장에 地面 이 두 번 나온다
        self.assertNotIn("cz", c)
        self.assertIn("ex", c)

    def test_write_hint_hides_answer_in_parentheses(self):
        """독일어 2026-10-31: 뜻 '물가, 호숫가 (das Ufer)' 가 단어 쓰기 힌트에 답을 보여 줬다."""
        cs = {x["w"]: x for x in drill.cards("de", "2026-10-31")}
        self.assertEqual(cs["Ufer"]["m"], "물가, 호숫가 (중성 das)")  # 카드 뒷면, 뜻 고르기는 그대로
        self.assertEqual(cs["Ufer"]["mh"], "물가, 호숫가")
        self.assertEqual(cs["Hang"]["mh"], "비탈, 경사면")
        for c in cs.values():
            self.assertNotIn(c["w"].lower(), c.get("mh", c["m"]).lower())
        self.assertEqual(drill._hint("협력하다, 손잡다 (teaming up: 손잡는 중)", "team up"), "협력하다, 손잡다")
        self.assertEqual(drill._hint("마음 (비유)", "heart"), "마음 (비유)")  # 답이 없는 괄호는 둔다

    def test_check_content_rejects_answer_in_meaning(self):
        """새 지문이 뜻에 단어를 다시 쓰면 올리기 전 검사에서 막는다(그 전 지문은 페이지가 가린다)."""
        import check_content
        new = {"words": [["Ufer", "물가 (das Ufer)"], ["genes", "유전자들 (복수형)"]]}
        errs = check_content.check_word_meanings(new, ROOT / "content" / "de" / "2026-11-01.json")
        self.assertEqual(len(errs), 1)
        self.assertIn("Ufer", errs[0])
        self.assertEqual(check_content.check_word_meanings(new, ROOT / "content" / "de" / "2026-10-31.json"), [])
        self.assertEqual(len(check_content.check_word_meanings(new, ROOT / "pool" / "de" / "x.json")), 1)

    def test_irregular_form_note_allowed_and_hidden_in_write(self):
        """영어 표제어는 원형, 불규칙 변화만 괄호에 적는다(2026-11-26). 검사는 통과하고, 답과 앞부분이 같은 꼴(shelves)은 단어 쓰기 힌트에서 가린다."""
        import check_content
        new = {"words": [["shelf", "선반 (복수 shelves)"], ["rise", "오르다 (과거 rose)"], ["gene", "유전자 (gene의 복수)"]]}
        errs = check_content.check_word_meanings(new, ROOT / "pool" / "en" / "x.json")
        self.assertEqual(len(errs), 1)
        self.assertIn("gene", errs[0])
        self.assertEqual(drill._hint("선반 (복수 shelves)", "shelf"), "선반")

    def test_synonyms_reach_cards_and_are_checked(self):
        """동의어는 카드 sy 로 간다(지난 지문은 synonyms_backfill.json, 새 지문은 content 의 syn). 일본어는 읽기도 함께(2026-11-26)."""
        import check_content
        sv = next(x for x in drill.cards("en", "2026-11-26") if x["w"] == "serving")
        self.assertIn("portion", sv["sy"])
        jk = next(x for x in drill.cards("ja", "2026-10-13") if x["w"] == "近く")
        self.assertIn("近所", jk["sy"]); self.assertIn("きんじょ", jk["sy"])
        # 지난 지문 파일의 날짜와 단어가 모두 실제 지문에 있다(오타면 조용히 묻힌다)
        for lang, days in drill.SYN_BACKFILL.items():
            for day in days:
                p = ROOT / "content" / lang / f"{day}.json"
                self.assertTrue(p.exists(), p)
                self.assertEqual(check_content.check_synonyms(json.loads(p.read_text(encoding="utf-8")), p), [], p)
        bad = {"words": [["serving", "1인분"], ["exact", "정확한"], ["accurate", "정확한"]],
               "syn": {"servng": ["portion"], "serving": ["serving"], "exact": ["accurate"]}}
        self.assertEqual(len(check_content.check_synonyms(bad, ROOT / "content" / "en" / "2099-01-01.json")), 3)

    def test_lemma_headword_finds_inflected_sentence_form(self):
        """원형 표제어가 본문의 활용형을 찾아야 예문과 빈칸 채우기가 생긴다(리뷰 2026-11-26)."""
        for w, form in (("study", "studies"), ("battery", "batteries"), ("make", "making"), ("begin", "beginning"),
                        ("plan", "planned"), ("stop", "stopped"), ("gather", "gathered"), ("gene", "genes")):
            sents = [{"en": "Nothing here."}, {"en": f"They were **{form}** it yesterday."}]
            self.assertEqual(drill._find(w, sents), (1, form), w)
            self.assertTrue(drill._fits(form, w), w)
        sents = [{"en": "The **shelves** were full."}]
        self.assertEqual(drill._find_forms("shelf", "선반 (복수 shelves)", sents), (0, "shelves", "shelves"))
        self.assertEqual(drill._find_forms("rise", "오르다 (과거 rose)", [{"en": "Prices **rose** fast."}]), (0, "rose", "rose"))
        self.assertFalse(drill._inflected("cars", "care"))  # e 를 떼는 건 -ing 일 때만

    def test_de_word_found_through_umlaut_form(self):
        c = next(x for x in drill.cards("de", "2026-10-31") if x["w"] == "Hang")  # 문장에는 Hängen
        self.assertIn("<b>Hängen</b>", c["ex"])

    def test_inflected_verb_finds_example(self):
        """주요 단어가 원형(erkennen)이고 문장에는 활용형(erkennt)만 있어도 예문을 찾는다."""
        c = next(x for x in drill.cards("de", "2026-11-01") if x["w"] == "erkennen")
        self.assertIn("<b>erkennt</b>", c["ex"])
        self.assertEqual(c.get("ca"), "erkennt")
        c2 = next(x for x in drill.cards("de", "2026-11-01") if x["w"] == "abkühlen")  # 강조 없이 abkühlt 로만 나옴
        self.assertIn("<b>abkühlt</b>", c2["ex"])
        self.assertTrue(drill._inflected("erkennt", "erkennen"))
        self.assertFalse(drill._inflected("bäckerei", "bäcker"))

    def test_compound_word_does_not_steal_example(self):
        """합성어 속 일부(Bäckerei 의 Bäcker, Nebelscheinwerfer 의 Nebel)를 같은 단어로 보지 않는다."""
        de28 = {x["w"]: x for x in drill.cards("de", "2026-10-28")}
        self.assertEqual(re.findall(r"<b>(.*?)</b>", de28["Bäcker"]["ex"]), ["Bäcker"])
        de01 = {x["w"]: x for x in drill.cards("de", "2026-11-01")}
        self.assertEqual(re.findall(r"<b>(.*?)</b>", de01["Nebelscheinwerfer"]["ex"]), ["Nebelscheinwerfer"])
        de31 = {x["w"]: x for x in drill.cards("de", "2026-10-31")}
        self.assertEqual(de31["Grenze"]["ca"], "Grenze")  # 동사 grenzt 보다 같은 꼴을 먼저

    def test_short_example_keeps_enough_words_and_only_target_bold(self):
        for f in sorted((ROOT / "content").glob("*/*.json")):
            if f.parent.name == "ja":
                continue
            for c in drill.cards(f.parent.name, f.stem):
                if "sh" in c:
                    self.assertEqual(len(re.findall(r"<b>", c["sh"])), 1, f"{f.stem} {c['w']}")
                    self.assertGreaterEqual(len(re.sub(r"<[^>]+>|…", "", c["sh"]).split()), 6, f"{f.stem} {c['w']}")

    def test_missing_content_gives_no_cards(self):
        self.assertEqual(drill.cards("en", "2020-01-01"), [])


class TestApply(unittest.TestCase):
    def setUp(self):
        if not PAGE.exists():
            self.skipTest("렌더 HTML 없음")
        self.page = PAGE.read_text(encoding="utf-8")

    def test_page_has_one_of_each_part_in_order(self):
        p = self.page
        for s in ('id="dr-due"', 'id="drill"', 'id="drill-data"', '<script id="drill-js"', "/* drill-css */"):
            self.assertEqual(p.count(s), 1, s)
        self.assertLess(p.index('</header>'), p.index('id="dr-due"'))
        self.assertLess(p.index('id="dr-due"'), p.index('<div class="top">'))
        self.assertLess(p.index('id="drill"'), p.index('id="vote"'))
        self.assertIn('<div class="step">STEP 5</div>\n    <h2>오늘 단어 외우기</h2>', p)
        self.assertIn('aria-pressed="true"><b>카드로 외우기</b>', p)
        self.assertIn("7개 외우기 시작", p)
        self.assertEqual(len(data_of(p)), 7)
        self.assertNotIn("\u00b7", p[p.index("/* drill-css */"):])

    def test_apply_is_idempotent_and_replaces_old_version(self):
        self.assertEqual(drill.apply(self.page, "en", "2026-10-29"), self.page)
        old = self.page.replace(f'<script id="drill-js" data-v="{drill.VERSION}"', '<script id="drill-js" data-v="0"')
        again = drill.apply(old, "en", "2026-10-29")
        self.assertEqual(again, self.page)

    def test_page_without_words_gets_banner_only(self):
        bare = self.page.replace(f'<script id="drill-js" data-v="{drill.VERSION}"', '<script id="drill-js" data-v="0"')
        for a, b in (("<!-- drill-due -->", "<!-- /drill-due -->"), ("<!-- drill-card -->", "<!-- /drill-card -->")):
            bare = re.sub(re.escape(a) + r".*?" + re.escape(b) + r"\n\n?", "", bare, flags=re.S)
        out = drill.apply(bare, "en", "2020-01-01")
        self.assertNotIn('id="drill"', out)
        self.assertIn('id="dr-due"', out)
        self.assertEqual(data_of(out), [])

    def test_script_asset_exists(self):
        js = (ROOT / "assets" / "drill.js").read_text(encoding="utf-8")
        self.assertIn("c.mh || c.m", js)  # 단어 쓰기 힌트는 답을 가린 뜻
        self.assertIn("replace(/^(der|die|das) /, '')", js)  # 관사를 붙여 써도 정답
        for name in ("word_drill_start", "word_drill_done", "word_review_start", "drill:v1"):
            self.assertIn(name, js)
        self.assertIn("else if (S.mode !== 'card' && it.pick == null) warm();", js)  # \ubb38\uc81c\uac00 \ub098\uc62c \ub54c \ub2f5 \uc18c\ub9ac\ub97c \ubbf8\ub9ac \ubc1b\uc544 \ub454\ub2e4
        self.assertNotIn("\u00b7", js)
        self.assertNotIn('style="', js)  # CSP style-src 대비: 마크업 style 속성 없이 클래스와 CSSOM만
        # 빈칸 채우기는 보기 없이 직접 쓰고(W19, W20), 예문 속 꼴(c.ca)로 채점한다
        self.assertNotIn("빈칸에 알맞은 단어를 고르세요", js)
        self.assertIn("if (k === 'write' || k === 'cloze') {", js)
        self.assertIn("grade(it.c, f.value, kindOf(it) === 'cloze')", js)
        # 결과 화면에서 같은 단어로 다른 문제를 바로 시작한다(W15, W16)
        self.assertIn("nextTypes(tot)", js)
        self.assertIn('data-act="again"', js)
        self.assertIn("return start(S.list.map(function (x) { return x.c; }), qt2, S.kind);", js)
        self.assertIn(".dr-ntype {", drill.CSS)
        self.assertIn("빈칸 채우기<small>예문 보고 입력</small>", drill.card_html("en", "2026-11-15", [{"w": "a", "m": "b"}], 4))


class TestGuard(unittest.TestCase):
    def test_non_passage_pages_are_left_alone(self):
        arch = ROOT / "en" / "archive" / "index.html"
        if arch.exists():
            page = arch.read_text(encoding="utf-8")
            self.assertEqual(drill.apply(page, "en", "archive"), page)
        bare = "<html><head><style>\n  .gnb { }\n</style></head><body><header></header>\n<main></main></body></html>"
        self.assertEqual(drill.apply(bare, "en", "review"), bare)
        self.assertEqual(drill.apply(bare, "en", "2026-10-2"), bare)
        no_anchor = "<html><body><main></main></body></html>"
        self.assertEqual(drill.apply(no_anchor, "en", "2026-10-29"), no_anchor)
        self.assertNotEqual(drill.apply(bare, "en", "2026-10-29"), bare)


if __name__ == "__main__":
    unittest.main()

class TestGermanGenderHidden(unittest.TestCase):
    def test_quiz_meaning_has_no_gender(self):
        """독일어 명사의 성(남성 der 등)은 외울 거리라 문제(뜻 고르기 보기, 쓰기 힌트)에 보이면 안 된다."""
        pat = re.compile(r"남성|여성|중성|\((der|die|das)\b")
        for f in sorted((ROOT / "content" / "de").glob("*.json")):
            for c in drill.cards("de", f.stem):
                for text in [c.get("mh", c["m"])] + c["alts"]:
                    self.assertIsNone(pat.search(text), f"{f.stem} {c['w']}: {text}")
