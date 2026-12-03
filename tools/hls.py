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
        if hl != "ko" and has(hl, lang, day):
            out += f'<link rel="alternate" hreflang="{HLS[hl]["html_lang"]}" href="{site}/{lang}/{day}/{hl}/">\n'
    return out + f'<link rel="alternate" hreflang="x-default" href="{site}/{lang}/{day}/">\n'


def overlay(hl, lang, day):
    return ROOT / "i18n" / hl / lang / f"{day}.json"


def problems(hl, lang, day, c=None):
    """덧씌우기가 그날 원본 지문과 맞지 않는 곳(빈 목록이면 맞다). 발행 직전 비축분으로 바뀐 날은 단어부터 달라 여기서 걸린다."""
    if c is None:
        c = json.loads((ROOT / "content" / lang / f"{day}.json").read_text(encoding="utf-8"))
    try:
        o = json.loads(overlay(hl, lang, day).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return [f"읽을 수 없음: {e}"]
    if not isinstance(o, dict):
        return ["모양이 원본과 다름: 맨 위가 객체가 아님"]
    out = [f"없는 칸: {f}" for f in fields(c) if f in c and f not in o]
    try:
        out += _shape(c, o)
    except (ValueError, TypeError, AttributeError, KeyError, IndexError) as e:
        # 모양이 크게 깨진 파일도 예외로 발행을 멈추지 않고 '맞지 않음'으로 돌려준다(영어판만 빠지고 한국어 발행은 이어진다)
        out.append(f"모양이 원본과 다름: {type(e).__name__} {e}")
    out += [f"한글이 남아 있음: {p}" for p in _hangul_paths(o)]
    return out


def _text(x):
    return isinstance(x, str) and x.strip() != ""


def _shape(c, o):
    """덧씌우기 o 가 원본 c 와 같은 모양인지. 원문 칸은 같아야 하고, 옮긴 칸은 비어 있으면 안 된다."""
    out = [f"{f} 가 비어 있거나 글자가 아님" for f in ("title_ko", "topic", "summary_ko") if f in c and not _text(o.get(f))]
    for f in ("chips", "keywords"):
        if f in c and (len(o.get(f, [])) != len(c[f]) or not all(_text(x) for x in o.get(f, []))):
            out.append(f"{f} 는 원본과 같은 수의 글자여야 함")
    ow, cw = o.get("words", []), c.get("words", [])
    if [w for w, _ in ow] != [w for w, _ in cw]:
        out.append("words 의 단어(첫 칸)가 원본과 다름")
    elif not all(_text(m) for _, m in ow):
        out.append("words 의 뜻(둘째 칸)이 비어 있음")
    for f in ("answers", "points", "advanced"):
        if len(o.get(f, [])) != len(c.get(f, [])):
            out.append(f"{f} 개수가 원본과 다름")
    if not all(_text(x) for x in o.get("answers", [])):
        out.append("answers 에 빈 해석이 있음")
    if not all(_text(p["title"]) and _text(p["body"]) for p in o.get("points", [])):
        out.append("points 의 title, body 가 비어 있음")
    if any((a["word"], a["example"]) != (b["word"], b["example"]) for a, b in zip(o.get("advanced", []), c.get("advanced", []))):
        out.append("advanced 의 word, example 이 원본과 다름")
    if not all(_text(a["meaning"]) for a in o.get("advanced", [])):
        out.append("advanced 의 meaning 이 비어 있음")
    pairs = []
    if "sentences" in o:
        pairs.append(("sentences", c["sentences"], o["sentences"]))
    a = (c.get("levels") or {}).get("a")
    oa = ((o.get("levels") or {}).get("a") or {})
    if a:
        if len(oa.get("answers", [])) != len(a.get("answers", [])) or not all(_text(x) for x in oa.get("answers", [])):
            out.append("levels.a.answers 가 원본과 다르거나 비어 있음")
        if "sentences" in oa:
            pairs.append(("levels.a.sentences", a["sentences"], oa["sentences"]))
    for name, cs, os_ in pairs:
        if [x["en"] for x in os_] != [x["en"] for x in cs] or \
           [[e for e, _ in x.get("chunks") or []] for x in os_] != [[e for e, _ in x.get("chunks") or []] for x in cs]:
            out.append(f"{name} 의 원문이나 끊어 읽기 조각이 원본과 다름")
        elif not all(_text(k) for x in os_ for _, k in x.get("chunks") or []):
            out.append(f"{name} 의 끊어 읽기 뜻이 비어 있음")
    return out


def _hangul_paths(o, path=""):
    """한글이 남은 칸의 경로(예: words[3][1], points[0].body). 예약 작업이 어디를 고칠지 바로 보게."""
    if isinstance(o, str):
        return [path or "(맨 위)"] if HANGUL.search(o) else []
    if isinstance(o, dict):
        return [p for k, v in o.items() for p in _hangul_paths(v, f"{path}.{k}" if path else k)]
    if isinstance(o, list):
        return [p for i, v in enumerate(o) for p in _hangul_paths(v, f"{path}[{i}]")]
    return []


def has(hl, lang, day):
    """그날 해설 언어 페이지를 낼 수 있는가: 덧씌우기가 있고 원본과 맞다."""
    return overlay(hl, lang, day).exists() and (ROOT / "content" / lang / f"{day}.json").exists() and not problems(hl, lang, day)


def days(hl, lang):
    """해설 언어 페이지를 낼 수 있는 날짜(새 날짜부터). 원본과 맞지 않는 덧씌우기는 뺀다."""
    d = ROOT / "i18n" / hl / lang
    return sorted((p.stem for p in d.glob("*.json") if has(hl, lang, p.stem)), reverse=True) if d.exists() else []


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


def skeleton(hl, lang, day):
    """영어판 밑그림: 원본에서 덧씌울 칸만 그대로 복사한다. 예약 작업이 한국어 부분을 그 언어로 바꿔 채운다(tools/ROUTINE.en-notes.md)."""
    c = json.loads((ROOT / "content" / lang / f"{day}.json").read_text(encoding="utf-8"))
    o = {f: c[f] for f in fields(c) if f in c}
    a = (c.get("levels") or {}).get("a")
    if a:
        o["levels"] = {"a": {"answers": a["answers"], **({"sentences": a["sentences"]} if any(x.get("chunks") for x in a.get("sentences", [])) else {})}}
    out = overlay(hl, lang, day)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(o, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return out


def missing(hl, lang, n=3):
    """최근 n개 지문 중 원본과 맞는 해설 덧씌우기가 없는 날. 비축분 발행(fallback)으로 올라간 날과, 발행 직전 겹침 검사로
    원본이 비축분으로 바뀌어 덧씌우기가 맞지 않게 된 날이다. 예약 작업이 채운다(시안 design/gnb-mobile G27)."""
    ds = sorted((f.stem for f in (ROOT / "content" / lang).glob("????-??-??.json")), reverse=True)[:n]
    return [d for d in ds if not has(hl, lang, d)]


if __name__ == "__main__":
    import sys
    # python3 tools/hls.py skeleton <lang> <day>  : 밑그림 쓰기
    # python3 tools/hls.py check <lang> <day>     : 원본과 맞는지, 한글이 남았는지
    # python3 tools/hls.py missing <lang>         : 최근 3개 지문 중 영어판이 빠진 날(한 줄에 하나)
    if sys.argv[1] == "missing":
        print("\n".join(missing("en", sys.argv[2])))
        raise SystemExit
    cmd, lang, day = sys.argv[1:4]
    if cmd == "skeleton":
        print(skeleton("en", lang, day))
    else:
        p = problems("en", lang, day)
        print("\n".join(p) or "ok")
        raise SystemExit(1 if p else 0)
