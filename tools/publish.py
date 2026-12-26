"""한 언어의 새 날짜 폴더를 사이트에 붙인다. 같은 날짜로 여러 번 돌려도 결과가 같다.

사용: python3 tools/publish.py en 2026-10-12 [분야]  (분야를 생략하면 content JSON 의 category)
1. 썸네일(<언어>/<날짜>/thumb.png) 생성
2. 날짜 페이지에 OG 태그, 상단 썸네일, 소개 문구, 구독 칸 삽입
3. 그 언어의 지난 지문(<언어>/archive/), 언어 첫 화면(<언어>/), 사이트 첫 화면용 latest.json 을 다시 생성
"""
import datetime as dt
import html
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import langs  # noqa: E402
import thumb  # noqa: E402
import vote  # noqa: E402
import drill  # noqa: E402
import gnb  # noqa: E402
import feedback  # noqa: E402
import late3p  # noqa: E402
import track  # noqa: E402
import karaoke  # noqa: E402
import seek  # noqa: E402
import linewrite  # noqa: E402
import quiz  # noqa: E402
import declutter  # noqa: E402
import openchat  # noqa: E402
import migrate  # noqa: E402
import hls  # noqa: E402
from render import LEVEL_SEG, MADE_HTML, date_label, page_title  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SITE = langs.SITE
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
DAYS = "월화수목금토일"

# 처음 온 사람을 위한 한 줄 소개와 구독 칸. 날짜 페이지와 지난 지문 페이지에 같이 쓴다(색은 각 페이지의 CSS 변수).
INTRO_CSS = ("  .intro { margin: 14px 0 0; font-size: 14px; line-height: 1.6; color: var(--sub); }\n"
             "  .intro a { color: var(--blue); font-weight: 600; text-decoration: none; margin-right: 6px; }\n")
SUB_CSS = (
    "  .sub { scroll-margin-top: 84px; }\n"
    "  .sub h2 { margin-bottom: 4px; }\n  .sub p { margin: 0 0 14px; font-size: 15px; color: var(--sub); }\n"
    # form은 flex-wrap:wrap — levels/note/email+button 이 각각 한 줄씩 차지한다
    "  .sub form { display: flex; flex-wrap: wrap; gap: 8px; }\n"
    "  .sub input[type='email'] { flex: 1 1 auto; min-width: 0; height: 48px; border: 1.5px solid transparent; border-radius: 12px; background: var(--bg);"
    " padding: 0 14px; font: 400 16px Pretendard, -apple-system, sans-serif; color: var(--ink); outline: 0; }\n"
    "  .sub input[type='email']:focus { border-color: var(--blue); background: #fff; }\n"
    "  .sub button[type='submit'] { flex: none; height: 48px; padding: 0 18px; border: 0; border-radius: 12px; background: var(--blue); color: #fff;"
    " font: 700 15px Pretendard, -apple-system, sans-serif; cursor: pointer; }\n"
    "  .sub .note { margin: 10px 0 0; font-size: 13px; line-height: 1.6; color: var(--muted); }\n"
    "  .sub .levels { flex-basis: 100%; display: flex; flex-direction: column; gap: 8px; margin: 0; border: 0; padding: 0; }\n"
    "  .sub .levels legend { font-size: 14px; font-weight: 600; margin: 0 0 8px; padding: 0; }\n"
    "  .sub .lvopt { display: flex; flex-direction: column; gap: 3px; border: 1.5px solid #e2e6ea; border-radius: 10px;"
    " padding: 12px 14px; cursor: pointer; text-align: left; background: #f4f6f8; position: relative; width: 100%; box-sizing: border-box; }\n"
    "  .sub .lvopt input[type='radio'] { position: absolute; opacity: 0; width: 1px; height: 1px; pointer-events: none; }\n"
    # :has() 기반 선택 상태 (모던 브라우저)
    "  .sub .lvopt:has(input:checked),.sub .lvopt[data-checked] { background: #eff3fd; border-color: #2a52d4; }\n"
    "  .sub .lvopt .lv-t { font-size: 15px; font-weight: 700; display: flex; justify-content: space-between; align-items: center; }\n"
    "  .sub .lvopt .lv-r { font-size: 12px; color: var(--muted); }\n"
    "  .sub .lvopt .lv-d { font-size: 13px; color: var(--sub); margin-top: 2px; }\n"
    "  .sub .lvopt .lv-chk { width: 18px; height: 18px; border-radius: 50%; border: 1.5px solid #c5ccd6; flex: none;"
    " display: flex; align-items: center; justify-content: center; color: transparent; }\n"
    "  .sub .lvopt:has(input:checked) .lv-chk,.sub .lvopt[data-checked] .lv-chk { background: #2a52d4; border-color: #2a52d4; color: #fff; }\n"
)


# 모든 페이지 공통 하단: 독해한입 자체 안내 페이지 3개(시안 design/own-pages O02). 애드센스 심사에서 정책 페이지로 가는 길이 모든 페이지에 있어야 한다.
# 바닥 링크는 글자 높이 그대로 보이고 누르는 높이만 44px(위아래 여백을 음수 바깥 여백으로 되돌려 배치는 그대로)
FOOTER_A = ".site-footer a { color: #4e5968; text-decoration: none; padding: 14px 0; margin: -14px 0; }"
FOOTER_CSS = (".site-footer { max-width: 560px; margin: 0 auto; padding: 8px 20px 40px; font-size: 13px; color: #6b7684; "
              "display: flex; flex-wrap: wrap; gap: 6px 16px; } " + FOOTER_A + "\n")
FOOTER_A_OLD = ".site-footer a { color: #4e5968; text-decoration: none; }"
FOOTER_PAGES = (("/about/", "소개"), ("/privacy/", "개인정보처리방침"), ("/contact/", "연락처"))


def footer_links(cur=None):
    """하단 링크 줄. cur 는 지금 보고 있는 안내 페이지 주소(굵게, aria-current)."""
    return "".join(f'<a href="{h}"' + (' class="cur" aria-current="page"' if h == cur else "") + f'>{t}</a>' for h, t in FOOTER_PAGES)


FOOTER_HTML = f'<footer class="site-footer">{footer_links()}</footer>\n'
# 예전 하단 링크(www.wspace.ai.kr 로 나가던 4개). 지난 페이지에서 새 링크로 바꾼다
OLD_FOOTER_LINKS = ('<a href="https://www.wspace.ai.kr/">wspace 홈</a>'
                    '<a href="https://www.wspace.ai.kr/about/">소개</a><a href="https://www.wspace.ai.kr/privacy/">개인정보처리방침</a>'
                    '<a href="https://www.wspace.ai.kr/contact/">연락처</a>')


# 지문 페이지 첫 카드가 끝나는 자리. 소개 문단과 읽기 수준 세그먼트를 이 앞에 둔다
TOP_END = "\n  </div>\n\n  <section class=\"card\" id=\"passage\">"


def public_langs(current=None):
    """언어 전환에 보여 줄 언어: 공개(noindex 아님) 언어와, 지금 보고 있는 언어(비공개여도)."""
    return gnb.public_langs(current)


def intro_html(lang):
    L = langs.get(lang)
    # 메일로 받기는 위 메뉴(GNB)로 옮겼다(시안 A, 이슈 #20)
    return f'    <p class="intro">{L["intro"]} 듣고, 해석하고, AI에게 피드백을 받아 보세요.</p>\n'


# 앱 받기 줄(시안 design/no-mail N02, N04). 메일은 2026-12 에 끝났고 매일 알림은 앱이 한다. 안드로이드 앱은 준비 중
APPLE_SVG = ('<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M16.4 12.6c0-2.4 2-3.5 2-3.6-1.1-1.6-2.8-1.8-3.4-1.8-1.4-.1-2.8.9-3.5.9s-1.8-.9-3-.8C7 7.3 5.6 8.2 4.8 9.6c-1.6 2.8-.4 6.9 1.2 9.2.8 1.1 1.7 2.3 2.9 2.3 1.2-.1 1.6-.8 3-.8s1.8.8 3 .7c1.3 0 2-1.1 2.8-2.3.9-1.3 1.2-2.5 1.2-2.6 0 0-2.5-1-2.5-3.5zM14.1 5.6c.6-.8 1.1-1.8 1-2.9-.9 0-2.1.6-2.7 1.4-.6.7-1.1 1.8-1 2.8 1 .1 2.1-.5 2.7-1.3z"/></svg>')
APP_CSS = ("<style>.app-row{display:flex;align-items:center;gap:12px;margin-top:12px;padding:14px 16px;border:1px solid #e5e8eb;border-radius:16px;background:#fff}"
           ".app-row .ic{width:40px;height:40px;border-radius:10px;flex:none}.app-row .tx{flex:1;min-width:0}"
           ".app-row .tx b{display:block;font-size:15px;line-height:1.35;color:#191f28}.app-row .tx span{display:block;margin-top:2px;font-size:13px;color:#4e5968;line-height:1.4}"
           ".app-row .store{flex:none;display:inline-flex;align-items:center;gap:6px;background:#000;color:#fff;border-radius:9px;padding:8px 12px;font-size:13px;font-weight:700;text-decoration:none}"
           ".app-row .store svg{width:15px;height:15px;fill:#fff}.app-soon,.card p.app-soon{margin:8px 0 0;font-size:12px;line-height:1.5;color:#6b7684;text-align:center}"
           ".ap-h{display:block;font-size:17px}.card p.ap-s{margin:4px 0 0;font-size:14px;line-height:1.5;color:#4e5968}.card p.ap-end{margin:12px 0 0;font-size:13px;color:#6b7684;line-height:1.5}</style>")


def app_row(title, sub, where):
    """앱 아이콘, 제목과 설명, App Store 배지. where 는 누른 곳 기록 이름(assets/track.js 의 data-track)."""
    return (f'<div class="app-row"><img class="ic" src="/assets/brand/app-icon-96.png" alt="" width="40" height="40">'
            f'<div class="tx"><b>{title}</b><span>{sub}</span></div>'
            f'<a class="store" href="{gnb.APP_URL}" data-track="{where}">{APPLE_SVG}App Store</a></div>'
            '<p class="app-soon">안드로이드 앱은 준비 중이에요</p>')


# 수준 선택 카드의 언어별 문구: (기초 범위, 기초 설명, 중급 범위, 중급 설명)
LEVEL_CHOICES = {
    "en": ("A2~B1", "짧고 쉬운 문장. 영어 읽기를 다시 시작한다면",
           "B1~B2", "뉴스 기사에 가까운 문장. 긴 문장도 읽어 보고 싶다면"),
    "de": ("A2~B1", "짧고 쉬운 문장. 독일어 읽기를 막 시작했다면",
           "B1~B2", "조금 긴 문장과 B2 문법도 읽어 보고 싶다면"),
    "ja": ("N4~N5", "짧고 쉬운 문장. 일본어 읽기를 막 시작했다면",
           "N3", "조금 긴 문장과 N3 문법도 읽어 보고 싶다면"),
}


def sub_html(lang):
    """매일 알림 칸(시안 design/no-mail N02). 아침 메일은 2026-12 에 끝나서 앱 받기로 바꿨다.
    id="subscribe" 는 예전 링크(#subscribe)가 이 칸으로 오도록 그대로 둔다.
    버전 마커: data-v="9" — patch_page 가 이 값으로 이전 카드(메일 받기, data-v 8 이하)를 교체한다.
    """
    L = langs.get(lang)
    return (
        '  <section class="card sub" id="subscribe" data-v="9">' + APP_CSS + "\n"
        f"    <h2>매일 아침 {L['name']} 지문 알림</h2>\n"
        "    " + app_row("매일 알림은 앱에서", "정한 시간에 오늘 지문을 알려 드려요", "sub.app") + "\n"
        "  </section>\n"
    )


def days_of(lang):
    d = ROOT / lang
    return sorted((p.name for p in d.iterdir() if DATE_RE.fullmatch(p.name) and (p / "index.html").exists()), reverse=True) if d.exists() else []


def topic_of(lang, day):
    page = (ROOT / lang / day / "index.html").read_text(encoding="utf-8")
    return html.unescape(re.search(r"<h1>.*?<em>(.*?)</em>", page, re.S).group(1).strip())


# 기초(.en-a/.ko-a/.chunks-a)가 중급과 같은 글꼴, 해석, 끊어 읽기 모양을 갖도록 template.html 과 같은 줄로 바꾼다.
# 이 줄이 생기기 전에 만든 지난 페이지용(바뀐 줄은 다시 맞지 않으므로 여러 번 돌려도 같다).
LEVEL_A_CSS = [
    ("  .en { font-size: 18px;", "  .en, .en-a { font-size: 18px;"),
    ("  .ko { font-size: 16px;", "  .ko, .ko-a { font-size: 16px;"),
    ("  #passage .ko { font-size: 14px;", "  #passage .ko, #passage .ko-a { font-size: 14px;"),
    ("  #passage .sent.playing .en {", "  #passage .sent.playing .en, #passage .sent.playing .en-a {"),
    ("  #passage .chunks { display: none; flex-wrap: wrap; gap: 6px 0; cursor: pointer; }\n",
     "  #passage .chunks { display: none; flex-wrap: wrap; gap: 6px 0; cursor: pointer; }\n"
     "  #passage .chunks-a { flex-wrap: wrap; gap: 6px 0; cursor: pointer; }\n"),
    ("  body.chunked #passage .say > .en { display: none; }",
     "  body.chunked #passage .say > .en, body.chunked #passage .say > .en-a { display: none; }"),
    ("  body.chunked #passage .say > .ko { display: none !important; }",
     "  body.chunked #passage .say > .ko, body.chunked #passage .say > .ko-a { display: none !important; }"),
]


def label(day):
    return date_label(day)


# 화면 날짜(시안 design/seo-ui S04): 예전 <div class="date">11월 12일 목요일</div> 를
# <time class="date" datetime="2026-11-12">2026년 11월 12일 목요일</time> 로. 분야 배지는 그대로 둔다(여러 번 돌려도 같다)
DATE_TAG_RE = re.compile(r'<(div|time) class="date"[^>]*>[^<]*?((?: ?<span class="cat[^"]*">[^<]*</span>)?)</\1>')
DATE_CSS_OLD = "  .date { font-size: 14px;"
DATE_CSS_NEW = "  .date { display: block; font-size: 14px;"
MADE_CSS = "  .made { font-size: 13px; color: var(--muted); margin: 4px 0 0; line-height: 1.6; }\n"
SRC_RE = re.compile(r'( *<p class="src">.*?</p>\n)', re.S)
# 출처 제목 끝 괄호 "(매체, YYYY-MM-DD)", "(매체)", "(꼭지 이름, 매체)"
SRC_TAIL_RE = re.compile(r"\(([^()]+)\)\s*$")
INTRO_SRC_RE = re.compile(r'(<p class="intro">[^<]*?예요\.)(?: 출처: [^<]*?)?( 듣고, 해석하고)')


def date_tag(page, day):
    return DATE_TAG_RE.sub(lambda m: f'<time class="date" datetime="{day}">{date_label(day)}{m.group(2)}</time>', page, count=1)


def source_phrase(c):
    """소개 문단에 덧붙일 출처 매체 한 마디(시안 S03 B): "출처: Live Science(2013년 1월 9일 기사)." 출처가 없거나 매체를 못 읽으면 빈 문자열."""
    m = SRC_TAIL_RE.search(((c.get("source") or {}).get("title") or ""))
    if not m:
        return ""
    parts = [p.strip() for p in m.group(1).split(",")]
    day = parts.pop() if len(parts) > 1 and DATE_RE.fullmatch(parts[-1]) else None
    medium = parts[-1]
    if not medium or medium.isdigit():
        return ""
    if day:
        d = dt.date.fromisoformat(day)
        return f" 출처: {medium}({d.year}년 {d.month}월 {d.day}일 기사)."
    return f" 출처: {medium}."


def intro_source(page, c):
    return INTRO_SRC_RE.sub(lambda m: m.group(1) + html.escape(source_phrase(c), quote=False) + m.group(2), page, count=1)


# 다른 날 지문 카드(시안 design/seo-ui S10 A): 구독 카드 바로 위. 같은 언어 이전, 다음 지문. 최신 지문의 다음 칸은 안내 문구
PN_RE = re.compile(r' *<nav class="card pn" [^>]*>.*?</nav>\n', re.S)
PN_CSS_RE = re.compile(r"  /\* pn-css \*/\n.*?  /\* /pn-css \*/\n", re.S)
PN_ARROW = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 6l6 6-6 6"/></svg>'
PN_CSS = (
    "  /* pn-css */\n"
    "  .pn .pn-h { font-size: 17px; margin: 0 0 12px; }\n"
    "  .pn-i { display: flex; gap: 12px; align-items: center; padding: 12px 0; border-top: 1px solid #e5e8eb; color: inherit; text-decoration: none; }\n"
    "  .pn-h + .pn-i { border-top: 0; padding-top: 0; }\n"
    "  .pn-i img { width: 76px; height: 76px; border-radius: 12px; object-fit: cover; flex: none; background: var(--bg); }\n"
    "  .pn-t { display: flex; flex-direction: column; align-items: flex-start; gap: 3px; min-width: 0; }\n"
    "  .pn-d { font-size: 13px; font-weight: 600; color: var(--muted); }\n"
    "  .pn-d b { color: var(--sub); font-weight: 600; }\n"
    "  .pn-n { font-size: 16px; font-weight: 700; color: var(--ink); line-height: 1.4; }\n"
    "  .pn .cat { margin-left: 0; }\n"
    "  .pn-all { display: flex; align-items: center; justify-content: center; gap: 2px; height: 48px; margin-top: 12px; border-radius: 12px; background: var(--bg); font-size: 15px; font-weight: 700; color: var(--sub); text-decoration: none; }\n"
    "  .pn svg { width: 16px; height: 16px; fill: none; stroke: currentColor; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; flex: none; }\n"
    "  /* /pn-css */\n"
)


def neighbors(lang, day):
    """같은 언어에서 바로 앞, 뒤 날짜의 지문(페이지가 있는 날만). 없으면 None."""
    days = sorted(days_of(lang))
    if day not in days:
        return None, None
    i = days.index(day)
    return (days[i - 1] if i > 0 else None), (days[i + 1] if i + 1 < len(days) else None)


def pn_item(lang, d, kind):
    """이전/다음 지문 한 줄. 사진은 정사각 썸네일, 정사각 사진이 없으면 사진, 사진이 없는 날은 분야 일러스트 썸네일."""
    e = entry(lang, d)
    cf = ROOT / "content" / lang / f"{d}.json"
    c = json.loads(cf.read_text(encoding="utf-8")) if cf.exists() else {}
    name = c.get("title_ko") or e["topic"]
    folder = ROOT / lang / d
    src = next((f for f in ("thumb-sq.jpg", "photo.jpg", "thumb.png") if (folder / f).exists()), None)
    img = f'<img src="../{d}/{src}" width="76" height="76" alt="" loading="lazy" decoding="async">' if src else ""
    return (f'    <a class="pn-i" href="../{d}/">{img}<span class="pn-t"><span class="pn-d">{kind} <b>{date_label(d)}</b></span>'
            f'<span class="pn-n">{html.escape(name, quote=False)}</span><span class="cat cat-{e["cat"]}">{e["cat_label"]}</span></span></a>\n')


def pn_html(lang, day):
    L = langs.get(lang)
    prev, nxt = neighbors(lang, day)
    rows = pn_item(lang, prev, "이전 지문") if prev else ""
    if nxt:  # 내일 지문을 기다리는 칸은 두지 않는다(design/page-declutter D02)
        rows += pn_item(lang, nxt, "다음 지문")
    return ('  <nav class="card pn" aria-label="이전, 다음 지문">\n    <h2 class="pn-h">다른 날 지문</h2>\n' + rows
            + f'    <a class="pn-all" href="../archive/">{L["name"]} 지난 지문 전체 보기{PN_ARROW}</a>\n  </nav>\n')


def apply_pn(page, lang, day):
    """다른 날 지문 카드를 구독 카드 바로 위(없으면 </main> 앞)에 넣는다. 있던 카드는 이웃 날짜에 맞춰 다시 만든다(여러 번 돌려도 같다)."""
    page = PN_RE.sub("", page, count=1)
    # CSS 는 있던 자리에서 바꾼다(지우고 다시 넣으면 다른 블록과 순서가 바뀌어 매번 결과가 달라진다)
    if PN_CSS_RE.search(page):
        page = PN_CSS_RE.sub(lambda m: PN_CSS, page, count=1)
    else:
        page = page.replace("  .gnb {", PN_CSS + "  .gnb {", 1)
    nav = pn_html(lang, day)
    anchor = '  <section class="card sub"' if '  <section class="card sub"' in page else "</main>"
    return page.replace(anchor, nav + anchor, 1)


