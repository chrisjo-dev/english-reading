"""해설 언어(hl) 등록부. 학습 언어(langs.py 의 LANGS)와 따로 본다.

- ko: 지금 페이지 그대로(/<lang>/<day>/). 원본은 content/<lang>/<day>.json.
- 다른 해설 언어: 같은 날 지문을 그 언어 해설로 /<lang>/<day>/<hl>/ 에 낸다(시안 design/hl-en H02).
  주소 첫 칸이 학습 언어로 남아야 브라우저 스크립트(drill.js, 수준 기억, GA)가 그대로 돈다.
- 덧씌우기 i18n/<hl>/<lang>/<day>.json: 원본과 같은 모양으로 FIELDS 칸만 그 언어로 담는다. 파일이 있는 날만 페이지를 만든다.
  원본 content/ 는 건드리지 않는다(바꾸면 publish.yml 이 다시 발행하고 구독자 메일을 보낸다).
- 화면 문구 tools/strings/<hl>.json: {"한국어 원문": "번역"}. 렌더한 페이지에서 긴 문구부터 바꾼다.
  날짜처럼 숫자가 든 문구는 RULES 의 정규식으로 바꾼다. 바꾸고 남은 한글은 tests/test_hl.py 가 잡는다.

새 해설 언어를 붙일 때: HLS 한 줄, tools/strings/<hl>.json, (필요하면) RULES 한 줄, i18n/<hl>/<lang>/ 덧씌우기.
"""
import datetime as dt
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

HLS = {
    "ko": {"html_lang": "ko"},
    "en": {"html_lang": "en"},
}

# 덧씌우는 칸(통째로 바꾼다). levels.a 는 apply 가 따로 본다.
FIELDS = ["title_ko", "summary_ko", "topic", "chips", "keywords", "words", "points", "answers", "advanced"]
# 끊어 읽기(chunks)를 쓰는 언어(langs.py chunks=True, 독일어 등)는 sentences 도 덧씌운다: 원문(en)은 그대로, 덩어리 뜻(chunks[i][1])만 그 언어로
CHUNK_FIELDS = ["sentences"]


def fields(c):
    """이 지문에서 덧씌워야 하는 칸. 덩어리 뜻이 있는 지문만 sentences 를 더한다."""
    return FIELDS + (CHUNK_FIELDS if any(x.get("chunks") for x in c.get("sentences", [])) else [])

HANGUL = re.compile(r"[가-힣]")


def _en_date(m):
    return dt.date(int(m[1]), int(m[2]), int(m[3])).strftime("%A, %B %-d, %Y")


def _en_date_short(m):
    return dt.date(int(m[1]), int(m[2]), int(m[3])).strftime("%B %-d, %Y")


RULES = {
    "en": [
        (re.compile(r"\((\d{4})년 (\d{1,2})월 (\d{1,2})일 기사\)"), lambda m: f" (article, {_en_date_short(m)})"),
        (re.compile(r"(\d{4})년 (\d{1,2})월 (\d{1,2})일 [월화수목금토일]요일"), _en_date),
        (re.compile(r"(\d{4})년 (\d{1,2})월 (\d{1,2})일"), _en_date_short),
        (re.compile(r"약 (\d+)분"), r"About \1 min"),
        (re.compile(r"(\d+)번 문장 듣기"), r"Play sentence \1"),
    ],
}


# 기기 언어로 해설 언어 고르기(시안 design/hl-en). 한국어 페이지는 영어 해설이 있는 날만 넣는다.
# - 고른 적이 있으면(localStorage hl) 그 값을, 없으면 기기 언어 목록에 한국어가 없을 때 영어 해설로 넘긴다
# - 검색 로봇은 넘기지 않는다(한국어 페이지가 검색에서 빠지지 않게). 해설 언어 버튼(data-hl)을 누르면 그 값을 기억한다
BOT_RE = "bot|crawl|spider|slurp|yeti|daum|inspectiontool|lighthouse|headless|preview"


def auto_script(to=None):
    """to 가 있으면 조건이 맞을 때 그 주소로 넘기는 스크립트, 없으면 고른 값만 기억하는 스크립트."""
    go = ("var p=s.getItem('hl'),L=(navigator.languages||[navigator.language||'']).join(',').toLowerCase();"
          f"if(!/{BOT_RE}/i.test(navigator.userAgent)&&(p==='en'||(!p&&!/(^|,)ko/.test(L))))location.replace('{to}'+location.search+location.hash);") if to else ""
    return ('<script id="hl-auto">try{(function(){var s=localStorage;' + go +
            "document.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('[data-hl]');"
            "if(a)try{s.setItem('hl',a.getAttribute('data-hl'))}catch(x){}});})()}catch(e){}</script>\n")


def alternates(site, lang, day):
    """한국어 페이지와 해설 언어 페이지가 서로를 가리키는 hreflang 줄(둘 다 같은 묶음을 단다)."""
    out = f'<link rel="alternate" hreflang="ko" href="{site}/{lang}/{day}/">\n'
    for hl in HLS:
        if hl != "ko" and overlay(hl, lang, day).exists():
            out += f'<link rel="alternate" hreflang="{HLS[hl]["html_lang"]}" href="{site}/{lang}/{day}/{hl}/">\n'
    return out + f'<link rel="alternate" hreflang="x-default" href="{site}/{lang}/{day}/">\n'


def overlay(hl, lang, day):
    return ROOT / "i18n" / hl / lang / f"{day}.json"


def days(hl, lang):
    """덧씌우기가 있는 날짜(새 날짜부터)."""
    d = ROOT / "i18n" / hl / lang
    return sorted((p.stem for p in d.glob("*.json")), reverse=True) if d.exists() else []


def apply(c, hl, lang, day):
    """원본 지문 c 에 덧씌우기를 얹은 새 dict. FIELDS 가 하나라도 빠지면 실패한다(빠진 칸을 한국어로 두지 않는다)."""
    o = json.loads(overlay(hl, lang, day).read_text(encoding="utf-8"))
    want = fields(c)
    miss = [f for f in want if f in c and f not in o]
    a, oa = (c.get("levels") or {}).get("a"), (o.get("levels") or {}).get("a", {})
    a_want = ["answers"] + (["sentences"] if a and any(x.get("chunks") for x in a.get("sentences", [])) else [])
    if a:
        miss += [f"levels.a.{f}" for f in a_want if f not in oa]
    if miss:
        raise SystemExit(f"i18n/{hl}/{lang}/{day}.json 에 없는 칸: {', '.join(miss)}")
    c = {**c, **{f: o[f] for f in want if f in o}}
    if a:
        c["levels"] = {**c["levels"], "a": {**a, **{f: oa[f] for f in a_want}}}
    return c


def strings(hl):
    return json.loads((ROOT / "tools" / "strings" / f"{hl}.json").read_text(encoding="utf-8"))


def translate(page, hl):
    """렌더한 페이지의 한국어 화면 문구를 hl 로 바꾼다. 숫자가 든 문구(RULES)를 먼저, 그다음 긴 문구부터.
    짧은 문구가 긴 문구 안을 먼저 바꾸지 않게 길이 순으로 돈다."""
    for rx, rep in RULES.get(hl, []):
        page = rx.sub(rep, page)
    s = strings(hl)
    for ko in sorted(s, key=len, reverse=True):
        page = page.replace(ko, s[ko])
    return page