LEVEL_HEAD_OLD = "<script>try{var _ql=new URLSearchParams(location.search).get('level');if(!_ql)_ql=localStorage.getItem('read_level');if(_ql==='a')document.documentElement.classList.add('level-a')}catch(e){}</script>"
LEVEL_HEAD_NEW = "<script>try{var _lc=location.pathname.split('/')[1]||'en';var _ql=new URLSearchParams(location.search).get('level');if(!_ql){_ql=localStorage.getItem('read_level:'+_lc);if(!_ql&&_lc==='en'){var _old=localStorage.getItem('read_level');if(_old){_ql=_old;localStorage.setItem('read_level:en',_old);localStorage.removeItem('read_level');}}}if(_ql==='a')document.documentElement.classList.add('level-a')}catch(e){}</script>"


# AI 피드백 안내에서 특정 AI 서비스 이름을 빼고 '평소 쓰는 AI 채팅'으로 부른다(예전 페이지 갱신용)
MODEL_NAMES = (("ChatGPT나 Claude 같은 AI 채팅에", "평소 쓰는 AI 채팅에"), ("AI 채팅(ChatGPT, Claude 등)에", "AI 채팅에"))


# 글자색은 접근성 대비 기준(tests/test_a11y_b1_contrast.py)에 맞춰 하단 링크 줄과 같은 #6b7684
CREDIT_CSS = "  .site-footer .credit { flex-basis: 100%; font-size: 12px; color: #6b7684; }\n"


def credit_to_footer(page, lang):
    """음성 크레딧(이용 조건으로 표기해야 함)을 듣기 안내 줄 끝에서 하단 링크 줄 아래로 옮긴다(design/ja-credit J01).
    크레딧이 없는 언어나 하단 링크가 없는 페이지는 그대로 둔다. 여러 번 돌려도 같다."""
    credit = langs.LANGS.get(lang, {}).get("credit")
    if not credit or '<footer class="site-footer">' not in page:
        return page
    text = html.escape(credit)
    page = page.replace(f" {text}</p>", "</p>").replace(f" {credit}</p>", "</p>")
    span = f'<span class="credit">{text}</span>'
    if span not in page:
        at = page.index('<footer class="site-footer">')
        end = page.index("</footer>", at)
        page = page[:end] + span + page[end:]
    if CREDIT_CSS not in page:
        at = page.find("</style>", max(page.find(".site-footer {"), 0))
        page = page[:at] + CREDIT_CSS + page[at:]
    return page


def edu_level(label):
    """수준 표기에 체계 이름을 붙인다: "B1~B2" -> "CEFR B1~B2", "JLPT N3" 은 그대로, "기초 N4~N5" -> "JLPT N4~N5"."""
    v = label.replace("기초", "").strip()
    return v if v.startswith(("JLPT", "CEFR")) else (f"JLPT {v}" if v.startswith("N") else f"CEFR {v}")


ORG_ID = f"{SITE}/#organization"
WEBSITE_ID = f"{SITE}/#website"


def site_nodes():
    """운영 주체(Organization)와 사이트(WebSite) 노드. 랜딩(layout.tsx)과 같은 @id, 이름, 로고, sameAs 를 짧게 다시 정의해
    지문, 목록, 복습 페이지 안에서도 publisher, isPartOf 가 풀리게 한다(설명 같은 전체 정의는 랜딩에)."""
    return [
        {"@type": "Organization", "@id": ORG_ID, "name": langs.BRAND, "alternateName": langs.ALT_NAMES, "url": f"{SITE}/",
         "logo": {"@type": "ImageObject", "url": f"{SITE}/assets/brand/icon-512.png", "width": 512, "height": 512},
         "sameAs": langs.SAME_AS},
        {"@type": "WebSite", "@id": WEBSITE_ID, "name": langs.BRAND_ROOT, "url": f"{SITE}/", "publisher": {"@id": ORG_ID}},
    ]


def ld_script(nodes):
    """<script id="ld"> 블록. </script> 로 블록이 끊기지 않게 "</" 를 막는다."""
    data = json.dumps({"@context": "https://schema.org", "@graph": nodes}, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return f'<script type="application/ld+json" id="ld">{data}</script>\n'


def crumbs_ld(*pairs):
    """BreadcrumbList: (이름, 주소) 쌍을 순서대로."""
    return {"@type": "BreadcrumbList",
            "itemListElement": [{"@type": "ListItem", "position": i, "name": n, "item": u} for i, (n, u) in enumerate(pairs, 1)]}


def reading_ld(lang, day, c, topic, desc):
    """지문 날짜 페이지 구조화 데이터: Article + LearningResource 와 BreadcrumbList, 운영 주체와 사이트 노드.
    값은 content JSON 에 실제로 있는 것만 쓴다(출처가 없는 날은 isBasedOn 을 넣지 않는다)."""
    L = langs.get(lang)
    url = f"{SITE}/{lang}/{day}/"
    org = {"@id": ORG_ID}
    levels = [edu_level(langs.level_on(lang, day))]
    if (c.get("levels") or {}).get("a"):
        levels.append(edu_level(L.get("level_a_label", "기초 A2~B1")))
    images = [f"{url}{f}" for f in ("photo.jpg", "thumb.png") if (ROOT / lang / day / f).exists()]
    summary = c.get("summary_ko")
    summary = summary.strip() if isinstance(summary, str) else ""
    article = {
        "@type": ["Article", "LearningResource"],
        "@id": f"{url}#reading",
        "mainEntityOfPage": url,
        "url": url,
        "headline": topic,
        "alternativeHeadline": re.sub(r"\{([^{}|]+)\|[^{}|]+\}", r"\1", c["headline"]).replace("**", "") if c.get("headline") else None,
        "description": desc,
        # 화면 맨 위 요약(content 의 선택 필드 summary_ko, 시안 S03 B)이 있는 날만
        "abstract": summary or None,
        "datePublished": day,
        "dateModified": day,
        "inLanguage": lang,
        "image": images or None,
        "keywords": c.get("keywords") or None,
        "articleSection": thumb.CATS[c["category"]][0] if c.get("category") in thumb.CATS else None,
        "learningResourceType": "reading passage",
        "educationalLevel": levels if len(levels) > 1 else levels[0],
        "teaches": f"{L['name']} 독해",
        "isAccessibleForFree": True,
        "isBasedOn": ({"@type": "CreativeWork", "name": c["source"]["title"], "url": c["source"]["url"]}
                      if (c.get("source") or {}).get("url") else None),
        "author": org,
        "publisher": org,
        "isPartOf": {"@id": WEBSITE_ID},
    }
    d = dt.date.fromisoformat(day)
    crumbs = crumbs_ld((langs.BRAND, f"{SITE}/"), (f"{L['name']} 지문", f"{SITE}/{lang}/"), (f"{d.year}년 {d.month}월 {d.day}일", url))
    return ld_script([{k: v for k, v in article.items() if v is not None}, crumbs, *site_nodes()])


LD_RE = re.compile(r'<script type="application/ld\+json" id="ld">.*?</script>\n', re.S)
# 새 지문 피드 자동 발견. 지문 페이지(template.html 과 patch_page)와 목록 페이지(ARCHIVE)에 같은 줄을 둔다
ICON_LINKS = '<link rel="apple-touch-icon" href="/apple-icon.png">\n'
RSS_LINK = f'<link rel="alternate" type="application/rss+xml" title="{langs.BRAND}" href="/rss.xml">\n'
PRECONNECT = '<link rel="preconnect" href="https://cdnjs.cloudflare.com" crossorigin>\n'
# 일본어는 Google Fonts(Noto Sans JP) CSS 와 글꼴 파일 서버에도 미리 연결한다
PRECONNECT_JA = ('<link rel="preconnect" href="https://fonts.googleapis.com">\n'
                 '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n')


def patch_page(lang, day, hl="ko"):
    """hl 이 ko 가 아니면 render(lang, day, hl) 로 만든 /<lang>/<day>/<hl>/ 페이지를 다듬는다(tools/hls.py).
    시범(시안 design/hl-en H02)이라 메일 구독, 투표, 단어 연습, 이전 다음 날, 내 해석 쓰기, 의견 보내기, 기록 받기,
    구조화 데이터는 넣지 않고, 위 메뉴는 로고와 '한국어 해설' 버튼만 둔다. 마지막에 화면 문구를 그 언어로 바꾼다."""
    ko = hl == "ko"
    L = langs.get(lang)
    path = ROOT / lang / day / ("" if ko else hl) / "index.html"
    page = path.read_text(encoding="utf-8")
    url = f"{SITE}/{lang}/{day}/" + ("" if ko else f"{hl}/")
    cfile = ROOT / "content" / lang / f"{day}.json"
    c = json.loads(cfile.read_text(encoding="utf-8")) if cfile.exists() else {}
    if not ko:
        c = hls.apply(c, hl, lang, day)
    page = date_tag(page, day)
    if DATE_CSS_NEW not in page:
        page = page.replace(DATE_CSS_OLD, DATE_CSS_NEW, 1)
    # 주제를 포함한 메타 설명 (새 페이지/기존 페이지 공통으로 계산). 주제는 content 의 title_ko(h1 과 같은 값)를 먼저 쓴다
    try:
        m_topic = re.search(r"<h1>.*?<em>(.*?)</em>", page, re.S)
        topic_text = c.get("title_ko") or (html.unescape(m_topic.group(1).strip()) if m_topic else topic_of(lang, day))
    except Exception:
        topic_text = ""
    new_desc = f"{langs.level_on(lang, day)} {L['name']} 읽기 — {topic_text}. 문장별 음성과 모범 해석으로 하루 한 단락을 공부해요."
    if 'property="og:image"' not in page:
        title = html.escape(page_title(lang, day, topic_text), quote=True)
        desc_esc = html.escape(new_desc, quote=True)
        meta = (
            f'<meta name="description" content="{desc_esc}">\n'
            f'<meta property="og:type" content="article">\n'
            f'<meta property="og:site_name" content="{L["site"]}">\n'
            f'<meta property="og:title" content="{title}">\n'
            f'<meta property="og:description" content="{desc_esc}">\n'
            f'<meta property="og:url" content="{url}">\n'
            f'<meta property="og:image" content="{SITE}/{lang}/{day}/thumb.png">\n'  # 해설 언어 페이지도 한국어 폴더의 썸네일
            f'<meta property="og:image:width" content="1200">\n'
            f'<meta property="og:image:height" content="630">\n'
            f'<meta name="twitter:card" content="summary_large_image">\n'
        )
        page = page.replace("<link rel=\"stylesheet\"", meta + "<link rel=\"stylesheet\"", 1)
    else:
        # 기존 페이지: 주제를 포함한 메타 설명으로 갱신 (멱등)
        desc_esc = html.escape(new_desc, quote=True)
        page = re.sub(r'<meta name="description" content="[^"]*">', f'<meta name="description" content="{desc_esc}">', page, count=1)
        page = re.sub(r'<meta property="og:description" content="[^"]*">', f'<meta property="og:description" content="{desc_esc}">', page, count=1)
    photo = (ROOT / lang / day / "photo.jpg").exists()
    if photo and 'class="hero"' not in page:
        # 사진이 있는 날은 OG 썸네일(글씨, 그림자가 든 thumb.png) 대신 글 없는 사진을 카드 맨 위 배너로(시안 design/article-thumb P1)
        page = re.sub(r'<img class="thumb"[^>]*>\n\s*', "", page, count=1)
        page = page.replace(
            "  .gnb {",
            "  .top { position: relative; }\n  .top .hero { margin: -28px -20px 20px; aspect-ratio: 40 / 21; overflow: hidden; border-radius: var(--card-r) var(--card-r) 0 0; background: var(--bg); }\n"
            "  .top .hero img { display: block; width: 100%; height: 100%; object-fit: cover; }\n  .gnb {",
            1,
        )
        page = page.replace('<time class="date"', '<div class="hero"><img src="photo.jpg" width="1200" height="630" alt=""></div>\n    <time class="date"', 1)
    if not photo and 'class="thumb"' not in page and 'class="hero"' not in page:
        page = page.replace(
            "  .gnb {",
            "  .top { position: relative; }\n  .thumb { position: absolute; top: 18px; right: 18px; width: 76px; height: 76px; object-fit: cover; object-position: 100% 50%; }\n  .gnb {",
            1,
        )
        page = page.replace(
            '<time class="date"',
            f'<img class="thumb" src="thumb.png" width="76" height="76" alt="">\n    <time class="date"',
            1,
        )
    # 제목과 og:title: 주제, 언어와 수준, 연도(render.page_title). 예전 "○○ 읽기, 10월 20일" 제목도 이 문구로 바꾼다
    title_esc = html.escape(page_title(lang, day, topic_text), quote=True)
    page = re.sub(r"<title>[^<]*</title>", lambda m: f"<title>{title_esc}</title>", page, count=1)
    page = re.sub(r'<meta property="og:title" content="[^"]*">', lambda m: f'<meta property="og:title" content="{title_esc}">', page, count=1)
    # og:site_name 을 전체 브랜드+서비스명으로 교체
    page = re.sub(
        r'(<meta property="og:site_name" content=")[^"]+(")',
        rf'\1{html.escape(L["site"])}\2',
        page, count=1,
    )
    # favicon: icon.svg → icon-32.png (이미 교체됐으면 건드리지 않는다)
    if 'href="/icon-32.png"' not in page:
        page = page.replace(
            '<link rel="icon" href="/icon.svg" type="image/svg+xml">',
            '<link rel="icon" href="/icon-32.png" sizes="32x32" type="image/png">',
            1,
        )
    # 공개로 바뀐 언어(독일어, 2026-10-30)의 지난 페이지에서 검색엔진 숨김을 걷는다
    if ko and not L.get("noindex", False):
        page = page.replace('<meta name="robots" content="noindex">\n', "", 1)
    # 다른 언어 지난 지문 알약 줄(이슈 #19)과 예전 '다른 언어' 링크는 위 메뉴 언어 시트로 옮겼다(시안 A, 이슈 #20)
    page = page.replace('<a href="../../">다른 언어</a>', "", 1)
    page = re.sub(r'[ \t]*<p class="lang-row">.*?</p>\n', "", page, count=1)
    page = re.sub(r'<a class="lang-go" href="[^"]*">[^<]*</a>', "", page)
    page = re.sub(r"  \.intro a\.lang-go \{[^}]*\}\n", "", page)
    # 소개 문단 끝 '메일로 받기'도 위 메뉴로 옮겼다
    page = re.sub(r'(<p class="intro">[^<]*?) ?<a href="#subscribe">메일로 받기</a>(</p>)', r"\1\2", page, count=1)
    # 주소(og:url, og:image, canonical)를 지금 SITE 로 맞춘다(도메인 변경 반영, 멱등)
    page = re.sub(r'<meta property="og:url" content="[^"]*">', lambda m: f'<meta property="og:url" content="{url}">', page, count=1)
    page = re.sub(r'(<meta property="og:image" content=")https?://[^/"]+/', lambda m: f"{m.group(1)}{SITE}/", page, count=1)
    page = re.sub(r'<link rel="canonical" href="[^"]*">', lambda m: f'<link rel="canonical" href="{url}">', page, count=1)
    if 'class="site-footer"' not in page:
        page = page.replace("  .gnb {", "  " + FOOTER_CSS + "  .site-footer { padding-bottom: 32px; }\n  .gnb {", 1)
        page = page.replace("</main>", "</main>\n" + FOOTER_HTML, 1)
        page = page.replace("<link rel=\"stylesheet\"", f'<link rel="canonical" href="{url}">\n<link rel="stylesheet"', 1)
    page = page.replace(OLD_FOOTER_LINKS, footer_links(), 1)
    L_pub = langs.LANGS.get(lang, {})
    if not ko:
        if 'class="intro"' not in page:  # 구독 카드는 빼고 소개 한 줄만(시안 design/hl-en H02)
            page = page.replace("  .gnb {", INTRO_CSS + "  .gnb {", 1)
            page = page.replace(TOP_END, "\n" + intro_html(lang) + TOP_END[1:], 1)
    elif 'class="card sub"' not in page:
        # 카드가 없는 경우: email=False 언어는 구독 카드를 삽입하지 않는다(숨김 운영 중).
        # noindex 여부와 무관하게 email=True 면 카드를 삽입한다(de: noindex=True, email=True).
        if not L_pub.get("email", True):
            pass
        else:
            page = page.replace("  .gnb {", SUB_CSS + "  .intro {", 1)
            page = page.replace("  .intro {", INTRO_CSS + "  .gnb {", 1)
            page = page.replace("</main>", sub_html(lang) + "</main>", 1)
            page = page.replace(TOP_END, "\n" + intro_html(lang) + TOP_END[1:], 1)
    elif 'id="subscribe" data-v="9"' not in page:  # data-v 는 다른 요소(주제 카드 등)에도 있어 카드 표시로 본다
        # 이전 버전 카드(메일 받기 등)가 있으면 카드 HTML만 지금 카드(앱 알림)로 바꾼다
        page = re.sub(
            r'<section class="card sub"[^>]*id="subscribe"[^>]*>.*?</section>',
            sub_html(lang).strip(),
            page,
            count=1,
            flags=re.S,
        )
        # 수준 선택 CSS가 없으면 기존 .sub .note 앞에 추가하고, .sub form 에 flex-wrap 도 반영한다
        if ".sub .levels {" not in page:
            # flex-wrap 이 없는 이전 form CSS 도 교체 (→ 좁은 화면에서 이메일 입력란이 보이도록)
            page = page.replace(
                "  .sub form { display: flex; gap: 8px; }\n",
                "  .sub form { display: flex; flex-wrap: wrap; gap: 8px; }\n",
                1,
            )
            page = page.replace(
                "  .sub input { flex: 1;",
                "  .sub input[type='email'] { flex: 1 1 auto;",
                1,
            )
            SUB_EXTRA = (
                "  .sub .levels { flex-basis: 100%; display: flex; flex-direction: column; gap: 8px; margin: 0; border: 0; padding: 0; }\n"
                "  .sub .levels legend { font-size: 14px; font-weight: 600; margin: 0 0 8px; padding: 0; }\n"
                "  .sub .lvopt { display: flex; flex-direction: column; gap: 3px; border: 1.5px solid #e2e6ea; border-radius: 10px;"
                " padding: 12px 14px; cursor: pointer; text-align: left; background: #f4f6f8; position: relative; width: 100%; box-sizing: border-box; }\n"
                "  .sub .lvopt input[type='radio'] { position: absolute; opacity: 0; width: 1px; height: 1px; pointer-events: none; }\n"
                "  .sub .lvopt:has(input:checked),.sub .lvopt[data-checked] { background: #eff3fd; border-color: #2a52d4; }\n"
                "  .sub .lvopt .lv-t { font-size: 15px; font-weight: 700; display: flex; justify-content: space-between; align-items: center; }\n"
                "  .sub .lvopt .lv-r { font-size: 12px; color: var(--muted); }\n"
                "  .sub .lvopt .lv-d { font-size: 13px; color: var(--sub); margin-top: 2px; }\n"
                "  .sub .lvopt .lv-chk { width: 18px; height: 18px; border-radius: 50%; border: 1.5px solid #c5ccd6; flex: none;"
                " display: flex; align-items: center; justify-content: center; color: transparent; }\n"
                "  .sub .lvopt:has(input:checked) .lv-chk,.sub .lvopt[data-checked] .lv-chk { background: #2a52d4; border-color: #2a52d4; color: #fff; }\n"
            )
            page = page.replace("  .sub .note {", SUB_EXTRA + "  .sub .note {", 1)
    # 안내 투어의 마지막 칸(#subscribe)도 메일 대신 앱 알림으로(2026-12 메일 끝)
    page = page.replace("['#subscribe', '메일로 받기', '매일 아침 새 지문을 메일로 받아 보세요. 출근길 5분이면 충분해요.']", "['#subscribe', '매일 알림', '독해한입 앱을 받으면 정한 시간에 오늘 지문을 알려 드려요. 출근길 5분이면 충분해요.']", 1)
    page = intro_source(page, c)
    # AI 초안 표기(시안 S06 A, 링크 없이): 출처 줄 바로 아래 회색 한 줄
    if 'class="made"' not in page:
        page = SRC_RE.sub(lambda m: m.group(1) + MADE_HTML, page, count=1)
    if ".made {" not in page:
        page = page.replace("  .src a {", MADE_CSS + "  .src a {", 1)
    # 영어 기초 지문이 매일 나오므로 지난 페이지의 "기초 지문은 준비 중" 안내를 지운다(이슈 #27)
    page = re.sub(r' *<p class="note level-note">.*?</p>\n', "", page, count=1)
    if "#passage .chunks-a {" not in page:
        for old, new in LEVEL_A_CSS:
            page = page.replace(old, new, 1)
    if ko:
        page = vote.apply(page, lang, day)  # 오늘 분야 배지와 주제 반응 카드(#13)
        page = apply_pn(page, lang, day)
    # 수준 설정을 언어별로 저장한다(read_level:en 등). 템플릿만 바꾸면 지난 페이지에는 옛 공용 키가 남아 언어끼리 섞였다
    page = page.replace(LEVEL_HEAD_OLD, LEVEL_HEAD_NEW, 1)
    page = page.replace("localStorage.setItem('read_level', lp);", "localStorage.setItem('read_level:' + _gaLang, lp);")
    page = page.replace("localStorage.setItem('read_level', to);", "localStorage.setItem('read_level:' + _gaLang, to);")
    if ko:
        page = drill.apply(page, lang, day)  # 단어 암기 반복과 복습 띠(#16)
        page = quiz.apply(page, lang, day)  # 지문 아래 내용 확인 문제(design/reading-habit H01~H03)
    # a11y-b1-contrast: 대비 상향, .no 버튼 B1 크기 (모든 기존 페이지 멱등 반영)
    page = page.replace("color: #8b95a1; display: flex; flex-wrap: wrap; gap: 6px 16px; } .site-footer",
                        "color: #6b7684; display: flex; flex-wrap: wrap; gap: 6px 16px; } .site-footer")
    page = page.replace("--muted: #8b95a1", "--muted: #6b7684", 1)
    page = page.replace("--blue: #3182f6", "--blue: #2a52d4", 1)
    # 강조색을 사이트 전체 브랜드색 #2a52d4 로 통일(2026-11-30 사용자 결정 "색은 전체 통일", 시안 design/gnb-mobile U05)
    for old, new in (("#1b64da", "#2a52d4"), ("#1550b8", "#2143ad"), ("#e8f3ff", "#eff3fd"), ("rgb(27,100,218)", "rgb(42,82,212)")):
        page = page.replace(old, new)
    page = page.replace("--blue-press: #2a52d4", "--blue-press: #2143ad", 1)
    page = page.replace(
        ".no { flex: none; width: 24px; height: 24px; margin-top: 4px; border-radius: 8px;\n"
        "        background: var(--bg); color: var(--sub); font-size: 13px; font-weight: 700;\n"
        "        display: grid; place-items: center; }",
        ".no { flex: none; width: 32px; height: 32px; margin-top: 0; border-radius: 10px;\n"
        "        background: var(--bg); color: var(--sub); font-size: 13px; font-weight: 700;\n"
        "        display: grid; place-items: center; position: relative; }\n"
        "  .no::before { content: \'\'; position: absolute; inset: -6px; }",
        1,
    )
    # 휴대폰 터치 영역(2026-11-30 모바일 점검): 단어 발음 버튼은 28px 그대로 보이고 누르는 영역만 44px.
    # 도구 줄은 영어판처럼 글자가 길면 430px 폭에서 넘쳐서 줄바꿈을 늘 허용하고 2칸 배치를 480px 까지 넓힌다
    if ".wbtn::before" not in page:
        page = page.replace("color: var(--muted); cursor: pointer; display: grid; place-items: center; padding: 0; }",
                            "color: var(--muted); cursor: pointer; display: grid; place-items: center; padding: 0; position: relative; }\n"
                            "  .wbtn::before { content: ''; position: absolute; inset: -8px; }", 1)
    page = page.replace("  .tools { display: flex; gap: 8px; margin: -4px 0 16px; }",
                        "  .tools { display: flex; flex-wrap: wrap; gap: 8px; margin: -4px 0 16px; }", 1)
    page = page.replace("@media (max-width: 420px) { #passage .tools", "@media (max-width: 480px) { #passage .tools", 1)
    page = page.replace(FOOTER_A_OLD, FOOTER_A, 1)
    # 읽기 수준: 예전 '기초로 보기' 링크를 카드 맨 아래 [기초|중급] 세그먼트로(시안 A G01). 저장 키 read_level:<언어> 는 그대로
    if 'id="to-level-a"' in page:
        page = re.sub(r'<p class="level-link" id="level-link">.*?</p>\n', "", page, count=1)
        page = page.replace(LEVEL_SEG, "", 1)
        page = page.replace(TOP_END, "\n" + LEVEL_SEG + TOP_END[1:], 1)
        page = page.replace("      toLevelA.hidden = isA;\n      toLevelB.hidden = !isA;\n",
                            "      // 켜진 쪽 모양은 CSS(html.level-a)가 정한다. 여기서는 화면 읽기 프로그램용 표시만 맞춘다\n"
                            "      toLevelA.setAttribute('aria-current', String(isA));\n"
                            "      toLevelB.setAttribute('aria-current', String(!isA));\n", 1)
    # 위 메뉴(시안 A): 화면 위에 붙은 흰 바, 언어 칩 시트, PC 언어 탭. 예전 떠 있는 바와 그 CSS 는 지운다
    mail = "#subscribe" if 'id="subscribe"' in page else f"/{lang}/#subscribe"
    for old, new in MODEL_NAMES:
        page = page.replace(old, new)
    page = gnb.apply(page, lang, mail, day=True)
    if not ko:
        # 언어 시트와 로그인 버튼이 없으니 위 메뉴 스크립트도 뺀다
        page = gnb._HEADER_RE.sub(lambda m: hl_header(lang, day, hl), page, count=1)
        page = re.sub(r'<script id="gnb-js">.*?</script>\n', HL_MENU_JS, page, count=1, flags=re.S)
    page = credit_to_footer(page, lang)
    # 의견 보내기(이슈 #21): 하단 링크 위 기능 건의, 버그 제보 버튼
    if ko:
        page = feedback.apply(page, lang, url)
    # 구역 도달 측정(이슈 #24, 문법 섹션 0단계)
    page = track.apply(page)
    # 재생바 이동(이슈 #26)
    page = seek.apply(page)
    # 노래방 강조(docs/KARAOKE_PLAN.md, 시안 design/karaoke H02): 듣는 동안 단어를 따라 칠한다
    page = karaoke.apply(page, lang)
    # 문장마다 내 해석 쓰기(시안 design/mine-notes)
    if ko:
        page = linewrite.apply(page)
        page = openchat.apply(page)  # 오픈채팅 홍보 팝업(design/openchat-popup O01). declutter 가 자기 스크립트를 맨 뒤로 옮기니 그 앞에 둔다
        page = declutter.apply(page)  # 문구 정리(design/page-declutter D02)
        page = hl_link(page, lang, day)
    # 구조화 데이터(JSON-LD): 있으면 통째로 바꾸고 없으면 첫 stylesheet 앞에 넣는다(지난 페이지 백필, 도메인 변경 반영)
    ld = reading_ld(lang, day, c, topic_text, new_desc) if ko else ""
    if LD_RE.search(page):
        page = LD_RE.sub(lambda m: ld, page, count=1)
    else:
        page = page.replace('<link rel="stylesheet"', ld + '<link rel="stylesheet"', 1)
    if 'type="application/rss+xml"' not in page:
        page = page.replace(ICON_LINKS, ICON_LINKS + RSS_LINK, 1)
    # 글꼴 CDN 미리 연결과 첫 화면 사진 우선 로딩(LCP)
    if 'href="https://cdnjs.cloudflare.com" crossorigin' not in page:
        page = page.replace('<link rel="stylesheet" href="https://cdnjs.cloudflare.com', PRECONNECT + '<link rel="stylesheet" href="https://cdnjs.cloudflare.com', 1)
    # 일본어 웹 글꼴은 768px 이상에서만(langs.py head_extra 와 같게). 지난 페이지도 맞춘다
    if lang == "ja":
        page = page.replace('family=Noto+Sans+JP:wght@500;700&display=swap">', 'family=Noto+Sans+JP:wght@500;700&display=swap" media="(min-width: 768px)">', 1)
        page = page.replace('font-family: "Noto Sans JP", Pretendard, sans-serif;',
                            'font-family: "Noto Sans JP", "Hiragino Sans", "Hiragino Kaku Gothic ProN", "Noto Sans CJK JP", Pretendard, sans-serif;', 1)
    if lang == "ja" and PRECONNECT_JA not in page:
        page = page.replace('<link rel="stylesheet" href="https://fonts.googleapis.com', PRECONNECT_JA + '<link rel="stylesheet" href="https://fonts.googleapis.com', 1)
    page = page.replace('<div class="hero"><img src="photo.jpg" width="1200" height="630" alt="">',
                        '<div class="hero"><img src="photo.jpg" width="1200" height="630" alt="" fetchpriority="high">', 1)
    if ko:
        page = migrate.apply(page)  # 예전 주소의 학습 기록 받기
    else:
        page = hls.translate(page, hl)
    page = HL_HEAD_RE.sub("", page)
    if ko and hls.has("en", lang, day):
        page = page.replace('<meta charset="utf-8">', '<meta charset="utf-8">\n' + hls.auto_script("en/"), 1)
    if not ko:
        page = page.replace('<base href="../">', '<base href="../">\n' + hls.auto_script(), 1)
    if not ko or hls.has("en", lang, day):
        page = page.replace('<link rel="stylesheet"', hls.alternates(SITE, lang, day) + '<link rel="stylesheet"', 1)
    path.write_text(late3p.apply(page), encoding="utf-8")


HL_HEAD_RE = re.compile(r'<script id="hl-auto">.*?</script>\n|<link rel="alternate" hreflang="[^"]*" href="[^"]*">\n')


HL_LINK_CSS = ("  .hl-link { display: grid; grid-template-columns: 1fr auto; align-items: center; column-gap: 10px; margin: 0 0 14px;"
               " padding: 11px 14px; border: 1.5px solid #e2e6ea; border-radius: 12px; color: var(--ink); text-decoration: none;"
               " font-size: 14.5px; font-weight: 600; }\n"
               "  .hl-link small { grid-column: 1; font-size: 12.5px; font-weight: 500; color: var(--muted); margin-top: 2px; }\n"
               "  .hl-link b { grid-column: 2; grid-row: 1 / 3; color: var(--blue); font-size: 18px; }\n")
HL_LINK_RE = re.compile(r'    <a class="hl-link"[^\n]*</a>\n')


def hl_link(page, lang, day):
    """한국어 페이지 소개 아래 '영어 해설로 보기' 줄(시안 design/hl-en H01). 덧씌우기가 있는 날만, 여러 번 돌려도 같다."""
    page = HL_LINK_RE.sub("", page)
    if not hls.has("en", lang, day):
        return page
    if ".hl-link {" not in page:
        page = page.replace("  .gnb {", HL_LINK_CSS + "  .gnb {", 1)
    a = ('    <a class="hl-link" href="en/" lang="en" data-hl="en"><span>Read with English notes</span>'
         '<small>Translations and word meanings in English</small><b aria-hidden="true">›</b></a>\n')
    return page.replace(LEVEL_SEG, a + LEVEL_SEG, 1)


LANG_EN = {"en": "English", "ja": "Japanese", "de": "German"}  # 해설 언어 페이지에서 쓰는 학습 언어 이름(그 해설 언어로)


def hl_header(lang, day, hl="en"):
    """해설 언어 페이지의 위 메뉴(시안 design/gnb-mobile G19, G20, G24, G25): 한국어 페이지와 같은 틀(로고, 언어 칩, ☰).
    로고는 그 언어의 해설 목록(/<lang>/archive/<hl>/, G26)으로 간다. / 는 영어 사용자를 최신 영어판으로 다시 보내 제자리로 돌아왔다.
    ☰ 메뉴는 한국어 메뉴 순서(오늘 지문, 지난 지문, 언어, 안내 링크)에 맞추고, 영어 화면이 없는 로그인, 메일, 복습은 뺀다.
    day 가 None 이면 목록 페이지다. 화면 문구는 처음부터 그 언어로 쓴다."""
    def title(code, d):
        return json.loads(hls.overlay(hl, code, d).read_text(encoding="utf-8"))["title_ko"]
    ko_href = f"/{lang}/{day}/" if day else f"/{lang}/archive/"
    me_href = f"/{lang}/{day}/{hl}/" if day else f"/{lang}/archive/{hl}/"
    pick = (gnb.LANG_PICK.replace(" hidden>", ">", 1).replace('화면 언어 (Language)', 'Language')
            .replace('<a data-hl="ko" lang="ko" aria-current="true">', f'<a data-hl="ko" lang="ko" href="{ko_href}">')
            .replace(f'<a data-hl="{hl}" lang="{hl}">', f'<a data-hl="{hl}" lang="{hl}" href="{me_href}" aria-current="true">'))
    ds = hls.days(hl, lang)
    last = ds[0]
    cur = ' aria-current="page"' if day == last else ""
    rows = (f'  <a class="gm-row" href="/{lang}/{last}/{hl}/"{cur}><span>Latest reading<small class="gm-d">'
            f'{dt.date.fromisoformat(last).strftime("%b %-d")}, {html.escape(title(lang, last))}</small></span>{gnb.ICON_RIGHT}</a>\n')
    cur = "" if day else ' aria-current="page"'
    rows += (f'  <a class="gm-row" href="/{lang}/archive/{hl}/"{cur}><span>Past readings<small class="gm-d">'
             f'All {len(ds)} readings with English notes</small></span>{gnb.ICON_RIGHT}</a>\n')
    sheet = ""
    for code in langs.LANGS:
        ds = hls.days(hl, code)
        if not ds:
            continue
        on = code == lang
        sheet += (f'  <div class="gs-row{" on" if on else ""}"><a class="gs-tx" href="/{code}/{ds[0]}/{hl}/"' + (' aria-current="true"' if on else "") + '>'
                  f'<span class="gs-badge" aria-hidden="true">{code.upper()}</span><span class="gs-tt">'
                  f'<span class="gs-nm">{LANG_EN[code]}{gnb.ICON_CHECK if on else ""}</span>'
                  f'<span class="gs-ds">{html.escape(langs.LANGS[code]["level"])}, today: {html.escape(title(code, ds[0]))}</span></span></a></div>\n')
    return ("<!-- gnb -->\n"
            '<header class="gnb"><div class="gnb-in">'
            f'<a class="gnb-brand" href="/{lang}/archive/{hl}/"><img src="/assets/brand/duck-lying-64.png" alt="" width="40" height="26"><span>독해한입</span></a>'
            '<button class="gnb-tap gnb-chip" id="gnb-chip" type="button" aria-haspopup="dialog" aria-expanded="false" aria-controls="gnb-sheet"'
            f' aria-label="Choose a language, now {LANG_EN[lang]}"><span class="gnb-pill">{LANG_EN[lang]}{gnb.ICON_DOWN}</span></button>'
            '<button class="gnb-tap gnb-burger" id="gnb-burger" type="button" aria-haspopup="dialog" aria-expanded="false" aria-controls="gnb-menu"'
            f' aria-label="Menu"><span class="gnb-pill">{gnb.ICON_MENU}</span></button>'
            "</div></header>\n"
            '<div class="gnb-scrim" id="gnb-scrim" hidden></div>\n'
            f'<div class="gnb-sheet" id="gnb-sheet" role="dialog" aria-modal="true" aria-labelledby="gnb-sheet-h" tabindex="-1" hidden lang="{hls.HLS[hl]["html_lang"]}">\n'
            '  <div class="gs-handle"></div>\n'
            '  <p class="gs-title" id="gnb-sheet-h">Which language are you learning?</p>\n'
            '  <p class="gs-hint">Tap a language to open today’s reading with English notes</p>\n'
            + sheet +
            "</div>\n"
            f'<div class="gnb-menu" id="gnb-menu" role="dialog" aria-modal="true" aria-labelledby="gnb-menu-h" tabindex="-1" hidden lang="{hls.HLS[hl]["html_lang"]}">\n'
            f'  <div class="gm-head"><p id="gnb-menu-h">Menu</p><button class="gm-x" id="gnb-menu-x" type="button" aria-label="Close menu">{gnb.ICON_X}</button></div>\n'
            + f'  <p class="gm-sec">{LANG_EN[lang]} with English notes</p>\n' + rows + pick +
            '  <p class="gm-foot"><a href="/about/">About</a><a href="/privacy/">Privacy policy</a><a href="/contact/">Contact</a>'
            '<small style="flex-basis: 100%; padding: 0 12px; font-size: 12px; color: #6b7684;">These pages are in Korean.</small></p>\n'
            "</div>\n<!-- /gnb -->\n")



def rebuild_hl_list(lang, hl="en"):
    """해설 언어 목록 페이지 /<lang>/archive/<hl>/ (시안 design/gnb-mobile G26). 영어 해설 페이지 로고가 여기로 온다.
    한국어 지난 지문 페이지와 같은 틀(돌아가기 줄, 제목, 언어 탭, 월별 목록)에서 검색, 분야 칩, 메일 구독은 뺀다."""
    ds = hls.days(hl, lang)
    if not ds:
        return
    L = langs.get(lang)

    def title(code, d):
        return json.loads(hls.overlay(hl, code, d).read_text(encoding="utf-8"))["title_ko"]
    tabs = "".join(f'<a href="/{c}/archive/{hl}/"' + (' class="on" aria-current="page"' if c == lang else "") + f'>{LANG_EN[c]}</a>'
                   for c in langs.LANGS if hls.days(hl, c))
    groups, month = [], None
    for d in ds:
        day = dt.date.fromisoformat(d)
        if day.strftime("%B %Y") != month:
            if month is not None:
                groups.append("    </div>\n  </section>")
            month = day.strftime("%B %Y")
            groups.append(f'  <section class="month">\n    <h2>{month}</h2>\n    <div class="card">')
        pic = next((f for f in ("thumb-sq.jpg", "photo.jpg") if (ROOT / lang / d / f).exists()), None)
        img = (f'<img class="ph" src="/{lang}/{d}/{pic}" width="56" height="56" alt="" loading="lazy">' if pic
               else f'<img src="/{lang}/{d}/thumb.png" width="56" height="56" alt="" loading="lazy">')
        first = " first" if groups[-1].endswith('class="card">') else ""
        groups.append(f'      <a class="item{first}" href="/{lang}/{d}/{hl}/">{img}<span><span class="d">{day.strftime("%b %-d")}</span>'
                      f'<span class="t">{html.escape(title(lang, d))}</span></span></a>')
    groups.append("    </div>\n  </section>")
    name = f"{LANG_EN[lang]} with English notes"
    desc = f"{LANG_EN[lang]} readings ({L['level']}) with English translations, word meanings and audio. {len(ds)} readings so far."
    url = f"{SITE}/{lang}/archive/{hl}/"
    page = (HL_LIST.replace("__NAME__", name).replace("__BRAND__", langs.BRAND).replace("__DESC__", html.escape(desc, quote=True))
            .replace("__URL__", url).replace("__OG_IMAGE__", f"{SITE}/{lang}/{ds[0]}/thumb.png").replace("__HL__", hls.HLS[hl]["html_lang"])
            .replace("__GNB_CSS__", gnb.css_block()).replace("__FOOTER_CSS__", "  " + FOOTER_CSS)
            .replace("__GNB__", hl_header(lang, None, hl)).replace("__LATEST__", f"/{lang}/{ds[0]}/{hl}/")
            .replace("__TABS__", tabs).replace("__INTRO__", html.escape(desc)).replace("__GROUPS__", "\n".join(groups))
            .replace("__KO__", f"{SITE}/{lang}/archive/").replace("__GNB_JS__", HL_MENU_JS))
    out = ROOT / lang / "archive" / hl
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(late3p.apply(hls.translate(page, hl)), encoding="utf-8")  # 위 메뉴 CSS 에 남은 한국어 문구까지


HL_LIST = r"""<!doctype html>
<html lang="__HL__"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light only"><title>__NAME__ | __BRAND__</title>
<meta name="description" content="__DESC__">
<meta property="og:type" content="website"><meta property="og:site_name" content="__BRAND__">
<meta property="og:title" content="__NAME__ | __BRAND__"><meta property="og:description" content="__DESC__">
<meta property="og:url" content="__URL__"><meta property="og:image" content="__OG_IMAGE__">
<link rel="canonical" href="__URL__">
<link rel="alternate" hreflang="ko" href="__KO__"><link rel="alternate" hreflang="en" href="__URL__">
<link rel="icon" href="/icon-32.png" sizes="32x32" type="image/png"><link rel="apple-touch-icon" href="/apple-icon.png">
<link rel="preconnect" href="https://cdnjs.cloudflare.com" crossorigin>
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/pretendard/1.3.9/static/pretendard.min.css">
<script id="hl-auto">try{document.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('[data-hl]');if(a)try{localStorage.setItem('hl',a.getAttribute('data-hl'))}catch(x){}})}catch(e){}</script>
<style>
  :root { --bg: #f2f4f6; --ink: #191f28; --sub: #4e5968; --muted: #6b7684; --blue: #2a52d4; }
  body { margin: 0; background: #f2f4f6; color: #191f28; font-family: Pretendard, -apple-system, "Apple SD Gothic Neo", sans-serif; letter-spacing: -0.01em; }
  main { max-width: 560px; margin: 0 auto; padding: 20px 12px 40px; }
  h1 { font-size: 26px; font-weight: 800; margin: 0 8px 16px; letter-spacing: -0.03em; }
__GNB_CSS__  .ltabs { display: flex; gap: 6px; margin: 0 0 16px; padding: 4px; border-radius: 14px; background: #e8ebef; }
  .ltabs a { flex: 1; text-align: center; font-size: 15px; font-weight: 700; color: var(--sub); padding: 10px 0; border-radius: 10px; text-decoration: none; }
  .ltabs a.on { background: #fff; color: var(--ink); box-shadow: 0 1px 4px rgba(16,24,40,.08); }
  .back { display: inline-block; padding: 14px 0; margin: -14px 8px -2px; font-size: 14px; font-weight: 600; color: #2a52d4; text-decoration: none; }
  .intro { margin: -8px 8px 14px; font-size: 14px; line-height: 1.6; color: var(--sub); }
  .month h2 { font-size: 15px; font-weight: 700; color: #4e5968; margin: 20px 8px 8px; }
  .card { background: #fff; border-radius: 20px; padding: 4px 20px; box-shadow: 0 4px 18px rgba(16,24,40,.07); }
  .item { display: flex; align-items: center; gap: 14px; padding: 14px 0; border-top: 1px solid #f2f4f6; color: inherit; text-decoration: none; }
  .item.first { border-top: 0; }
  .item img { flex: none; width: 56px; height: 56px; object-fit: cover; object-position: 100% 50%; }
  .item img.ph { object-position: 50% 50%; border-radius: 14px; }
  .d { display: block; font-size: 14px; color: #6b7684; font-weight: 600; }
  .t { display: block; font-size: 17px; font-weight: 700; color: #191f28; margin-top: 2px; }
__FOOTER_CSS__</style>
<script async src="https://www.googletagmanager.com/gtag/js?id=G-43L9WRDB2N"></script>
<script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments);}gtag('js',new Date());gtag('config','G-43L9WRDB2N',{anonymize_ip:true});</script>
</head>
<body>
__GNB__<main>
  <a class="back" href="__LATEST__">Read the latest →</a>
  <h1>__NAME__</h1>
  <nav class="ltabs" aria-label="Language">__TABS__</nav>
  <p class="intro">__INTRO__</p>
__GROUPS__
</main>
<footer class="site-footer"><a href="/about/">About</a><a href="/privacy/">Privacy policy</a><a href="/contact/">Contact</a></footer>
__GNB_JS__</body></html>
"""

# 해설 언어 페이지 위 메뉴 열고 닫기: 언어 시트(칩)와 메뉴(☰). 동작은 gnb.SCRIPT 와 같고 한국어 문구가 없는 짧은 판이다
HL_MENU_JS = r"""<script id="hl-menu">(function(){var r=document.documentElement,s=document.getElementById('gnb-scrim'),cur=null,btn=null;
if(!s)return;
function f(){return [].slice.call(cur.querySelectorAll('a[href],button'));}
function key(e){if(e.key==='Escape'){e.preventDefault();c();return;}if(e.key!=='Tab')return;var l=f(),a=l[0],z=l[l.length-1];if(!a)return;
if(document.activeElement===cur){e.preventDefault();(e.shiftKey?z:a).focus();}else if(e.shiftKey&&document.activeElement===a){e.preventDefault();z.focus();}
else if(!e.shiftKey&&document.activeElement===z){e.preventDefault();a.focus();}else if(!cur.contains(document.activeElement)){e.preventDefault();a.focus();}}
function shut(){cur.hidden=true;s.hidden=true;btn.setAttribute('aria-expanded','false');r.classList.remove('gnb-lock');document.removeEventListener('keydown',key);}
function o(b,p){if(cur)shut();cur=p;btn=b;p.hidden=false;s.hidden=false;b.setAttribute('aria-expanded','true');r.classList.add('gnb-lock');p.focus();document.addEventListener('keydown',key);}
function c(){if(!cur)return;var b=btn;shut();cur=null;btn=null;b.focus();}
[['gnb-chip','gnb-sheet'],['gnb-burger','gnb-menu']].forEach(function(x){var b=document.getElementById(x[0]),p=document.getElementById(x[1]);
if(b&&p)b.addEventListener('click',function(){cur===p?c():o(b,p);});});
var x=document.getElementById('gnb-menu-x');if(x)x.addEventListener('click',c);s.addEventListener('click',c);
addEventListener('pageshow',function(){if(cur){shut();cur=null;btn=null;}});
var gh=document.querySelector('header.gnb');if(gh&&document.getElementById('passage')){var ly=scrollY;addEventListener('scroll',function(){var y=scrollY,dy=y-ly;if(Math.abs(dy)<4)return;
gh.classList.toggle('gnb-up',dy>0&&y>80&&!cur&&!gh.querySelector(':focus-visible'));ly=y;},{passive:true});}})();</script>
"""


def publish_hl(lang, day, hl="en"):
    """덧씌우기가 있는 날의 해설 언어 페이지를 처음부터 다시 만든다(render 다음 patch_page)."""
    import render
    render.render(lang, day, hl)
    patch_page(lang, day, hl)


def publish_hl_all():
    """모든 해설 언어 페이지를 다시 만든다. 템플릿이나 patch_page 를 바꾼 뒤 한국어 페이지와 같이 돌린다."""
    for hl in hls.HLS:
        if hl == "ko":
            continue
        for lang in langs.LANGS:
            for day in hls.days(hl, lang):
                publish_hl(lang, day, hl)
                patch_page(lang, day)  # 한국어 페이지의 영어 해설 링크
            rebuild_hl_list(lang, hl)


def redirect(to, title):
    return ('<!doctype html>\n<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f'<title>{title}</title><meta http-equiv="refresh" content="0; url={to}"><link rel="canonical" href="{to}"></head>\n'
            f'<body><p><a href="{to}">{title}(으)로 이동</a></p></body></html>\n')


def hub_title(lang):
    """언어 모음 페이지 <title>(브랜드 앞까지). 사람들이 치는 말("영어 독해 지문", "JLPT N3")을 앞에 둔다(시안 search-hub S03)."""
    L = langs.get(lang)
    if L["level"].startswith("JLPT"):
        return f"{L['level']} {L['name']} 독해 지문 모음 (음성과 해석, 무료)"
    return f"{L['name']} 독해 지문 모음 ({L['level']}, 음성과 해석, 무료)"


def level_text(lang, days):
    """목록에 실린 지문들의 수준. 기준이 바뀌기 전 지문이 섞이면 함께 적는다(예: "JLPT N3, 일부 N4~N5")."""
    L = langs.get(lang)
    old = sorted({langs.level_on(lang, d) for d in days} - {L["level"]})
    return L["level"] + (f", 일부 {'/'.join(o.removeprefix('JLPT ') for o in old)}" if old else "")


def basic_count(lang, days):
    """기초 판(levels.a)이 있는 지문 수."""
    return sum('"levels"' in (ROOT / "content" / lang / f"{d}.json").read_text(encoding="utf-8")
               for d in days if (ROOT / "content" / lang / f"{d}.json").exists())


def hub_faq(lang, days):
    L = langs.get(lang)
    lv = f"{level_text(lang, days)} 수준이에요."
    n = basic_count(lang, days) if L.get("levels") else 0
    if n:
        lab = L.get('level_a_label', '기초 A2~B1').removeprefix('기초 ')
        lv += (" 같은 이야기를 쉽게 쓴" if n == len(days) else f" {len(days)}편 중 {n}편은 같은 이야기를 쉽게 쓴") + f" 기초 판({lab})도 함께 있어요."
    return [("어느 수준에 맞나요?", lv),
            ("해석과 음성도 있나요?", "문장마다 원어민 음성, 끊어 읽기, 모범 해석이 있고 핵심 단어도 정리돼 있어요."),
            ("정말 무료인가요?", "네, 가입 없이 모든 지문을 읽을 수 있어요. 가입하면 단어 복습 기록이 남아요.")]


def faq_html(faq):
    rows = "".join(f'<details><summary>{html.escape(q)}</summary><p>{html.escape(a)}</p></details>' for q, a in faq)
    return f'  <section class="faq"><h2>자주 묻는 질문</h2><div class="card">{rows}</div></section>\n'


def faq_ld(url, faq):
    return {"@type": "FAQPage", "@id": f"{url}#faq", "url": url,
            "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]}


def topic_links(lang, cats, counts, cur=None, p="./"):
    return "".join(f'<a href="{p}{c}/"' + (' class="on" aria-current="page"' if c == cur else "")
                   + f'><b>{thumb.CATS[c][0]}</b><span>{counts[c]}편</span></a>' for c in cats)


def rebuild_lists(lang):
    L = langs.get(lang)
    days = days_of(lang)
    latest = days[0]
    entries = [entry(lang, d) for d in days]
    rdir = ROOT / lang / "review"
    reviews = sorted((p.name for p in rdir.glob("*") if p.is_dir()), reverse=True) if rdir.exists() else []
    cats = [c for c in thumb.CATS if any(e["cat"] == c for e in entries)]
    counts = {c: sum(e["cat"] == c for e in entries) for c in cats}
    cats.sort(key=lambda c: -counts[c])
    chips = "".join(
        f'<button type="button" class="chip" data-cat="{c}" aria-pressed="false">{thumb.CATS[c][0]}</button>' for c in cats
    )
    faq = hub_faq(lang, days)
    nb = basic_count(lang, days) if L.get("levels") else 0
    facts = [f"지문 {len(entries)}편", level_text(lang, days)] + ([f"{L.get('level_a_label', '기초 A2~B1')} 판 {nb}편"] if nb else []) + ["원어민 음성", "해석과 핵심 단어"]
    lead = f"매일 아침 새 {L['name']} 지문이 올라와요. {level_text(lang, days)} 수준이고, 문장마다 원어민 음성과 해석이 있어 가입 없이 무료로 읽어요."
    pages = [(ROOT / lang, "./", "../", f"{L['name']} 독해 지문 모음", entries, None),
             (ROOT / lang / "archive", "../", "../../", f"{L['name']} 지난 지문", entries, None)]
    pages += [(ROOT / lang / c, "../", "../../", f"{thumb.CATS[c][0]} {L['name']} 독해 지문", [e for e in entries if e["cat"] == c], c) for c in cats]
    for out, p, home, title, rows, cat in pages:
        hub = out == ROOT / lang
        sub = "archive/" if out.name == "archive" else ""
        tabs = "".join(f'<a href="/{c}/{sub}"' + (' class="on" aria-current="page"' if c == lang else "") + f'>{langs.LANGS[c]["name"]}</a>'
                       for c in public_langs(lang))
        groups, month = [], None
        for e in rows:
            if e["month"] != month:
                if month is not None:
                    groups.append("    </div>\n  </section>")
                month = e["month"]
                groups.append(f'  <section class="month">\n    <h2>{month}</h2>\n    <div class="card">')
            # 사진이 있는 날은 글 없는 사진을 둥근 네모로(시안 P4), 없는 날은 예전 일러스트 썸네일
            # thumb-sq.jpg(112×112 중앙 잘라낸 정사각 사진)가 있으면 우선 쓴다(용량이 더 작고 비율이 맞음)
            if (ROOT / lang / e["day"] / "thumb-sq.jpg").exists():
                img = f'<img class="ph" src="{p}{e["day"]}/thumb-sq.jpg" width="56" height="56" alt="" loading="lazy">'
            elif (ROOT / lang / e["day"] / "photo.jpg").exists():
                img = f'<img class="ph" src="{p}{e["day"]}/photo.jpg" width="56" height="56" alt="" loading="lazy">'
            else:
                img = f'<img src="{p}{e["day"]}/thumb.png" width="56" height="56" alt="" loading="lazy">'
            groups.append(
                f'      <a class="item" href="{p}{e["day"]}/" data-cat="{e["cat"]}" data-q="{html.escape(e["q"])}">'
                f'{img}'
                f'<span><span class="d">{e["label"]}<span class="c">{e["cat_label"]}</span></span>'
                f'<span class="t">{html.escape(e["topic"])}</span></span></a>'
            )
        groups.append("    </div>\n  </section>")
        review = (f'  <a class="review" href="{p}review/{reviews[0]}/"><span>이번 주 단어 복습</span><span>→</span></a>\n' if reviews and not cat else "")
        if cat:
            cname = thumb.CATS[cat][0]
            lv = level_text(lang, [e["day"] for e in rows])
            meta_desc_raw = f"{cname} 분야 {lv} {L['name']} 독해 지문 {len(rows)}편. 문장마다 원어민 음성과 해석, 핵심 단어가 있고 무료로 읽어요."
            canonical = page_url = f"{SITE}/{lang}/{cat}/"
            intro = meta_desc_raw
            extra = f'  <nav class="topics" aria-label="분야">{topic_links(lang, cats, counts, cat, "../")}</nav>\n'
            ld = ld_script([{"@type": "CollectionPage", "@id": f"{canonical}#page", "url": canonical, "name": title, "description": meta_desc_raw,
                             "inLanguage": "ko-KR", "isPartOf": {"@id": WEBSITE_ID}, "publisher": {"@id": ORG_ID},
                             "mainEntity": {"@type": "ItemList", "itemListOrder": "https://schema.org/ItemListOrderDescending", "numberOfItems": min(len(rows), LIST_LD_SIZE),
                                            "itemListElement": [{"@type": "ListItem", "position": i, "url": f"{SITE}/{lang}/{e['day']}/", "name": e["topic"]}
                                                                for i, e in enumerate(rows[:LIST_LD_SIZE], 1)]}},
                            crumbs_ld((langs.BRAND, f"{SITE}/"), (f"{L['name']} 독해 지문 모음", f"{SITE}/{lang}/"), (cname, canonical)), *site_nodes()])
        else:
            meta_desc_raw = f"{lead} 지금까지 {len(entries)}편 수록." if hub else f"{L['intro']} 지금까지 {len(entries)}편 수록."
            # 지난 지문(/archive/)은 언어 첫 화면과 목록이 같아 canonical 을 언어 첫 화면으로 모은다(사이트맵에서도 뺀다)
            canonical = f"{SITE}/{lang}/"
            page_url = canonical if hub else f"{SITE}/{lang}/archive/"
            intro = lead if hub else L["intro"]
            extra = ("  <ul class=\"facts\">" + "".join(f"<li>{html.escape(f)}</li>" for f in facts) + "</ul>\n"
                     f'  <h2 class="sec">분야별 지문</h2>\n  <nav class="topics" aria-label="분야">{topic_links(lang, cats, counts)}</nav>\n'
                     '  <h2 class="sec">날짜별 지문</h2>\n') if hub else ""
            ld = list_ld(lang, entries, meta_desc_raw, [faq_ld(canonical, faq)] if hub else [])
        page = (ARCHIVE.replace("__REVIEW__", review).replace("__OG_IMAGE__", f"{SITE}/{lang}/{latest}/thumb.png")
                .replace("__HUB__", extra).replace("__FAQ__", faq_html(faq) if hub else "")
                .replace("__TITLE__", title).replace("__ARCHIVE__", f"{p}archive/" if hub else "./" if sub else f"{p}archive/").replace("__TODAY__", f"{p}{latest}/").replace("__HOME__", home)
                .replace("__NAME__", L["name"]).replace("__GNB_CSS__", gnb.css_block()).replace("__BRAND__", langs.BRAND)
                .replace("__GNB__", gnb.header_html(lang, "#subscribe", on_archive=bool(sub))).replace("__GNB_JS__", gnb.SCRIPT)
                .replace("__SITE__", L["site"]).replace("__INTRO__", html.escape(intro)).replace("__SEARCH_EXAMPLE__", L["search_example"])
                .replace("__CHIPS__", chips).replace("__LANGTABS__", tabs).replace("__SUB_CSS__", SUB_CSS).replace("__INTRO_CSS__", INTRO_CSS)
                .replace("__SUB_HTML__", sub_html(lang)).replace("__GROUPS__", "\n".join(groups))
                .replace("__META_DESC__", html.escape(meta_desc_raw, quote=True)).replace("__CANONICAL__", canonical).replace("__FOOTER_CSS__", "  " + FOOTER_CSS).replace("__FOOTER__", FOOTER_HTML)
                .replace("__LD__", ld).replace("__RSS__", RSS_LINK))
        if hub:  # 검색 결과 제목: 검색어가 앞, 브랜드는 짧게(시안 S03)
            full = html.escape(hub_title(lang))
            page = page.replace(f"<title>{title} | {L['site']}</title>", f"<title>{full} | {langs.BRAND}</title>", 1)
            page = page.replace(f'content="{title} | {langs.BRAND}"', f'content="{full} | {langs.BRAND}"', 1)
        if cat:  # 검색 결과 제목: "과학 영어 독해 지문 16편 (B1~B2) | 독해한입"(시안 S03)
            full = html.escape(f"{title} {len(rows)}편 ({level_text(lang, [e['day'] for e in rows])})")
            page = page.replace(f"<title>{title} | {L['site']}</title>", f"<title>{full} | {langs.BRAND}</title>", 1)
            page = page.replace(f'content="{title} | {langs.BRAND}"', f'content="{full} | {langs.BRAND}"', 1)
        if cat:  # 분야 페이지는 그 분야 지문만 있어 분야 버튼 대신 분야 링크를 쓰고, 언어 탭은 그 분야로 간다
            page = re.sub(r'  <div class="chips" role="group".*?</div>\n', "", page, count=1, flags=re.S)
            page = page.replace('<nav class="ltabs"', '<nav class="ltabs" hidden', 1)
        page = feedback.apply(page, lang, page_url)
        page = migrate.apply(page)
        if L.get("noindex", False):
            page = page.replace('<link rel="stylesheet"', '<meta name="robots" content="noindex">\n<link rel="stylesheet"', 1)
        out.mkdir(parents=True, exist_ok=True)
        (out / "index.html").write_text(late3p.apply(page), encoding="utf-8")
    write_days(lang, days)
    for hl in hls.HLS:
        if hl != "ko":
            try:
                rebuild_hl_list(lang, hl)
            except Exception as e:  # noqa: BLE001  영어판 목록이 무슨 이유로 실패해도 한국어 목록과 발행은 이어 간다
                print(f"::warning::영어판 목록 {lang}/archive/{hl}/ 를 만들지 못했어요: {type(e).__name__} {e}", file=sys.stderr)



# 다른 앱(토스 미니앱 dokhaehanip-toss)이 읽는 지문 데이터. 언어 폴더 안에 두어 Pages 배포(prepare_site)에 그대로 실린다.
# /<lang>/<day>/data.json 은 content JSON 에서 내부용 칸만 뺀 것, /<lang>/days.json 은 날짜 목록(새 날부터).
# 음성은 같은 폴더의 audio/ 에 있다(s 중급 문장, a 기초 문장, w 단어, v 심화 단어, 번호는 1부터).
DATA_DROP = ("photo_scene", "from_pool")


def write_data(lang, day):
    src = ROOT / "content" / lang / f"{day}.json"
    if not src.exists() or not (ROOT / lang / day).is_dir():
        return
    c = {k: v for k, v in json.loads(src.read_text(encoding="utf-8")).items() if k not in DATA_DROP}
    (ROOT / lang / day / "data.json").write_text(json.dumps(c, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")


def write_days(lang, days):
    rows = []
    for d in days:
        src = ROOT / "content" / lang / f"{d}.json"
        c = json.loads(src.read_text(encoding="utf-8")) if src.exists() else {}
        rows.append({"day": d, "topic": c.get("topic") or topic_of(lang, d), "title": c.get("title_ko", ""), "category": c.get("category", ""),
                     "data": src.exists() and (ROOT / lang / d / "data.json").exists()})
    (ROOT / lang / "days.json").write_text(json.dumps(rows, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")

LIST_LD_SIZE = 30


def list_ld(lang, entries, desc, extra=()):
    """언어 목록 페이지 구조화 데이터: CollectionPage + ItemList(최근 지문, 최신순) + BreadcrumbList.
    /archive/ 도 canonical 이 언어 첫 화면이라 @id, url 은 언어 첫 화면으로 같게 둔다."""
    L = langs.get(lang)
    url = f"{SITE}/{lang}/"
    recent = entries[:LIST_LD_SIZE]
    page = {
        "@type": "CollectionPage", "@id": f"{url}#page", "url": url, "name": f"{L['name']} 독해 지문 모음", "description": desc,
        "inLanguage": "ko-KR", "isPartOf": {"@id": WEBSITE_ID}, "publisher": {"@id": ORG_ID},
        "mainEntity": {
            "@type": "ItemList", "itemListOrder": "https://schema.org/ItemListOrderDescending", "numberOfItems": len(recent),
            "itemListElement": [{"@type": "ListItem", "position": i, "url": f"{url}{e['day']}/", "name": e["topic"]}
                                for i, e in enumerate(recent, 1)],
        },
    }
    return ld_script([page, *extra, crumbs_ld((langs.BRAND, f"{SITE}/"), (f"{L['name']} 독해 지문 모음", url)), *site_nodes()])


def entry(lang, day):
    """목록 한 줄에 필요한 값. content JSON 이 있으면 분야와 주요 단어까지 검색어에 넣는다."""
    d = dt.date.fromisoformat(day)
    content = ROOT / "content" / lang / f"{day}.json"
    c = json.loads(content.read_text(encoding="utf-8")) if content.exists() else {}
    topic = c.get("topic") or topic_of(lang, day)
    cat = c.get("category") or thumb.WEEKDAY[d.weekday()]
    plain = lambda t: re.sub(r"\{([^{}|]+)\|([^{}|]+)\}", r"\1 \2", t)  # 후리가나 표기는 한자와 읽기 둘 다 검색되게
    words = " ".join(f"{plain(w)} {m}" for w, m in c.get("words", []))
    return {
        "day": day, "topic": topic, "cat": cat, "cat_label": thumb.CATS[cat][0],
        "label": label(day), "month": f"{d.year}년 {d.month}월",
        # 날짜로도 찾게: "10월 20일", "10/20", "2026-10-20"
        "q": f"{topic} {thumb.CATS[cat][0]} {words} {label(day)} {d.month}/{d.day} {day}".lower(),
    }


def rebuild_root():
    """사이트 첫 화면이 읽는 latest.json 을 만든다. 첫 화면(index.html)은 landing 정적 빌드로 따로 배포한다.

    noindex 언어는 latest.json 의 langs/recent 에서 제외한다(검색엔진 숨김 운영 중).

    모양: {"date", "words_total"(올라간 지문 전체의 주요 단어 수),
           "langs": {code: {"count", "latest", "topic", "sentences"(앞 4문장, 원문 표기 그대로),
                            "chips", "answer"(1번 모범 해석), "words",
                            "review"(있을 때만: 가장 최근 주간 복습 {"day", "words", "desc"})}},
           "recent"(공개 언어마다 최근 7일. 첫 화면의 이번 주 달력과 주제 띠에 씀)}
    """
    data, recent = {"date": "", "words_total": 0, "langs": {}, "recent": []}, []
    for code in langs.LANGS:
        L = langs.LANGS[code]
        if L.get("noindex", False):
            continue  # 숨김 운영 중인 언어는 latest.json 에서 제외
        days = days_of(code)
        if not days:
            continue
        content = ROOT / "content" / code / f"{days[0]}.json"
        c = json.loads(content.read_text(encoding="utf-8")) if content.exists() else {}
        data["langs"][code] = {
            "count": len(days), "latest": days[0],
            "topic": c.get("topic") or topic_of(code, days[0]),
            "sentences": [s["en"] for s in c.get("sentences", [])[:4]],
            "chips": c.get("chips", []), "answer": (c.get("answers") or [""])[0], "words": c.get("words", []),
        }
        rv = gnb.latest_review(code)  # 위 메뉴 언어 시트의 '이번 주 단어 복습' 줄이 읽는다
        if rv:
            data["langs"][code]["review"] = {"day": rv[0], "words": rv[1], "desc": gnb.review_desc(code, rv[1])}
        data["date"] = max(data["date"], days[0])
        for d in days:
            f = ROOT / "content" / code / f"{d}.json"
            if f.exists():
                data["words_total"] += len(json.loads(f.read_text(encoding="utf-8")).get("words", []))
        recent += [{"lang": code, "day": d, "topic": entry(code, d)["topic"]} for d in days[:7]]
    order = list(langs.LANGS)
    en_days = [(d, code) for code in data["langs"] for d in hls.days("en", code)]
    if en_days:
        d, code = max(en_days)
        data["hl"] = {"en": f"/{code}/{d}/en/"}
    data["recent"] = sorted(recent, key=lambda r: (r["day"], -order.index(r["lang"])), reverse=True)[:7 * len(data["langs"])]
    (ROOT / "latest.json").write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    try:  # 안내 페이지가 실패해도 지문 발행은 계속한다
        rebuild_info_pages()
        rebuild_account_pages()
    except Exception as e:
        print(f"::warning::안내 페이지 생성 실패: {type(e).__name__}: {e}")
    write_sitemap()


def root_lastmod(days):
    """첫 화면(/) 의 실제 변경일. 첫 화면 HTML 은 landing 빌드로만 바뀌고, 빌드할 때의 최신 영어 지문 날짜가 og:image 주소에 남는다.
    그 날짜를 쓰고, 찾지 못하면 가장 최근 지문 날짜를 쓴다(매일 오늘 날짜로 쓰면 바뀌지 않은 페이지가 바뀐 것처럼 보인다)."""
    f = ROOT / "index.html"
    m = re.search(r'property="og:image" content="[^"]*/(\d{4}-\d{2}-\d{2})/thumb\.png"', f.read_text(encoding="utf-8")) if f.exists() else None
    return m.group(1) if m else (max(days) if days else dt.date.today().isoformat())


def public_days():
    """공개 언어별 날짜 목록(최신순). noindex 언어는 뺀다."""
    return {code: days_of(code) for code, L in langs.LANGS.items() if not L.get("noindex", False) and days_of(code)}


def write_sitemap():
    """검색엔진용 사이트맵과 robots.txt, AI 안내(llms.txt), 새 지문 피드(rss.xml). 언어 목록, 날짜 페이지, 주간 복습을 싣는다.

    noindex 언어는 모두에서 제외한다. 지난 지문(/archive/)은 canonical 이 언어 첫 화면이라 사이트맵에 넣지 않는다(해설 목록 /archive/en/ 은 넣는다).
    """
    by_lang = public_days()
    # (url, lastmod) 쌍의 목록
    entries = [(f"{SITE}/", root_lastmod([d[0] for d in by_lang.values()]))]
    for code, days in by_lang.items():
        entries.append((f"{SITE}/{code}/", days[0]))
        # 분야 페이지(/<lang>/<분야>/): 그 분야의 가장 새 지문 날짜
        newest = {}
        for d in days:
            c = entry(code, d)["cat"]
            if c in thumb.CATS:  # rebuild_lists 가 폴더를 만드는 분야만
                newest.setdefault(c, d)
        entries += [(f"{SITE}/{code}/{c}/", d) for c, d in newest.items()]
        entries += [(f"{SITE}/{code}/{d}/", d) for d in days]
        for hl in hls.HLS:
            hd = [d for d in hls.days(hl, code) if d in days] if hl != "ko" else []
            if hd:  # 해설 목록(/<lang>/archive/<hl>/, 시안 G26)은 canonical 이 자기 주소라 싣는다. 한국어 /archive/ 와 다르다
                entries.append((f"{SITE}/{code}/archive/{hl}/", hd[0]))
            entries += [(f"{SITE}/{code}/{d}/{hl}/", d) for d in hd]
        # 주간 복습은 지난 지문 단어를 모은 페이지라 검색에 내보내지 않는다(애드센스 '가치 낮은 콘텐츠' 대비, 2026-11-30 사용자 결정)
    entries += [(f"{SITE}{h}", INFO_DATE) for h, _ in FOOTER_PAGES]
    body = "".join(f"  <url><loc>{u}</loc><lastmod>{lm}</lastmod></url>\n" for u, lm in entries)
    (ROOT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n'
                                      '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + body + "</urlset>\n", encoding="utf-8")
    # 구글은 RSS 도 사이트맵으로 읽는다. llms.txt 는 정해진 지시어가 없어 주석으로만 알린다
    # Content-Signal: 검색, AI 답변 인용, AI 학습 모두 허용(운영자 결정, 2026-11-12)
    (ROOT / "robots.txt").write_text(f"User-agent: *\nContent-Signal: search=yes, ai-input=yes, ai-train=yes\nAllow: /\nDisallow: /admin/\n\n"  # admin: 운영 화면
                                     f"Sitemap: {SITE}/sitemap.xml\nSitemap: {SITE}/rss.xml\n"
                                     f"# llms.txt: {SITE}/llms.txt\n", encoding="utf-8")
    items = feed_items(by_lang)
    (ROOT / "rss.xml").write_text(rss_xml(items[:RSS_SIZE]), encoding="utf-8")
    (ROOT / "llms.txt").write_text(llms_txt(by_lang, items), encoding="utf-8")


# 안내 페이지(/about/, /privacy/, /contact/, 시안 design/own-pages O06, O07, O08). 지문 페이지 카드 결과 같은 위 메뉴를 쓴다.
# 시행일(개인정보처리방침)과 사이트맵 lastmod. 문구를 바꾸면 이 날짜도 바꾼다(매번 오늘 날짜로 쓰지 않아 다시 만들어도 같다)
INFO_DATE = "2026-12-26"
NUM = '<span class="num">{}</span>'
INFO_CSS = """  :root { --bg: #f2f4f6; --card: #ffffff; --ink: #191f28; --sub: #4e5968; --muted: #6b7684; --blue: #2a52d4; --blue-soft: #eff3fd; --edge: #e5e8eb;
           --card-r: 20px; --card-sh: 0 4px 18px rgba(16,24,40,.07); }
  * { box-sizing: border-box; -webkit-tap-highlight-color: transparent; }
  html { -webkit-text-size-adjust: 100%; }
  body { margin: 0; background: var(--bg); color: var(--ink); font-family: Pretendard, -apple-system, BlinkMacSystemFont, "Apple SD Gothic Neo", "Noto Sans KR", "Malgun Gothic", sans-serif;
         font-size: 16px; line-height: 1.6; letter-spacing: -0.01em; word-break: keep-all; overflow-wrap: anywhere; }
  main { max-width: 560px; margin: 0 auto; padding: 0 0 calc(24px + env(safe-area-inset-bottom)); }
  .top { background: var(--card); padding: 28px 20px 24px; border-radius: var(--card-r); margin: 12px 12px 0; box-shadow: var(--card-sh); }
  .date { display: block; font-size: 14px; font-weight: 600; color: var(--blue); }
  h1 { font-size: 26px; font-weight: 800; line-height: 1.35; margin: 6px 0 12px; letter-spacing: -0.03em; }
  h1 em { font-style: normal; color: var(--blue); }
  .card { background: var(--card); border-radius: var(--card-r); margin: 12px 12px 0; padding: 22px 20px; box-shadow: var(--card-sh); }
  [id], .card { scroll-margin-top: 84px; }
  .lead { margin: 0; font-size: 16px; color: var(--sub); line-height: 1.7; }
  .eff { margin: 2px 0 0; font-size: 14px; font-weight: 600; color: var(--muted); }
  .card h2 { margin: 0 0 10px; font-size: 19px; font-weight: 800; letter-spacing: -0.03em; line-height: 1.4; }
  .card p { margin: 0 0 10px; font-size: 15px; color: var(--sub); line-height: 1.7; }
  .card p:last-child { margin-bottom: 0; }
  .card p b { color: var(--ink); }
  .num { display: inline-flex; align-items: center; justify-content: center; width: 24px; height: 24px; margin-right: 8px; border-radius: 8px; background: var(--blue-soft); color: var(--blue); font-size: 13px; font-weight: 800; vertical-align: 2px; }
  ul.dots { margin: 0; padding: 0; list-style: none; }
  ul.dots li { position: relative; padding-left: 14px; margin: 0 0 6px; font-size: 15px; color: var(--sub); line-height: 1.65; }
  ul.dots li::before { content: ""; position: absolute; left: 2px; top: 10px; width: 5px; height: 5px; border-radius: 50%; background: #c5ccd6; }
  ul.dots li b { color: var(--ink); }
  .lv { width: 100%; border-collapse: collapse; font-size: 14px; }
  .lv th, .lv td { text-align: left; padding: 10px 0; border-top: 1px solid var(--edge); vertical-align: top; }
  .lv tr:first-child th, .lv tr:first-child td { border-top: 0; }
  .lv th { width: 74px; font-weight: 700; color: var(--ink); }
  .lv td { color: var(--sub); }
  .lv td span { display: inline-block; margin: 0 6px 4px 0; padding: 3px 9px; border-radius: 999px; background: var(--bg); font-size: 13px; font-weight: 600; color: var(--sub); }
  .lv td span.b { background: var(--blue-soft); color: var(--blue); }
  .row { padding: 14px 0; border-top: 1px solid var(--edge); }
  .row:first-of-type { border-top: 0; padding-top: 4px; }
  .row h3 { margin: 0 0 4px; font-size: 15px; font-weight: 700; color: var(--ink); }
  .row p { margin: 0; font-size: 14px; }
  .row .who { display: inline-block; margin-top: 6px; padding: 3px 9px; border-radius: 6px; background: var(--bg); font-size: 12px; font-weight: 600; color: var(--muted); }
  .keys { margin: 4px 0 0; padding: 0; list-style: none; }
  .keys li { display: flex; gap: 10px; padding: 9px 0; border-top: 1px solid var(--edge); font-size: 14px; color: var(--sub); }
  .keys li:first-child { border-top: 0; }
  .keys code { flex: none; width: 128px; font: 600 12px/1.6 ui-monospace, Menlo, monospace; color: var(--ink); overflow-wrap: anywhere; }
  a.ln { color: var(--blue); font-weight: 600; text-decoration: none; }
  .tgbtn { border: 1px solid var(--edge); background: #fff; color: var(--ink); font: inherit; font-weight: 600; border-radius: 10px; padding: 9px 14px; cursor: pointer; }
  .mailbox { display: flex; align-items: center; gap: 12px; padding: 16px; border-radius: 16px; background: var(--blue-soft); }
  .mailbox svg { width: 24px; height: 24px; flex: none; fill: none; stroke: var(--blue); stroke-width: 1.8; stroke-linecap: round; stroke-linejoin: round; }
  .mailbox b { display: block; font-size: 17px; color: var(--ink); letter-spacing: 0; }
  .mailbox span { font-size: 13px; color: var(--sub); }
  .btn { display: flex; align-items: center; justify-content: center; height: 52px; margin-top: 12px; border-radius: 14px; background: var(--blue); color: #fff; font-size: 16px; font-weight: 700; text-decoration: none; }
  .toc { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 14px; }
  .toc a { padding: 6px 11px; border-radius: 999px; background: var(--bg); font-size: 13px; font-weight: 600; color: var(--sub); text-decoration: none; }
  .site-footer a.cur { color: #191f28; font-weight: 700; }
"""
MAIL_ICON = '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="5" width="18" height="14" rx="3"/><path d="M4 7l8 6 8-6"/></svg>'


# 소개와 연락처에 밝히는 운영자 필명(애드센스 심사 대비 운영자 표기, 2026-11-30 사용자 결정: 필명과 짧은 소개)
OPERATOR = "크리스"


def info_pages():
    """(폴더, 페이지 제목, 설명, 구조화 데이터 @type, 본문 HTML). 문구는 승인 시안 그대로."""
    mail = f'<a class="ln" href="mailto:{feedback.MAIL}">{feedback.MAIL}</a>'
    about = (
        '<div class="top"><div class="date">독해한입 소개</div><h1>매일 아침 <em>외국어 지문 한 편</em></h1>'
        '<p class="lead">독해한입은 한국인 학습자를 위해 매일 아침 영어, 일본어, 독일어 짧은 지문을 한 편씩 올리는 무료 읽기 사이트예요. 페이지에서 바로 읽고, 앱으로 매일 알림을 받을 수 있어요.</p></div>\n'
        f'<section class="card"><h2>{NUM.format(1)}누구를 위한 곳인가요</h2><p>출퇴근길처럼 짧은 틈에 외국어 글 한 편을 읽고, 듣고, 해석까지 확인하고 싶은 분을 위해 만들었어요. 회원 가입 없이 누구나 읽을 수 있어요.</p></section>\n'
        f'<section class="card"><h2>{NUM.format(2)}매일 무엇이 오나요</h2><table class="lv">'
        '<tr><th>영어</th><td><span class="b">중급 CEFR B1~B2</span><span>기초 A2~B1</span></td></tr>'
        '<tr><th>일본어</th><td><span class="b">중급 JLPT N3</span><span>기초 N4~N5</span></td></tr>'
        '<tr><th>독일어</th><td><span class="b">중급 CEFR B1~B2</span><span>기초 A2~B1</span></td></tr></table>'
        '<ul class="dots" style="margin-top:12px"><li>지문마다 <b>문장별 음성, 주요 단어, 체크 포인트, 모범 해석</b>이 함께 있어요.</li>'
        '<li>월, 수, 금은 최근 소식, 화, 목은 원리와 문화 설명, 토, 일은 생활 글이에요.</li>'
        '<li>일요일에는 한 주 단어를 모은 <b>주간 복습</b>이 와요.</li></ul></section>\n'
        f'<section class="card"><h2>{NUM.format(3)}어떻게 만드나요</h2><ul class="dots">'
        '<li><b>AI 도구가 초안을 써요.</b> 언어마다 정해 둔 작성 규칙(수준, 문장 길이, 표기, 요일별 글 유형)을 따라요.</li>'
        '<li><b>자동 검사를 통과해야 올라가요.</b> 길이와 표기, 형식, 최근 지문과 겹치는 소재와 단어를 검사하고, 오류가 나오면 고쳐서 다시 검사해요.</li>'
        '<li><b>게시 전에 운영자가 읽고 확인해요.</b> 사실이 출처와 맞는지, 해석과 단어 설명이 맞는지, 어색한 표현이 없는지 봐요.</li>'
        '<li><b>기사 문장을 옮기지 않아요.</b> 소식과 설명 날에는 원문 기사나 자료를 열어 사실을 확인한 뒤 새로 쓰고, 출처를 페이지에 밝혀요. 기사 없이 쓴 글은 그렇다고 표시해요.</li>'
        '<li><b>음성은 합성 음성이에요.</b> 사람이 녹음하지 않고 음성 합성 프로그램으로 만들어요.</li>'
        '<li>틀린 내용을 발견하시면 <a class="ln" href="/contact/">연락처</a>로 알려 주세요. 확인한 뒤 고쳐요.</li></ul></section>\n'
        f'<section class="card"><h2>{NUM.format(4)}누가 만드나요</h2><ul class="dots">'
        f'<li>독해한입은 <b>{OPERATOR}</b>가 혼자 만들고 운영해요. 개발자로 일하면서 출퇴근길에 외국어 글 한 편씩 읽는 습관을 만들고 싶어 시작했어요.</li>'
        f'<li>지문 오류 제보와 의견은 운영자가 직접 읽고 답해요. {mail}</li></ul></section>\n'
    )
    d = dt.date.fromisoformat(INFO_DATE)
    privacy = (
        f'<div class="top"><div class="date">독해한입 안내</div><h1>개인정보처리방침</h1><p class="eff">시행일: {d.year}년 {d.month}월 {d.day}일</p>'
        '<p class="lead" style="margin-top:10px">독해한입(dokhaehanip.com)에 적용돼요. 읽기는 가입 없이 쓸 수 있고, 아래에 적은 경우가 아니면 개인정보를 모으지 않아요.</p>'
        '<nav class="toc" aria-label="목차"><a href="#collect">모으는 정보</a><a href="#account">로그인</a><a href="#storage">브라우저 저장값</a><a href="#cookies">쿠키와 광고</a>'
        '<a href="#retention">보관과 삭제</a><a href="#ask">문의</a></nav></div>\n'
        f'<section class="card" id="collect"><h2>{NUM.format(1)}모으는 정보와 쓰는 곳</h2>'
        '<div class="row" id="account"><h3>로그인 (선택)</h3><p>단어 문제 풀기를 쓰려면 카카오나 Google로 로그인해요. 카카오는 <b>회원번호와 닉네임</b>, Google은 <b>계정 식별자, 이메일 주소, 이름</b>(Google이 함께 주는 프로필 사진 주소 포함)을 받아요. '
        '로그인하면 <b>단어 학습 기록</b>(외운 단어, 복습 날짜, 공부한 날)을 계정에 저장해 여러 기기에서 이어 쓰는 데만 써요. 광고에는 쓰지 않아요.</p>'
        '<span class="who">맡긴 곳: Supabase (로그인과 기록 저장), Cloudflare (카카오 로그인 연결)</span></div>'
        '<div class="row" id="mail"><h3>아침 지문 메일 (2026년 12월 종료)</h3><p>아침 지문 메일과 주간 복습 메일은 2026년 12월에 끝났어요. 그전에 받던 <b>이메일 주소</b>와 <b>수신에 동의한 시각</b>은 더 이상 메일을 보내는 데 쓰지 않아요. '
        '가입하고 적은 주소는 탈퇴할 때 계정과 함께 지워져요. 가입 전 구독 칸에 넣은 주소는 메일 발송을 맡겼던 Buttondown 에 남아 있을 수 있어요. 어느 쪽이든 지우고 싶으면 아래 메일로 요청해 주세요.</p>'
        '<span class="who">맡긴 곳: Supabase (가입 주소 저장), Buttondown (미국, 예전 구독 주소)</span></div>'
        '<div class="row" id="stats"><h3>방문 통계와 이용 기록</h3><p>더 나은 독해한입을 만들려고, 이용자가 어디서 들어와 어떤 화면에서 무엇을 누르고 어디서 멈추는지 봐요. 모으는 것: <b>무작위 기기 번호</b>, 들어온 경로(검색, SNS 등과 캠페인 이름), 연 페이지와 머문 시간, 스크롤 깊이, 누른 버튼과 화면 위치, 듣기와 단어 학습, 문제 점수, 내 해석을 쓴 <b>글자 수</b>(글 내용은 모으지 않아요), 가입 단계와 실패 이유, 화면 오류와 느린 정도, 기기 종류와 화면 크기. 모으지 않는 것: 내 해석과 AI 질문, 답의 내용, 이메일 칸에 적은 값, 이름, 주소창 검색어, IP 주소(지나친 요청을 막는 데만 잠깐 쓰고 저장하지 않아요). 로그인하면 그 기기 번호를 계정과 이어서, 가입 전에 같은 기기에서 한 기록도 그 계정의 이용 흐름으로 봐요. Microsoft Clarity 에는 화면 녹화를 찾으려고 같은 기기 번호를 넘기고, 글을 쓰는 칸은 가려서 녹화해요. 보관: 가입과 학습 흐름, 오류 기록 90일, 자세한 화면 기록 30일, 누른 위치 14일, 그 뒤에는 날짜별 합계만 남겨요. 탈퇴하면 이어진 기기의 기록도 함께 지워요.</p>'
        '<p><b>끄기</b>: 아래 단추나 <a class="ln" href="/me/">마이페이지</a>에서 언제든 끌 수 있어요. 끄면 이 기기의 이용 기록 수집과 Google Analytics, Microsoft Clarity 가 멈추고, 광고는 개인 맞춤 없이 보여요. 이 기기에서 이미 모인 이용 기록도 지워요. 브라우저의 GPC(Global Privacy Control) 신호를 켜 두었으면 처음부터 꺼져 있어요. 앱은 계정 화면의 사용 통계 스위치로 꺼요.</p>'
        '<p><button type="button" class="tgbtn" id="trackTg" hidden></button></p><script>(function(){var b=document.getElementById("trackTg");function p(){var t=window.dkhTrack;if(!t){setTimeout(p,300);return}var off=t.isOff();b.textContent=off?"이용 기록 다시 켜기":"이 기기의 이용 기록 끄기";b.hidden=false}b.onclick=function(){var t=window.dkhTrack;if(!t)return;t.setOff(!t.isOff());p()};p()})();</script>'
        '<span class="who">맡긴 곳: Supabase(이용 기록 저장), Cloudflare(기록 받기), Google Analytics 4, Microsoft Clarity</span></div>'
        '<div class="row" id="marketing"><h3>광고성 정보 수신 (선택)</h3><p>가입할 때, 처음 로그인할 때, 마이페이지에서 동의하면 <b>동의 여부와 동의, 철회한 시각</b>을 저장해요. 새 기능, 이벤트, 할인 소식을 이메일(계정에 이메일이 있을 때)과 앱 알림으로 보내는 데 쓰고, 동의하지 않아도 모든 기능을 쓸 수 있어요. 마이페이지와 앱 계정 화면에서 언제든 철회할 수 있고, 동의와 철회 결과를 날짜와 함께 알려 드려요.</p><span class="who">맡긴 곳: Supabase (동의 기록 저장)</span></div>'
        '<div class="row"><h3>광고</h3><p>Google AdSense 광고를 보여 줄 수 있어요. 아래 3번을 봐 주세요.</p><span class="who">맡긴 곳: Google AdSense</span></div>'
        '<div class="row"><h3>의견 메일</h3><p>기능 건의나 버그 제보 버튼은 메일 앱을 열어요. 버그 제보에는 누른 페이지 주소, 기기와 브라우저 이름, 화면 크기가 미리 채워지고, 보내기 전에 지울 수 있어요. 받은 메일은 답장과 수정에만 써요.</p></div>'
        '<div class="row"><h3>접속 기록</h3><p>사이트는 GitHub Pages로 제공돼요. GitHub는 보안과 운영을 위해 접속 IP 등을 기록할 수 있어요. 글꼴(cdnjs, 일본어 화면과 릴리 그림책 화면은 Google Fonts도)을 불러올 때도 그 제공자에게 접속 정보가 전달될 수 있어요.</p><span class="who">제공: GitHub Pages, cdnjs, Google Fonts</span></div></section>\n'
        f'<section class="card" id="storage"><h2>{NUM.format(2)}브라우저에 저장하는 값</h2><p>학습 기록과 설정은 이용자 기기의 브라우저 저장소(localStorage)에 둬요. 로그인하지 않으면 서버로 보내지 않고, 로그인하면 단어 기록(<code>drill:v1</code>)만 계정에도 저장해요. 내 해석 노트는 로그인해도 이 기기에만 있어요. 브라우저 사이트 데이터를 지우면 기기에 둔 값은 사라져요.</p>'
        '<ul class="keys"><li><code>drill:v1</code><span>단어 외우기 복습 기록(다시 물을 날짜)</span></li><li><code>drill:pref</code><span>단어 외우기 방식(카드, 문제)</span></li><li><code>dkh-auth</code><span>로그인 상태 유지(로그인했을 때만)</span></li><li><code>dkh-me</code><span>위 메뉴에 보일 닉네임(로그인했을 때만)</span></li>'
        '<li><code>dkh-vid</code><span>무작위 기기 번호(이용 기록과 주제 반응, 언어 요청, 의견 버튼을 셀 때 써요. 로그인하면 계정과 이어져요)</span></li><li><code>dkh-sec</code><span>이 기기의 이용 기록을 지울 때 쓰는 확인값(서버에는 그 해시만 가요)</span></li><li><code>dkh-visit</code>, <code>dkh-first</code><span>이번 방문 번호와 처음 들어온 경로</span></li><li><code>dkh-track-off</code><span>이용 기록 끄기 설정</span></li><li><code>dkh-tq</code><span>보내지 못한 이용 기록(다음 방문에 보내고 지워요)</span></li><li><code>mine:v1</code><span>문장마다 쓴 내 해석, 헷갈림 표시, 다시 쓴 해석(서버로 보내지 않아요)</span></li><li><code>mine:ai</code><span>붙여 둔 AI 답(서버로 보내지 않아요)</span></li><li><code>mine:on</code>, <code>mine:seen</code><span>해석 쓰기 켜고 끄기, 노트를 열어 봤는지</span></li><li><code>dkh-next</code>, <code>dkh-oidc</code><span>로그인하는 동안 돌아갈 곳과 확인값(로그인할 때만)</span></li><li><code>read_level:언어</code><span>언어별로 고른 지문 수준</span></li><li><code>read_speed</code><span>음성 재생 속도</span></li>'
        '<li><code>vote:언어/날짜</code><span>오늘 주제 반응(좋아요, 별로예요). 반응 자체는 방문 통계로도 보내요</span></li>'
        "<li><code>lily.justListen</code><span>릴리 그림책 듣기 페이지의 '듣기만' 설정</span></li></ul></section>\n"
        f'<section class="card" id="cookies"><h2>{NUM.format(3)}쿠키와 광고</h2><p>Google을 포함한 제3자 광고 업체는 쿠키를 써서, 이 사이트와 다른 사이트를 방문한 기록을 바탕으로 광고를 보여 줄 수 있어요. 자세한 내용은 <a class="ln" href="https://policies.google.com/technologies/partner-sites">Google 파트너 사이트의 데이터 사용 방식</a>에 있어요.</p>'
        '<p>맞춤 광고는 <a class="ln" href="https://adssettings.google.com/">Google 광고 설정</a>에서, 제3자 업체 맞춤 광고 쿠키는 <a class="ln" href="https://www.aboutads.info/choices/">www.aboutads.info</a>에서 끌 수 있어요. Google Analytics 수집은 <a class="ln" href="https://tools.google.com/dlpage/gaoptout">수집 거부 부가 기능</a>으로 막을 수 있어요. 쿠키를 거부해도 읽기에는 문제가 없어요.</p></section>\n'
        f'<section class="card" id="retention"><h2>{NUM.format(4)}보관과 삭제</h2><ul class="dots">'
        '<li>로그인 계정과 단어 기록은 탈퇴할 때까지 보관해요. <a class="ln" href="/me/">마이페이지</a>에서 탈퇴하면 바로 지워져요.</li><li>내 정보 열람, 정정, 삭제, 처리 정지는 아래 메일로 요청해 주세요.</li>'
        '<li>만 14세 미만은 로그인할 수 없고, 만 14세 미만 아동의 개인정보는 알면서 모으지 않아요.</li><li>내용이 바뀌면 이 페이지에 새 시행일과 함께 알려요.</li></ul></section>\n'
        f'<section class="card" id="ask"><h2>{NUM.format(5)}문의</h2><p>개인정보 문의: {mail} (운영자 {OPERATOR})</p></section>\n'
    )
    buttons = (f'<div class="fb-row"><a class="fb-btn" data-fb="idea" href="{html.escape(feedback.mailto(feedback.IDEA_SUBJECT, feedback.idea_body()))}">{feedback.IDEA_ICON}기능 건의</a>'
               f'<a class="fb-btn" data-fb="bug" href="{html.escape(feedback.mailto(feedback.BUG_SUBJECT, feedback.bug_body(f"{SITE}/contact/")))}">{feedback.BUG_ICON}버그 제보</a></div>')
    contact = (
        '<div class="top"><div class="date">독해한입 안내</div><h1>연락처</h1><p class="lead">지문 오류 제보, 기능 의견, 개인정보 요청은 메일로 보내 주세요. 운영자가 직접 읽어요.</p></div>\n'
        f'<section class="card"><h2>이메일</h2><div class="mailbox">{MAIL_ICON}<div><b>{feedback.MAIL}</b><span>운영자 {OPERATOR}</span></div></div>'
        f'<a class="btn" href="mailto:{feedback.MAIL}">메일 쓰기</a></section>\n'
        f'<section class="card"><h2>양식이 있는 메일로 보내기</h2><p>누르면 메일 앱이 열리고 제목과 본문 양식이 미리 채워져요. 버그 제보에는 페이지 주소, 기기, 화면 크기가 들어가요.</p>{buttons}</section>\n'
        '<section class="card"><h2>이런 내용을 보내 주세요</h2><ul class="dots"><li>지문, 해석, 단어 뜻에서 틀린 내용이나 이상한 음성</li><li>화면이 깨지거나 버튼이 안 눌리는 문제</li>'
        '<li>있으면 좋을 기능이나 읽고 싶은 주제</li><li>내 정보 삭제 요청</li><li>저작권 관련 문의</li></ul></section>\n'
        '<section class="card"><h2>답변</h2><p>보통 3일 안에 답장을 드려요.</p></section>\n'
    )
    return [
        ("about", f"{langs.BRAND} 소개", "독해한입은 매일 아침 영어, 일본어, 독일어 짧은 지문을 한 편씩 올리는 무료 읽기 사이트예요. 누구를 위해, 어떻게 만드는지 소개해요.", "AboutPage", about),
        ("privacy", "개인정보처리방침", "독해한입이 모으는 정보(로그인, 방문 통계, 광고)와 브라우저 저장값, 쿠키, 보관과 삭제 방법을 안내해요.", "WebPage", privacy),
        ("contact", "연락처", "지문 오류 제보, 기능 의견, 개인정보 요청은 메일로 보내 주세요. 운영자가 직접 읽어요.", "ContactPage", contact),
    ]


# 광고 코드는 읽을거리가 있는 소개에만. 연락처와 방침처럼 안내용 화면에는 넣지 않는다(404.html 도 같다)
AD_TAG = '''<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-2339195232447097"
     crossorigin="anonymous"></script>
'''
INFO = r"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="color-scheme" content="light only"><title>__TITLE__ | __BRAND__</title>
<meta name="description" content="__DESC__">
<meta property="og:type" content="website"><meta property="og:site_name" content="__BRAND__">
<meta property="og:title" content="__TITLE__ | __BRAND__"><meta property="og:description" content="__DESC__">
<meta property="og:url" content="__URL__"><meta property="og:image" content="__SITE__/assets/brand/icon-512.png">
<meta name="twitter:card" content="summary">
<link rel="canonical" href="__URL__">
<link rel="icon" href="/icon-32.png" sizes="32x32" type="image/png"><link rel="apple-touch-icon" href="/apple-icon.png">
__RSS____LD__<link rel="preconnect" href="https://cdnjs.cloudflare.com" crossorigin>
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/pretendard/1.3.9/static/pretendard.min.css">
<style>
__INFO_CSS____GNB_CSS____FOOTER_CSS__</style>
__AD__<script async src="https://www.googletagmanager.com/gtag/js?id=G-43L9WRDB2N"></script>
<script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments);}gtag('js',new Date());gtag('config','G-43L9WRDB2N',{anonymize_ip:true});</script>
<script>(function(c,l,a,r,i,t,y){c[a]=c[a]||function(){(c[a].q=c[a].q||[]).push(arguments)};t=l.createElement(r);t.async=1;t.src="https://www.clarity.ms/tag/"+i;y=l.getElementsByTagName(r)[0];y.parentNode.insertBefore(t,y);})(window,document,"clarity","script","zxhcu7qwnv");</script>
</head>
<body>
__GNB__<main>
__BODY__</main>
__FOOTER____GNB_JS__</body></html>
"""


def info_ld(folder, title, desc, kind):
    url = f"{SITE}/{folder}/"
    page = {"@type": kind, "@id": f"{url}#page", "url": url, "name": title, "description": desc, "inLanguage": "ko-KR",
            "dateModified": INFO_DATE, "isPartOf": {"@id": WEBSITE_ID}, "about": {"@id": ORG_ID}, "publisher": {"@id": ORG_ID}}
    return ld_script([page, crumbs_ld((langs.BRAND, f"{SITE}/"), (title, url)), *site_nodes()])


def rebuild_info_pages():
    """소개, 개인정보처리방침, 연락처 페이지를 만든다. 여러 번 돌려도 같다."""
    # 언어가 없는 페이지지만 '지난 지문'과 시트를 쓰려고 영어를 기본으로 두고, 언어 탭의 '지금 보는 중' 표시만 뺀다
    head = gnb.header_html(None, "/#subscribe")  # 언어가 없는 페이지: 메뉴에 특정 언어의 지난 지문, 복습을 두지 않는다
    for folder, title, desc, kind, body in info_pages():
        url = f"{SITE}/{folder}/"
        footer = f'<footer class="site-footer">{footer_links(f"/{folder}/")}</footer>\n'
        if folder == "contact":
            # 양식 메일 버튼이 본문 카드에 있어 아래 '바라는 점이 있나요?' 띠는 두지 않는다(시안 O08). 버튼 모양과 스크립트만 쓴다
            footer += feedback.SCRIPT
        page = (INFO.replace("__AD__", AD_TAG if folder == "about" else "").replace("__TITLE__", title).replace("__BRAND__", langs.BRAND).replace("__DESC__", html.escape(desc, quote=True))
                .replace("__URL__", url).replace("__SITE__", SITE).replace("__RSS__", RSS_LINK).replace("__LD__", info_ld(folder, title, desc, kind))
                .replace("__INFO_CSS__", INFO_CSS + (feedback.CSS if folder == "contact" else "")).replace("__GNB_CSS__", gnb.css_block())
                .replace("__FOOTER_CSS__", "  " + FOOTER_CSS).replace("__GNB__", head).replace("__BODY__", body)
                .replace("__FOOTER__", footer).replace("__GNB_JS__", gnb.SCRIPT))
        if folder != "contact":
            page = feedback.apply(page, None, url)
        page = migrate.apply(page)
        out = ROOT / folder
        out.mkdir(exist_ok=True)
        (out / "index.html").write_text(late3p.apply(page), encoding="utf-8")



# 로그인 페이지(/join/, /join/callback/, /me/, 시안 design/kakao-login K02, K03, K04, K06). 검색에는 내보내지 않는다.
# 스크립트: assets/auth.js(설정과 Supabase 연결) 다음에 화면별 스크립트. 콜백 페이지는 광고와 통계를 부르지 않는다.
ACCOUNT_V = "20"  # 20: 아침 메일 끝(메일 설정, 주소 화면, 가입 완료 화면 뺌). 19: 운영자 로그인 메모리 세션. 18: 행동 기록(가입 단계, 메일 구독, 이용 기록 스위치, 콜백 대기열)
ACCOUNT_CSS = """  [hidden] { display: none !important; }  /* .pend, .need-msg, .gbtn 처럼 display 를 정한 요소도 hidden 이면 숨긴다 */
  :root { --blue: #2a52d4; --blue-soft: #eff3fd; --green: #0f9d6b; --green-soft: #e8f7f1; --coral: #f04452; --coral-soft: #ffeeee; --opt: #f4f6f8; --line: #eef0f3; }
  .step { font-size: 13px; font-weight: 700; color: var(--blue); }
  .card h1 { font-size: 22px; margin: 2px 0 16px; }
  .perks { display: flex; flex-direction: column; gap: 12px; margin: 4px 0 20px; }
  .perk { display: flex; gap: 12px; align-items: flex-start; }
  .perk i { flex: none; width: 28px; height: 28px; border-radius: 9px; background: var(--blue-soft); color: var(--blue); font-style: normal; font-weight: 800; font-size: 14px; display: flex; align-items: center; justify-content: center; }
  .perk b { display: block; font-size: 15px; font-weight: 700; }
  .perk span { display: block; font-size: 13px; color: var(--sub); line-height: 1.5; }
  .agree { border-top: 1px solid var(--line); padding-top: 16px; margin-bottom: 16px; display: flex; flex-direction: column; gap: 12px; }
  .chk { display: flex; gap: 10px; align-items: flex-start; font-size: 14px; line-height: 1.5; cursor: pointer; }
  .chk input { flex: none; width: 22px; height: 22px; margin: 0; accent-color: var(--blue); cursor: pointer; }
  .chk em { font-style: normal; color: var(--blue); font-weight: 700; margin-right: 4px; }
  .chk a { color: var(--sub); text-underline-offset: 3px; }
  .chk small { display: block; font-size: 12.5px; color: var(--muted); }
  .kbtn, .gbtn { font: inherit; cursor: pointer; display: flex; align-items: center; justify-content: center; gap: 8px; height: 52px; width: 100%; border-radius: 12px; font-size: 16px; font-weight: 700; text-decoration: none; }
  .kbtn { border: 0; background: #fee500; color: rgba(0,0,0,.85); }
  .gbtn { margin-top: 8px; background: #fff; border: 1px solid #747775; color: #1f1f1f; font-weight: 600; }
  .kbtn:disabled, .gbtn:disabled, .kbtn.off, .gbtn.off { opacity: .45; cursor: default; }
  #joinBox.member .agree, #joinBox.member .perks, #joinBox.member #kakao, #joinBox.member #google, #joinBox.member #inApp, #joinBox.member #gNote, #joinBox.member #needMsg { display: none !important; }
  .card p.sw { text-align: center; margin: 18px 0 0; font-size: 14px; color: var(--sub); }
  .card p.sw a { color: var(--blue); font-weight: 700; text-underline-offset: 3px; }
  #agreeBox .btn { display: block; text-align: center; }
  #agreeBox .later { display: block; width: 100%; margin-top: 12px; background: none; border: 0; font: inherit; font-size: 13.5px; color: var(--muted); cursor: pointer; }
  .agree.need { border: 1.5px solid var(--coral); border-radius: 12px; padding: 14px; background: var(--coral-soft); }
  .need-msg { display: flex; align-items: center; gap: 6px; margin: -4px 0 14px; font-size: 13.5px; font-weight: 700; color: var(--coral); }
  .need-msg i { flex: none; width: 18px; height: 18px; border-radius: 50%; background: var(--coral); color: #fff; font-style: normal; font-size: 12px; font-weight: 800; display: flex; align-items: center; justify-content: center; }
  .inapp { margin: 0 0 14px; padding: 14px; border-radius: 12px; background: var(--blue-soft); }
  .inapp b { display: block; font-size: 15px; font-weight: 700; }
  .inapp p { font-size: 13px; color: var(--sub); line-height: 1.55; margin: 4px 0 12px; }
  .inapp .acts { display: flex; gap: 8px; }
  .inapp .acts button { font: inherit; flex: 1; height: 44px; border-radius: 10px; font-size: 14.5px; font-weight: 700; cursor: pointer; }
  .inapp .acts .pri { border: 0; background: var(--blue); color: #fff; }
  .inapp .acts .sec { background: #fff; color: var(--ink); border: 1.5px solid #e2e6ea; }
  .inapp p.how { font-size: 12.5px; color: var(--muted); margin: 10px 0 0; }
  .gnote { font-size: 12.5px; color: var(--muted); text-align: center; margin: 6px 0 0; }
  .kbtn svg, .gbtn svg { width: 18px; height: 18px; flex: none; }
  .card p.note { font-size: 12.5px; color: var(--muted); line-height: 1.55; margin: 12px 0 0; }
  .card p.msg { font-size: 14px; color: var(--sub); margin: 12px 0 0; }
  .card p.msg.err { color: var(--coral); }
  .ok-box { padding: 14px; border-radius: 12px; background: var(--green-soft); color: var(--green); font-size: 14px; font-weight: 700; margin-bottom: 16px; }
  .ok-box a { color: inherit; }
  .center { text-align: center; padding: 40px 20px; }
  .spin { width: 36px; height: 36px; margin: 0 auto 16px; border-radius: 50%; border: 3.5px solid var(--blue-soft); border-top-color: var(--blue); animation: sp .8s linear infinite; }
  @keyframes sp { to { transform: rotate(360deg); } }
  @media (prefers-reduced-motion: reduce) { .spin { animation-duration: 2.4s; } }
  .err-ic { width: 44px; height: 44px; margin: 0 auto 14px; border-radius: 50%; background: var(--coral-soft); color: var(--coral); display: flex; align-items: center; justify-content: center; font-size: 22px; font-weight: 800; }
  .later { display: block; text-align: center; font-size: 13.5px; color: var(--muted); font-weight: 600; margin-top: 12px; text-decoration: none; }
  .me-head { display: flex; align-items: center; gap: 12px; }
  .me-av { width: 48px; height: 48px; border-radius: 50%; background: var(--blue-soft); color: var(--blue); display: flex; align-items: center; justify-content: center; font-size: 20px; font-weight: 800; }
  .me-head b { display: block; font-size: 18px; font-weight: 700; }
  .me-head span { font-size: 13px; color: var(--muted); }
  .cal-h { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
  .cal-h h2 { margin: 0; }
  .cal-st { flex: none; font-size: 13px; font-weight: 700; color: var(--coral); background: var(--coral-soft); border-radius: 999px; padding: 5px 10px; }
  .cal-d { margin: 8px 0 14px; font-size: 14px; line-height: 1.6; color: var(--sub); }
  .cal-d b { color: var(--blue); }
  .cal-g { display: grid; grid-template-columns: repeat(7, 1fr); gap: 6px; text-align: center; }
  .cal-g .wd { font-size: 12px; color: var(--muted); padding-bottom: 2px; }
  .cd { aspect-ratio: 1; display: grid; place-items: center; border-radius: 50%; font-size: 14px; color: var(--sub); }
  .cd.read { background: var(--blue); color: #fff; font-weight: 700; }
  .cd.today { box-shadow: inset 0 0 0 2px var(--blue); }
  .cd.read.today { box-shadow: 0 0 0 2px #fff, 0 0 0 4px var(--blue); }
  .cd.fut { color: #c5ccd6; }
  .cal-k { display: flex; gap: 14px; margin-top: 12px; font-size: 12px; color: var(--muted); }
  .cal-k span { display: flex; align-items: center; gap: 5px; }
  .kd { width: 10px; height: 10px; border-radius: 50%; display: inline-block; background: var(--blue); }
  .kd.t { background: none; box-shadow: inset 0 0 0 2px var(--blue); }
  .stats { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; }
  .stat { background: var(--bg); border-radius: 12px; padding: 12px; }
  .stat b { display: block; font-size: 18px; font-weight: 800; }
  .stat span { font-size: 12px; color: var(--sub); font-weight: 600; }
  .rows button { font: inherit; display: block; width: 100%; text-align: left; background: none; border: 0; border-top: 1px solid var(--line); padding: 13px 0; font-size: 15px; color: var(--ink); cursor: pointer; }
  .rows button:first-child { border-top: 0; }
  .rows .danger { color: var(--muted); font-size: 13px; font-weight: 500; }
  .card .btn { margin-top: 16px; background: var(--blue); width: 100%; border: 0; font: inherit; font-size: 16px; font-weight: 700; cursor: pointer; }
  .card .btn.line { background: #fff; color: var(--ink); border: 1.5px solid #e2e6ea; margin-top: 12px; }
  .optbox { margin: 0 0 16px; padding: 14px; border-radius: 12px; background: var(--opt); }
  .pick { margin: 12px 0 0; }
  .pick .h { font-size: 13px; font-weight: 700; margin: 0 0 8px; }
  .seg { display: flex; gap: 6px; margin: 0 0 8px; }
  .seg button { flex: 1; font: inherit; font-size: 14px; font-weight: 600; color: var(--sub); background: #fff; border: 1.5px solid #e2e6ea; border-radius: 10px; padding: 9px 4px; cursor: pointer; }
  .seg button small { display: block; font-size: 11px; font-weight: 500; color: var(--muted); }
  .seg button[aria-pressed="true"] { color: var(--blue); border-color: var(--blue); background: var(--blue-soft); }
  .pick .t, .mbox .t { font-size: 12.5px; color: var(--sub); margin: 4px 0 0; }
  .mbox { margin: 0 0 16px; padding: 14px; border-radius: 12px; background: var(--opt); }
  .mbox .h { font-size: 13px; font-weight: 700; margin: 0 0 6px; }
  .mbox .v { font-size: 14px; margin: 0; }
  .seat { display: inline-block; margin-left: 6px; padding: 2px 8px; border-radius: 999px; background: var(--coral-soft); color: var(--coral); font-size: 12px; font-weight: 700; vertical-align: 1px; }
  .waitbox { margin: 0 0 16px; padding: 12px 14px; border-radius: 12px; background: #fff3c4; font-size: 14px; line-height: 1.6; }
  .chk em.op { color: var(--sub); }
  .chk.all { font-size: 15px; font-weight: 800; padding-bottom: 12px; border-bottom: 1px solid var(--line); }
  .optbox .chk.ad { margin-top: 12px; padding-top: 12px; border-top: 1px solid var(--line); }
.optbox .chk.ad:first-child { margin-top: 0; padding-top: 0; border-top: 0; }  /* 메일 선택을 뺀 뒤 광고성 정보만 남았다(2026-12) */
  .flabel { display: block; font-size: 13px; font-weight: 700; color: var(--sub); margin-top: 8px; }
  .field { display: block; box-sizing: border-box; width: 100%; height: 52px; margin-top: 6px; padding: 0 14px; border-radius: 12px; border: 1.5px solid #e2e6ea; background: #fff; font: inherit; font-size: 16px; color: var(--ink); }
  .field:focus { outline: none; border-color: var(--blue); }
  .mailrow { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
  .mailrow b { display: block; font-size: 15px; }
  .mailrow span { font-size: 13px; color: var(--sub); overflow-wrap: anywhere; }
  .tg { flex: none; position: relative; width: 48px; height: 28px; border: 0; border-radius: 999px; background: #d1d6db; cursor: pointer; padding: 0; }
  .tg::after { content: ""; position: absolute; top: 3px; left: 3px; width: 22px; height: 22px; border-radius: 50%; background: #fff; transition: left .15s; }
  .tg[aria-checked="true"] { background: var(--blue); }
  .tg[aria-checked="true"]::after { left: 23px; }
  .tg:disabled { opacity: .5; }
  .pend { display: inline-block; margin-top: 8px; font-size: 12.5px; font-weight: 700; color: #b26a00; background: #fff4e0; padding: 3px 8px; border-radius: 6px; }
"""
ACCOUNT = r"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="color-scheme" content="light only"><meta name="robots" content="noindex"><meta name="referrer" content="strict-origin-when-cross-origin">
<title>__TITLE__ | __BRAND__</title>
<link rel="icon" href="/icon-32.png" sizes="32x32" type="image/png"><link rel="apple-touch-icon" href="/apple-icon.png">
__FONT__<style>
__INFO_CSS____ACCOUNT_CSS____MINE_CSS____GNB_CSS____FOOTER_CSS__</style>
__GA__</head>
<body>
__GNB__<main>
__BODY__</main>
__FOOTER____GNB_JS__<script src="/assets/auth.js?v=__AUTH_V__" defer></script>
__MINE__<script src="/assets/__JS__?v=__V__" defer></script>
</body></html>
"""
GA_TAG = ('<script async src="https://www.googletagmanager.com/gtag/js?id=G-43L9WRDB2N"></script>\n'
          "<script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments);}gtag('js',new Date());gtag('config','G-43L9WRDB2N',{anonymize_ip:true});</script>\n")
FONT_TAG = ('<link rel="preconnect" href="https://cdnjs.cloudflare.com" crossorigin>\n'
            '<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/pretendard/1.3.9/static/pretendard.min.css">\n')


def account_pages():
    """(폴더, 제목, 본문, 스크립트, 통계 여부). 문구는 승인 시안(design/kakao-login) 그대로."""
    perk = '<div class="perk"><i>{}</i><div><b>{}</b><span>{}</span></div></div>'
    join = (
        '<div class="card" id="notReady" hidden><h1>로그인은 준비 중이에요</h1><p>조금만 기다려 주세요. 단어 외우기와 문제 풀기는 지금도 쓸 수 있어요.</p></div>\n'
        '<section class="card" id="joinBox"><div class="step" id="jStep">가입</div><h1 id="jTitle">가입하면 공부 기록이 남아요</h1>'
        '<div class="ok-box" id="already" hidden>이미 로그인했어요. <a id="alreadyNext" href="/">이어서 공부하러 가기</a></div>'
        '<div class="perks">'
        + perk.format(1, "외운 단어와 복습 날짜 저장", "기기를 바꿔도 내일 복습할 단어가 그대로 나와요.")
        + perk.format(2, "연속 학습일", "하루 한 지문, 며칠째 이어 가는지 보여 드려요.")
        + '</div><div class="agree">'
        '<label class="chk all"><input type="checkbox" id="agreeAll"><span>모두 동의해요</span></label>'  # 모두 동의(시안 K34, 2026-12-21)
        '<label class="chk"><input type="checkbox" id="agreeAge"><span><em>필수</em>만 14세 이상이에요</span></label>'
        '<label class="chk"><input type="checkbox" id="agreePriv"><span><em>필수</em><a href="/privacy/#account" target="_blank">개인정보 수집과 이용</a>에 동의해요'
        '<small>로그인에 필요한 정보만 받아요. 카카오는 닉네임, Google은 이메일과 이름이에요.</small></span></label></div>'
        '<p class="need-msg" id="needMsg" hidden><i>!</i>필수 항목 두 개에 동의하면 로그인할 수 있어요</p>'
        '<div class="optbox"><label class="chk ad"><input type="checkbox" id="agreeAd"><span><em class="op">선택</em>광고성 정보를 받을게요<small>이메일, 앱 알림으로 소식을 보내요</small></span></label></div>'  # 광고성 정보 수신(선택, 시안 K34, 0012)
        '<div class="inapp" id="inApp" hidden><b>Google 로그인은 브라우저에서 열어 주세요</b>'
        '<p>스레드, 인스타그램, 카카오톡 같은 앱 안 화면에서는 Google이 로그인을 막아요. 카카오 로그인은 여기서 바로 돼요.</p>'
        '<div class="acts"><button type="button" class="pri" id="openOut" hidden>브라우저로 열기</button><button type="button" class="sec" id="copyLink">링크 복사</button></div>'
        '<p class="how">"브라우저로 열기"가 안 되면 오른쪽 위 메뉴(⋯)에서 "브라우저에서 열기"를 눌러 주세요.</p></div>'
        f'<button class="kbtn off" type="button" id="kakao" aria-disabled="true">{drill.KAKAO_ICON}카카오로 시작하기</button>'
        f'<button class="gbtn off" type="button" id="google" aria-disabled="true">{drill.GOOGLE_ICON}Google로 시작하기</button>'
        '<p class="gnote" id="gNote" hidden>Google은 브라우저에서 열면 눌러져요</p>'
        '<p class="msg" id="msg" role="status" hidden></p>'
        '<p class="sw">이미 가입했나요? <a id="toLogin" href="/login/">로그인</a></p>'  # 돌아온 회원이 동의 칸 없이 로그인 화면으로(2026-12-26)
        '<p class="note">가입은 무료이고 결제는 없어요. 탈퇴하면 기록은 바로 지워져요.</p></section>\n'
    )
    # 로그인 화면(시안 K32): 동의 칸 없이 버튼만. 처음인 계정이면 콜백이 동의 화면(K33, join/agree)으로 보낸다. 스크립트는 join.js 를 같이 쓴다
    login = (
        '<div class="card" id="notReady" hidden><h1>로그인은 준비 중이에요</h1><p>조금만 기다려 주세요. 단어 외우기와 문제 풀기는 지금도 쓸 수 있어요.</p></div>\n'
        '<section class="card" id="joinBox"><div class="step">로그인</div><h1>다시 오셨네요</h1>'
        '<p class="lead">쓰던 카카오나 Google 계정으로 로그인하면 단어 기록을 이어서 볼 수 있어요.</p>'
        '<div class="ok-box" id="already" hidden>이미 로그인했어요. <a id="alreadyNext" href="/">이어서 공부하러 가기</a></div>'
        '<div class="inapp" id="inApp" hidden><b>Google 로그인은 브라우저에서 열어 주세요</b>'
        '<p>스레드, 인스타그램, 카카오톡 같은 앱 안 화면에서는 Google이 로그인을 막아요. 카카오 로그인은 여기서 바로 돼요.</p>'
        '<div class="acts"><button type="button" class="pri" id="openOut" hidden>브라우저로 열기</button><button type="button" class="sec" id="copyLink">링크 복사</button></div>'
        '<p class="how">"브라우저로 열기"가 안 되면 오른쪽 위 메뉴(⋯)에서 "브라우저에서 열기"를 눌러 주세요.</p></div>'
        f'<button class="kbtn" type="button" id="kakao">{drill.KAKAO_ICON}카카오로 로그인</button>'
        f'<button class="gbtn" type="button" id="google">{drill.GOOGLE_ICON}Google로 로그인</button>'
        '<p class="gnote" id="gNote" hidden>Google은 브라우저에서 열면 눌러져요</p>'
        '<p class="msg" id="msg" role="status" hidden></p>'
        '<p class="sw">처음이세요? <a id="toJoin" href="/join/">가입하기</a></p></section>\n'
    )
    # 광고성 정보 한 번 묻기(시안 K35): 아직 묻지 않은 기존 회원을 콜백이 보낸다(join-marketing.js)
    marketing = (
        '<section class="card" id="mkBox"><div class="step">한 번만 여쭤볼게요</div><h1>소식을 받아 보시겠어요?</h1>'
        '<p class="lead">이메일, 앱 알림으로 새 소식을 보내 드려요.</p>'
        '<button class="btn" type="button" id="mkYes">받을게요</button><button class="later" type="button" id="mkNo">받지 않을게요</button>'
        '<p class="msg" id="msg" role="status" hidden></p></section>\n'
    )
    # 동의 화면(시안 K33): 로그인 화면에서 처음 만든 계정. 동의하지 않으면 계정을 지운다(join-agree.js)
    agree = (
        '<section class="card" id="agreeBox"><div class="step">거의 다 됐어요</div><h1>처음 오셨네요. 동의만 해 주세요</h1>'
        '<p class="lead">이 계정은 처음이에요. 필수 항목에 동의하면 가입이 끝나요.</p><div class="agree">'
        '<label class="chk all"><input type="checkbox" id="agreeAll"><span>모두 동의해요</span></label>'
        '<label class="chk"><input type="checkbox" id="agreeAge"><span><em>필수</em>만 14세 이상이에요</span></label>'
        '<label class="chk"><input type="checkbox" id="agreePriv"><span><em>필수</em><a href="/privacy/#account" target="_blank">개인정보 수집과 이용</a>에 동의해요'
        '<small>로그인에 필요한 정보만 받아요. 카카오는 닉네임, Google은 이메일과 이름이에요.</small></span></label>'
        '<label class="chk"><input type="checkbox" id="agreeAd"><span><em class="op">선택</em>광고성 정보를 받을게요<small>이메일, 앱 알림으로 소식을 보내요</small></span></label></div>'
        '<p class="need-msg" id="needMsg" hidden><i>!</i>필수 항목 두 개에 동의해 주세요</p>'
        '<button class="btn" type="button" id="agreeGo">동의하고 시작하기</button>'
        '<button class="later" type="button" id="agreeNo">동의하지 않음(계정을 만들지 않아요)</button>'
        '<p class="msg" id="msg" role="status" hidden></p></section>\n'
    )
    callback = (
        '<section class="card center"><div class="spin" id="spin"></div><div class="err-ic" id="errIc" hidden>!</div>'
        '<h1 id="title">로그인하는 중이에요</h1><p class="lead" id="status" role="status">잠시만 기다려 주세요.</p>'
        '<div id="retry" hidden><a class="gbtn" id="googleLink" href="/join/" hidden>' + drill.GOOGLE_ICON + 'Google로 시작하기</a>'
        '<a class="btn" id="retryLink" href="/join/">다시 시도</a><a class="later" id="homeLink" href="/">지문으로 돌아가기</a></div></section>\n'
    )
    me = (
        '<section class="card" id="loading">기록을 불러오고 있어요.</section>\n'
        '<div class="card" id="notReady" hidden><h1>로그인은 준비 중이에요</h1></div>\n'
        '<section class="card" id="signedOut" hidden><h1>로그인하면 마이페이지를 볼 수 있어요</h1><p>외운 단어, 복습 날짜, 연속 학습일을 어느 기기에서든 이어서 봐요.</p>'
        '<a class="btn" href="/login/?next=/me/">로그인하러 가기</a></section>\n'
        '<div id="signedIn" hidden>'
        '<section class="card"><div class="me-head"><div class="me-av" id="av"></div><div><b id="nick"></b><span id="who"></span></div></div></section>\n'
        + linewrite.me_card() +
        '<section class="card cal"><div class="cal-h"><h2 id="calT">이번 달 공부한 날</h2><span class="cal-st" id="streak" hidden></span></div>'
        '<p class="cal-d" id="best"></p><div class="cal-g" id="cal"></div>'
        '<div class="cal-k"><span><i class="kd"></i>공부한 날</span><span><i class="kd t"></i>오늘</span></div></section>'
        '<section class="card"><div class="stats"><div class="stat"><b id="nWords">0</b><span>외운 단어</span></div><div class="stat"><b id="nDue">0</b><span>오늘 복습</span></div>'
        '<div class="stat"><b id="nPages">0</b><span>푼 지문</span></div></div><a class="btn" id="dueGo" href="/" hidden></a></section>'
        '<section class="card" id="appcard">' + APP_CSS + '<b class="ap-h">매일 알림</b><p class="ap-s">독해한입 앱에서 정한 시간에 오늘 지문을 알려 드려요</p>'  # 시안 design/no-mail N04
        + app_row("독해한입 앱", "같은 계정이면 기록이 이어져요", "me.app") +
        '<p class="ap-end">아침 메일은 2026년 12월에 끝났어요. 지문은 사이트와 앱에서 매일 그대로 올라와요.</p></section>'
        '<section class="card" id="adcard" hidden><div class="mailrow"><div><b>광고성 정보 받기</b><span>이메일, 앱 알림</span></div>'  # 시안 K36, 0012
        '<button class="tg" type="button" id="adTg" role="switch" aria-checked="false" aria-label="광고성 정보 받기"></button></div><p class="msg" id="adMsg" role="status" hidden></p></section>'
        '<section class="card" id="trackcard"><div class="mailrow"><div><b>이용 기록 보내기</b><span>더 나은 독해한입을 위한 익명 이용 기록. 끄면 이 기기에서 모인 기록도 지워요 <a class="ln" href="/privacy/#stats">자세히</a></span></div>'  # 계획 docs/funnel-analytics-plan.md 10절
        '<button class="tg" type="button" id="trackTg" role="switch" aria-checked="true" aria-label="이용 기록 보내기"></button></div></section>'
        '<section class="card rows"><button type="button" id="logout">로그아웃</button><button type="button" class="danger" id="del">탈퇴하고 기록 지우기</button>'
        '<p class="msg" id="msg" role="status" hidden></p></section></div>\n'
    )
    return [("join", "카카오, Google로 시작하기", join, "join.js", True),
            ("join/callback", "로그인", callback, "join-callback.js", False),
            ("login", "로그인", login, "join.js", True),
            ("join/agree", "가입 동의", agree, "join-agree.js", True),
            ("join/marketing", "소식 받기", marketing, "join-marketing.js", True),
            ("me", "마이페이지", me, "me.js", True),
            ("me/notes", "내 해석 노트", '<div id="mn"></div>\n', "notes.js", True)]


def rebuild_account_pages():
    """가입, 로그인 콜백, 내 기록 페이지를 만든다. 여러 번 돌려도 같다."""
    head = gnb.header_html(None, "/#subscribe")  # 언어가 없는 페이지: 메뉴에 특정 언어의 지난 지문, 복습을 두지 않는다
    for folder, title, body, js, with_ga in account_pages():
        footer = f'<footer class="site-footer">{footer_links()}</footer>\n'
        mine = folder.startswith("me")  # 내 해석 노트와 그 카드(시안 mine-notes)
        page = (ACCOUNT.replace("__TITLE__", title).replace("__BRAND__", langs.BRAND)
                .replace("__FONT__", FONT_TAG if with_ga else "").replace("__GA__", GA_TAG if with_ga else "")
                .replace("__INFO_CSS__", INFO_CSS).replace("__ACCOUNT_CSS__", ACCOUNT_CSS).replace("__GNB_CSS__", gnb.css_block())
                .replace("__MINE_CSS__", "" if not mine else linewrite.CARD_CSS if folder == "me" else linewrite.SHEET_CSS + linewrite.NOTES_CSS)
                .replace("__MINE__", linewrite.MINE if mine else "")
                .replace("__FOOTER_CSS__", "  " + FOOTER_CSS).replace("__GNB__", head).replace("__BODY__", body)
                .replace("__FOOTER__", footer).replace("__GNB_JS__", gnb.SCRIPT)
                .replace("__AUTH_V__", drill.AUTH_V).replace("__JS__", js).replace("__V__", ACCOUNT_V))
        out = ROOT / folder
        out.mkdir(parents=True, exist_ok=True)
        (out / "index.html").write_text(late3p.apply(page), encoding="utf-8")

RSS_SIZE = 30


def feed_items(by_lang):
    """모든 공개 언어의 지문을 최신순으로: 날짜가 같으면 langs.LANGS 순서(en, ja, de)."""
    order = list(langs.LANGS)
    out = []
    for code, days in by_lang.items():
        L = langs.LANGS[code]
        for d in days[:RSS_SIZE]:
            cf = ROOT / "content" / code / f"{d}.json"
            c = json.loads(cf.read_text(encoding="utf-8")) if cf.exists() else {}
            topic = c.get("title_ko") or entry(code, d)["topic"]
            src = (c.get("source") or {}).get("title")
            # 피드 안에서는 사이트 이름이 반복되므로 페이지 제목 끝의 " | 독해한입" 을 뺀다
            title = page_title(code, d, topic).removesuffix(f" | {langs.BRAND}")
            out.append({"lang": code, "day": d, "topic": topic, "title": title,
                        "url": f"{SITE}/{code}/{d}/", "src": src,
                        "desc": f"{langs.level_on(code, d)} {L['name']} 읽기 — {topic}. 문장별 음성과 모범 해석으로 하루 한 단락을 공부해요."})
    return sorted(out, key=lambda r: (r["day"], -order.index(r["lang"])), reverse=True)


def rss_xml(items):
    """RSS 2.0. 발행 시각은 따로 기록하지 않아 화면 안내와 같은 그날 07:00(KST)로 적고, lastBuildDate 도 가장 새 지문 날짜로 둔다(매번 바뀌지 않게)."""
    from email.utils import format_datetime
    kst = dt.timezone(dt.timedelta(hours=9))
    when = lambda day: format_datetime(dt.datetime.combine(dt.date.fromisoformat(day), dt.time(7), kst))
    esc = lambda t: html.escape(t, quote=False)
    body = "".join(
        "  <item>\n"
        f"    <title>{esc(i['title'])}</title>\n    <link>{i['url']}</link>\n    <guid isPermaLink=\"true\">{i['url']}</guid>\n"
        f"    <pubDate>{when(i['day'])}</pubDate>\n    <category>{esc(langs.LANGS[i['lang']]['name'])}</category>\n"
        f"    <description>{esc(i['desc'])}</description>\n"
        "  </item>\n" for i in items)
    built = f"  <lastBuildDate>{when(items[0]['day'])}</lastBuildDate>\n" if items else ""
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">\n<channel>\n'
            f"  <title>{esc(langs.BRAND_ROOT)}</title>\n  <link>{SITE}/</link>\n"
            f'  <atom:link href="{SITE}/rss.xml" rel="self" type="application/rss+xml"/>\n'
            "  <description>매일 아침 새로 올라오는 영어, 일본어, 독일어 독해 지문</description>\n"
            f"  <language>ko</language>\n{built}{body}</channel>\n</rss>\n")


def llms_txt(by_lang, items):
    """AI 검색 안내(llms.txt). 사실만 적는다: 무엇을, 어떤 수준으로, 어떻게 만드는지와 주요 주소, 언어별 최근 지문."""
    # 다른 표기: 대소문자만 다른 이름과 사이트 이름에 이미 든 설명("매일 외국어 읽기")은 뺀다
    alt = [n for i, n in enumerate(langs.ALT_NAMES)
           if n.lower() not in [m.lower() for m in langs.ALT_NAMES[:i]] and n not in langs.BRAND_ROOT]
    lines = [
        f"# {langs.BRAND}", "",
        f"> {langs.BRAND}은 한국어 사용자를 위한 무료 외국어 독해 사이트입니다. "
        "매일 아침 영어, 일본어, 독일어 짧은 지문을 한 편씩 올리고, 지문마다 문장별 음성, 주요 단어, 한국어 모범 해석, 문법 체크 포인트를 함께 둡니다. "
        "지문은 AI가 초안을 쓰고 자동 검사(화면 표기 오류, 출처 없는 구체적 수치, 최근 지문과의 겹침 등)를 거쳐 올라갑니다. 기사를 바탕으로 쓴 날은 원출처를 페이지에 밝힙니다.", "",
        f"- 다른 표기: {', '.join(alt)}",
        "- 이용료: 무료",
        "- 갱신: 매일 오전 7시 전후(KST)에 언어별 새 지문, 일요일에는 주간 단어 복습" + (f". 마지막 갱신 {items[0]['day']}" if items else ""),
        f"- 소개: {SITE}/about/, 연락처: {SITE}/contact/", "",
        "## 언어별 지문",
    ]
    for code in by_lang:
        L = langs.LANGS[code]
        days = by_lang[code]
        lines.append(f"- [{L['name']} 독해 지문 모음]({SITE}/{code}/): {level_text(code, days)} {L['name']} 읽기, 지금까지 {len(days)}편"
                     + (f", 기초 판 {basic_count(code, days)}편" if L.get("levels") else ""))
    lines += ["", "## 분야별 지문"]
    for code in by_lang:
        cnt = {}
        for d in by_lang[code]:
            c = entry(code, d)["cat"]
            if c in thumb.CATS:
                cnt[c] = cnt.get(c, 0) + 1
        lines += [f"- [{thumb.CATS[c][0]} {langs.LANGS[code]['name']} 독해 지문]({SITE}/{code}/{c}/): {n}편" for c, n in sorted(cnt.items(), key=lambda x: -x[1])]
    lines += ["", "## 최근 지문"]
    for code in by_lang:
        for i in [i for i in items if i["lang"] == code][:7]:
            src = f": 출처 {i['src']}" if i["src"] else ""
            lines.append(f"- [{langs.LANGS[code]['name']}, {i['day']}, {i['topic']}]({i['url']}){src}")
    reviews = [(code, gnb.latest_review(code)) for code in by_lang]
    reviews = [(code, rv) for code, rv in reviews if rv]
    if reviews:
        lines += ["", "## 주간 단어 복습"]
        lines += [f"- [{langs.LANGS[code]['name']} 주간 단어 복습, {rv[0]}]({SITE}/{code}/review/{rv[0]}/): 그 주 지문의 주요 단어 {rv[1]}개"
                  for code, rv in reviews]
    lines += ["", "## 이용 방법", f"- [첫 화면과 자주 묻는 질문]({SITE}/): 매일 알림(앱), 수준 안내",
              "", "## Optional", f"- [사이트맵]({SITE}/sitemap.xml)", f"- [새 지문 피드(RSS)]({SITE}/rss.xml)",
              f"- [개인정보처리방침]({SITE}/privacy/)", ""]
    return "\n".join(lines)


# 지난 지문 페이지. 검색과 분야 필터, 30개씩 더 보기를 브라우저에서 처리한다(스크립트가 없어도 전체 목록은 보인다).
ARCHIVE = r"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light only"><title>__TITLE__ | __SITE__</title>
<meta name="description" content="__META_DESC__">
<meta property="og:type" content="website"><meta property="og:site_name" content="__SITE__">
<meta property="og:title" content="__TITLE__ | __BRAND__"><meta property="og:description" content="__META_DESC__">
<meta property="og:url" content="__CANONICAL__"><meta property="og:image" content="__OG_IMAGE__">
<meta name="twitter:card" content="summary_large_image">
<link rel="canonical" href="__CANONICAL__">
<link rel="icon" href="/icon-32.png" sizes="32x32" type="image/png"><link rel="apple-touch-icon" href="/apple-icon.png">
__RSS____LD__<link rel="preconnect" href="https://cdnjs.cloudflare.com" crossorigin>
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/pretendard/1.3.9/static/pretendard.min.css">
<style>
  :root { --bg: #f2f4f6; --ink: #191f28; --sub: #4e5968; --muted: #6b7684; --blue: #2a52d4; }
  body { margin: 0; background: #f2f4f6; color: #191f28; font-family: Pretendard, -apple-system, "Apple SD Gothic Neo", sans-serif; letter-spacing: -0.01em; word-break: keep-all; }
  main { max-width: 560px; margin: 0 auto; padding: 20px 12px 40px; }
  h1 { font-size: 26px; font-weight: 800; margin: 0 8px 16px; letter-spacing: -0.03em; }
__GNB_CSS__  .ltabs { display: flex; gap: 6px; margin: 0 0 16px; padding: 4px; border-radius: 14px; background: #e8ebef; }
  .ltabs a { flex: 1; text-align: center; font-size: 15px; font-weight: 700; color: var(--sub); padding: 10px 0; border-radius: 10px; text-decoration: none; }
  .ltabs a.on { background: #fff; color: var(--ink); box-shadow: 0 1px 4px rgba(16,24,40,.08); }
  .back { display: inline-block; padding: 14px 0; margin: -14px 8px -2px; font-size: 14px; font-weight: 600; color: #2a52d4; text-decoration: none; }
  .search { display: block; width: 100%; box-sizing: border-box; height: 48px; border: 1.5px solid transparent; border-radius: 12px; background: #fff; box-shadow: 0 2px 10px rgba(16,24,40,.06);
            padding: 0 16px; font: 400 16px Pretendard, -apple-system, sans-serif; color: #191f28; outline: 0; }
  .search:focus { border-color: #2a52d4; }
  .chips { display: flex; flex-wrap: wrap; gap: 6px; padding: 12px 0 8px; }
  .chips::-webkit-scrollbar { display: none; }
  .facts { display: flex; flex-wrap: wrap; gap: 6px; margin: 0 8px 18px; padding: 0; list-style: none; }
  .facts li { padding: 5px 11px; border-radius: 999px; background: #fff; font-size: 13px; font-weight: 600; color: #4e5968; }
  .facts li:first-child { background: #eff3fd; color: #2a52d4; }
  h2.sec, .faq h2 { font-size: 17px; font-weight: 800; letter-spacing: -0.02em; margin: 22px 8px 10px; }
  .topics { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin: 0 0 6px; }
  .topics a { display: flex; flex-direction: column; gap: 2px; padding: 12px 14px; border-radius: 16px; background: #fff; color: #191f28; text-decoration: none; box-shadow: 0 4px 18px rgba(16,24,40,.05); }
  .topics a b { font-size: 15px; font-weight: 700; }
  .topics a span { font-size: 13px; color: #6b7684; }
  .topics a.on { background: #2a52d4; color: #fff; }
  .topics a.on span { color: #dbe4fb; }
  .faq .card { padding: 4px 20px; }
  .faq details { border-top: 1px solid #f2f4f6; padding: 14px 0; }
  .faq details:first-child { border-top: 0; }
  .faq summary { font-size: 15px; font-weight: 700; cursor: pointer; }
  .faq details p { margin: 8px 0 0; font-size: 14px; line-height: 1.65; color: #4e5968; }
  .chip { flex: none; height: 34px; padding: 0 14px; border: 0; border-radius: 999px; background: #fff; color: #4e5968;
          font: 600 14px Pretendard, -apple-system, sans-serif; cursor: pointer; position: relative; }
  .chip::after { content: ""; position: absolute; inset: -5px -3px; }
  .chip[aria-pressed="true"] { background: #2a52d4; color: #fff; }
  .month h2 { font-size: 15px; font-weight: 700; color: #4e5968; margin: 20px 8px 8px; }
  .card { background: #fff; border-radius: 20px; padding: 4px 20px; box-shadow: 0 4px 18px rgba(16,24,40,.07); }
  [id] { scroll-margin-top: 84px; }
  .item { display: flex; align-items: center; gap: 14px; padding: 14px 0; border-top: 1px solid #f2f4f6; color: inherit; text-decoration: none; }
  .item.first { border-top: 0; }
  .item img { flex: none; width: 56px; height: 56px; object-fit: cover; object-position: 100% 50%; }
  .item img.ph { object-position: 50% 50%; border-radius: 14px; }
  .d { display: block; font-size: 14px; color: #6b7684; font-weight: 600; }
  .c { margin-left: 8px; font-size: 12px; color: #2a52d4; }
  .t { display: block; font-size: 17px; font-weight: 700; color: #191f28; margin-top: 2px; }
  .empty { text-align: center; color: #6b7684; font-size: 15px; padding: 40px 0; }
  .more { display: block; width: 100%; height: 52px; margin-top: 16px; border: 0; border-radius: 12px; background: #eff3fd; color: #2a52d4;
          font: 700 16px Pretendard, -apple-system, sans-serif; cursor: pointer; }
  [hidden] { display: none !important; }
  .review { display: flex; justify-content: space-between; align-items: center; margin: 0 0 12px; padding: 14px 18px; border-radius: 16px; background: #eff3fd; color: #2a52d4; font-size: 15px; font-weight: 700; text-decoration: none; }
  .sub-wrap { margin-top: 28px; }
  .sub-wrap .card { padding: 22px 20px; }
  .sub-wrap h2 { font-size: 20px; font-weight: 700; margin: 0 0 4px; }
__SUB_CSS____INTRO_CSS____FOOTER_CSS__</style>
<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-2339195232447097"
     crossorigin="anonymous"></script>
<script async src="https://www.googletagmanager.com/gtag/js?id=G-43L9WRDB2N"></script>
<script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments);}gtag('js',new Date());gtag('config','G-43L9WRDB2N',{anonymize_ip:true});</script>
<script>(function(c,l,a,r,i,t,y){c[a]=c[a]||function(){(c[a].q=c[a].q||[]).push(arguments)};t=l.createElement(r);t.async=1;t.src="https://www.clarity.ms/tag/"+i;y=l.getElementsByTagName(r)[0];y.parentNode.insertBefore(t,y);})(window,document,"clarity","script","zxhcu7qwnv");</script>
</head>
<body>
__GNB__<main>
  <a class="back" href="__TODAY__">오늘의 지문 바로 가기 →</a>
  <h1>__TITLE__</h1>
  <nav class="ltabs" aria-label="언어">__LANGTABS__</nav>
  <p class="intro" style="margin: -8px 8px 14px">__INTRO__</p>
__HUB____REVIEW__  <input class="search" id="q" type="search" placeholder="날짜, 주제로 찾기 (예: 10월 20일, __SEARCH_EXAMPLE__)" aria-label="지난 지문 검색" autocomplete="off">
  <div class="chips" role="group" aria-label="분야"><button type="button" class="chip" data-cat="" aria-pressed="true">전체</button>__CHIPS__</div>
__GROUPS__
  <p class="empty" id="empty" hidden>찾는 지문이 없어요.</p>
  <button class="more" id="more" type="button" hidden>더 보기</button>
__FAQ__  <div class="sub-wrap">
__SUB_HTML__  </div>
</main>
__FOOTER__<script>
  var PAGE = 30, shown = PAGE, cat = '';
  var q = document.getElementById('q'), more = document.getElementById('more'), empty = document.getElementById('empty');
  var items = [].slice.call(document.querySelectorAll('.item'));
  var chips = [].slice.call(document.querySelectorAll('.chip'));
  var months = [].slice.call(document.querySelectorAll('.month'));
  function apply() {
    var words = q.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
    var searching = words.length > 0 || cat !== '';
    var matched = 0;
    items.forEach(function (el) {
      var ok = (!cat || el.dataset.cat === cat) && words.every(function (w) { return el.dataset.q.indexOf(w) !== -1; });
      if (ok) matched++;
      el.hidden = !ok || (!searching && matched > shown);
    });
    months.forEach(function (m) {
      var visible = [].filter.call(m.querySelectorAll('.item'), function (el) { return !el.hidden; });
      m.hidden = visible.length === 0;
      [].forEach.call(m.querySelectorAll('.item'), function (el) { el.classList.toggle('first', el === visible[0]); });
    });
    empty.hidden = matched > 0;
    more.hidden = searching || matched <= shown;
  }
  q.addEventListener('input', apply);
  chips.forEach(function (c) {
    c.addEventListener('click', function () {
      cat = c.dataset.cat;
      chips.forEach(function (x) { x.setAttribute('aria-pressed', String(x === c)); });
      apply();
    });
  });
  more.addEventListener('click', function () { shown += PAGE; apply(); });
  apply();
</script>
__GNB_JS__</body></html>
"""


def publish_day(lang, day, cat=None):
    """한 날짜를 사이트에 붙인다(맨 위 설명의 1~3). 분야를 생략하면 content JSON 의 category."""
    langs.get(lang)
    content = ROOT / "content" / lang / f"{day}.json"
    if cat is None and content.exists():
        cat = json.loads(content.read_text(encoding="utf-8"))["category"]
    thumb.build(lang, day, cat)
    for hl in hls.HLS:
        if hl != "ko" and hls.has(hl, lang, day):
            # 그날 영어판과, 메뉴 날짜 목록이 바뀌는 최근 영어판 페이지들(메뉴가 최근 7일을 보여 준다)
            for d in [day] + [x for x in hls.days(hl, lang)[:8] if x != day]:
                try:
                    publish_hl(lang, d, hl)
                    ko = ROOT / lang / d / "index.html"
                    if d != day and ko.exists() and 'class="hl-link"' not in ko.read_text(encoding="utf-8"):
                        patch_page(lang, d)  # 며칠 늦게 채운 영어판(시안 G27): 그날 한국어 페이지에도 영어 해설 줄과 hreflang
                except Exception as e:  # noqa: BLE001  영어판이 무슨 이유로 실패해도 한국어 발행과 메일은 이어 간다
                    print(f"::warning::영어판 {lang}/{d}/{hl}/ 를 만들지 못했어요: {type(e).__name__} {e}", file=sys.stderr)
    patch_page(lang, day)
    write_data(lang, day)
    # 바로 앞, 뒤 날짜 페이지의 '다른 날 지문' 카드도 새 지문에 맞춘다(전날 페이지의 "내일 아침에 올라와요"를 오늘 링크로)
    for d in neighbors(lang, day):
        if d:
            patch_page(lang, d)
    rebuild_lists(lang)
    rebuild_root()


if __name__ == "__main__":
    if sys.argv[1:] == ["hl"]:  # 해설 언어 페이지 전부 다시 만들기
        publish_hl_all()
        raise SystemExit
    lang, day = sys.argv[1], sys.argv[2]
    publish_day(lang, day, sys.argv[3] if len(sys.argv) > 3 else None)
    print(f"{SITE}/{lang}/{day}/")
