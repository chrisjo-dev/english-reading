"""그 주(오늘 포함 7일)의 주요 단어를 모아 복습 페이지 <언어>/review/YYYY-MM-DD/index.html 을 만든다.

사용: python3 tools/weekly.py en 2026-10-18          # 페이지 생성
      python3 tools/weekly.py en 2026-10-18 --email  # 메일 제목과 본문 JSON 출력
날짜는 복습을 보내는 날(보통 일요일)이고, 그날부터 6일 전까지의 content JSON 을 모은다.
"""
import datetime as dt
import html
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import langs  # noqa: E402
from render import ruby  # noqa: E402
from publish import FOOTER_CSS, FOOTER_HTML, crumbs_ld, ld_script, site_nodes, ORG_ID, WEBSITE_ID  # noqa: E402
import gnb  # noqa: E402
import feedback  # noqa: E402
import late3p  # noqa: E402
import linewrite  # noqa: E402
import migrate  # noqa: E402
import drill  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SITE = langs.SITE
DAYS = "월화수목금토일"


# 주간 페이지에는 지문 페이지의 색 변수와 기본 카드 규칙이 없어 단어 연습 창(.dr)과 고르기 카드(.dr-pick) 범위로 넣는다
WEEK_DRILL_CSS = """  :root { --bg: #f2f4f6; --card: #ffffff; --ink: #191f28; --sub: #4e5968; --muted: #6b7684; --blue: #2a52d4; --blue-soft: #eff3fd;
    --card-r: 20px; --card-sh: 0 4px 18px rgba(16,24,40,.07); --bar-sh: 0 2px 10px rgba(16,24,40,.06); }
  .dr .card, .dr-pick { background: var(--card); border-radius: var(--card-r); padding: 22px 20px; box-shadow: var(--card-sh); }
  .dr-pick { margin: 12px 0 4px; }
  .dr, .dr *, .dr-pick, .dr-pick * { box-sizing: border-box; }  /* 지문 페이지의 * { box-sizing } 이 주간 페이지에는 없다 */
  .dr .step, .dr-pick .step { font-size: 13px; font-weight: 700; color: var(--blue); }
  .dr h2, .dr-pick h2 { font-size: 20px; font-weight: 700; margin: 2px 0 16px; letter-spacing: -0.02em; }
"""


def collect(lang, end):
    end_d = dt.date.fromisoformat(end)
    out = []
    for i in range(6, -1, -1):
        d = (end_d - dt.timedelta(days=i)).isoformat()
        f = ROOT / "content" / lang / f"{d}.json"
        if f.exists():
            c = json.loads(f.read_text(encoding="utf-8"))
            out.append({"day": d, "topic": c["topic"], "words": c["words"]})
    return out


def span(end):
    e = dt.date.fromisoformat(end)
    s = e - dt.timedelta(days=6)
    return f"{s.month}월 {s.day}일~{e.month}월 {e.day}일"


def plain(word):
    """메일용: {漢字|かんじ} 를 漢字(かんじ) 로."""
    return re.sub(r"\{([^{}|]+)\|([^{}|]+)\}", r"\1(\2)", word)


def short(day):
    d = dt.date.fromisoformat(day)
    return f"{d.month}/{d.day}({DAYS[d.weekday()]})"


def bare(word):
    """설명문, 구조화 데이터용: {漢字|かんじ} 를 漢字 로."""
    return re.sub(r"\{([^{}|]+)\|[^{}|]+\}", r"\1", word)


def describe(lang, end, days):
    """메타 설명. 언어 이름과 그 주 실제 단어 몇 개를 넣어 언어마다, 주마다 다른 문장이 되게 한다."""
    L = langs.get(lang)
    total = sum(len(x["words"]) for x in days)
    sample = ", ".join(bare(w) for w, _ in [x["words"][0] for x in days if x["words"]][:3])
    return (f"{span(end)} {L['name']} 지문 {len(days)}편에 나온 주요 단어 {total}개를 뜻을 가리고 복습해요."
            + (f" 예: {sample}." if sample else ""))


def review_ld(lang, end, days, desc):
    """복습 페이지 구조화 데이터: 그 주 단어 목록(DefinedTermSet)과 BreadcrumbList, 운영 주체와 사이트 노드."""
    L = langs.get(lang)
    url = f"{SITE}/{lang}/review/{end}/"
    name = f"이번 주 {L['name']} 단어 복습 ({span(end)})"
    terms = {
        "@type": "DefinedTermSet", "@id": f"{url}#words", "url": url, "name": name, "description": desc,
        "inLanguage": lang, "isPartOf": {"@id": WEBSITE_ID}, "publisher": {"@id": ORG_ID},
        "hasDefinedTerm": [{"@type": "DefinedTerm", "name": bare(w), "description": m, "inLanguage": lang}
                           for x in days for w, m in x["words"]],
    }
    crumbs = crumbs_ld((langs.BRAND, f"{SITE}/"), (f"{L['name']} 지문", f"{SITE}/{lang}/"), (name, url))
    return ld_script([terms, crumbs, *site_nodes()])


def build_page(lang, end):
    L = langs.get(lang)
    days = collect(lang, end)
    if not days:
        raise SystemExit(f"{end} 까지 7일 동안 올라온 지문이 없어 복습을 만들지 않음")
    total = sum(len(x["words"]) for x in days)
    groups = []
    for x in days:
        cards = "".join(
            f'<button class="w" type="button" aria-expanded="false"><span class="en">{ruby(html.escape(w))}</span>'
            f'<span class="ko">{html.escape(m)}</span></button>'
            for w, m in x["words"]
        )
        groups.append(
            f'  <section class="day">\n    <h2>{short(x["day"])} <a href="../../{x["day"]}/">{html.escape(x["topic"])}</a></h2>\n'
            f'    <div class="grid">{cards}</div>\n  </section>'
        )
    page = PAGE.replace("__SITE__", L["site"]).replace("__HEAD_EXTRA__", L["head_extra"]).replace("__SPAN__", span(end)).replace("__TOTAL__", str(total)).replace("__COUNT__", str(len(days))).replace("__LANG_NAME__", L["name"])
    desc = describe(lang, end, days)
    page = page.replace("__DESC__", html.escape(desc, quote=True)).replace("__LD__", review_ld(lang, end, days, desc))
    # 이번 주 단어로 문제 풀기(이슈 #77): 그 주 지문들의 단어 카드 자료(날짜 d 포함)와 단어 연습 스타일, 스크립트를 넣는다
    items = [dict(c, d=x["day"]) for x in days for c in drill.cards(lang, x["day"])]
    pick = drill.pick_html("week") if items else ""
    page = page.replace("__GROUPS__", pick + "\n".join(groups)).replace("__URL__", f"{SITE}/{lang}/review/{end}/")
    page = page.replace("__FOOTER_CSS__", "  " + FOOTER_CSS).replace("__FOOTER__", FOOTER_HTML)
    page = page.replace("__OG_IMAGE__", f"{SITE}/{lang}/{days[-1]['day']}/thumb.png")
    # 위 메뉴(시안 A, 이슈 #20). 복습 페이지에는 구독 칸이 없어 그 언어 첫 화면의 구독 칸으로 보낸다
    page = page.replace("__GNB_CSS__", gnb.css_block()).replace("__GNB_JS__", gnb.SCRIPT).replace("__GNB__", gnb.header_html(lang, f"/{lang}/#subscribe"))
    if items:
        page = page.replace("</style>", WEEK_DRILL_CSS + drill.CSS + "</style>", 1)
        data = json.dumps(items, ensure_ascii=False).replace("</", "<\\/")
        page = page.replace("</body>", f'<script type="application/json" id="drill-data">{data}</script>\n' + drill.SCRIPT.replace("__V__", drill.VERSION) + "</body>", 1)
    page = feedback.apply(page, lang, f"{SITE}/{lang}/review/{end}/")
    page = migrate.apply(page)  # 예전 주소의 학습 기록 받기
    page = linewrite.weekly(page, lang, end)
    out = ROOT / lang / "review" / end / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(late3p.apply(page), encoding="utf-8")
    return out


def build_email(lang, end):
    L = langs.get(lang)
    days = collect(lang, end)
    url = f"{SITE}/{lang}/review/{end}/"
    link = url + f"?utm_source=mail&amp;utm_medium=email&amp;utm_campaign=weekly-{lang}-{end}"  # 메일 유입 표시(계획 7절), 수준 없음
    font = "-apple-system,BlinkMacSystemFont,'Apple SD Gothic Neo','Noto Sans KR','Malgun Gothic','Hiragino Sans','Noto Sans JP',sans-serif"
    rows = "".join(
        f'<tr><td style="padding:10px 0;border-top:1px solid #f2f4f6;font-size:13px;font-weight:700;color:#6b7684;white-space:nowrap;vertical-align:top;">{short(x["day"])}</td>'
        f'<td style="padding:10px 0 10px 12px;border-top:1px solid #f2f4f6;font-size:16px;line-height:1.6;color:#191f28;">'
        f'{", ".join(html.escape(plain(w)) for w, _ in x["words"])}</td></tr>'
        for x in days
    )
    total = sum(len(x["words"]) for x in days)
    body = f"""<!-- buttondown-editor-mode: plaintext -->
<div style="background:#f2f4f6;padding:16px 0;font-family:{font};word-break:keep-all;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:560px;margin:0 auto;">
<tr><td style="padding:16px 0 4px;text-align:center;"><img src="{SITE}/assets/brand/badge-192.png" width="88" height="88" alt="독해한입" style="display:block;margin:0 auto;border:0;"></td></tr>
<tr><td style="background:#ffffff;border-radius:20px;padding:22px 20px;">
  <p style="margin:0;font-size:14px;font-weight:600;color:#6b7684;">{span(end)}</p>
  <h1 style="margin:6px 0 8px;font-size:24px;line-height:1.35;font-weight:800;color:#191f28;">이번 주 <span style="color:#2a52d4;">단어 {total}개</span> 복습해요</h1>
  <p style="margin:0 0 14px;font-size:15px;line-height:1.6;color:#4e5968;">뜻이 바로 떠오르는지 먼저 확인해 보세요. 버튼을 누르면 단어 카드를 눌러 뜻을 하나씩 확인할 수 있어요.</p>
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0">{rows}</table>
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin-top:18px;"><tr>
    <td align="center" style="background:#2a52d4;border-radius:14px;">
      <a href="{link}" style="display:block;padding:16px 12px;font-size:16px;font-weight:700;color:#ffffff;text-decoration:none;">뜻 가리고 복습하기</a>
    </td></tr></table>
</td></tr>
<tr><td style="padding:16px 8px 0;font-size:13px;color:#6b7684;text-align:center;">
  <a href="{SITE}/{lang}/archive/?utm_source=mail&amp;utm_medium=email&amp;utm_campaign=weekly-{lang}-{end}" style="color:#4e5968;">지난 지문 모아 보기</a>
  <p style="margin:12px 0 0;font-size:12px;line-height:1.6;color:#6b7684;">매일 아침 {L["level"]} {L["name"]} 지문을, 일요일에는 한 주 단어 복습을 보내 드려요.<br>
  더 받지 않으려면 <a href="{{{{ unsubscribe_url }}}}" style="color:#6b7684;">수신거부</a>를 눌러 주세요.</p>
</td></tr>
</table>
</div>"""
    return {"subject": f"이번 주 단어 {total}개 복습 ({span(end)}) | {L['brand_email']}", "body": body, "url": url}


# 복습 페이지. 단어 카드를 누르면 뜻이 보인다. 날짜 페이지와 같은 색과 글꼴을 쓴다.
PAGE = r"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light only"><title>이번 주 __LANG_NAME__ 단어 복습 (__SPAN__) | 독해한입</title>
<meta name="description" content="__DESC__">
<meta property="og:type" content="website"><meta property="og:site_name" content="__SITE__">
<meta property="og:title" content="이번 주 __LANG_NAME__ 단어 복습 (__SPAN__) | 독해한입"><meta property="og:description" content="__DESC__">
<meta property="og:url" content="__URL__"><meta property="og:image" content="__OG_IMAGE__"><meta name="twitter:card" content="summary_large_image">
<link rel="canonical" href="__URL__">
<meta name="robots" content="noindex, follow">
__LD__<link rel="icon" href="/icon-32.png" sizes="32x32" type="image/png"><link rel="apple-touch-icon" href="/apple-icon.png">
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/pretendard/1.3.9/static/pretendard.min.css">
__HEAD_EXTRA__
<style>
  body { margin: 0; background: #f2f4f6; color: #191f28; font-family: Pretendard, -apple-system, "Apple SD Gothic Neo", sans-serif; letter-spacing: -0.01em; word-break: keep-all; }
  main { max-width: 560px; margin: 0 auto; padding: 20px 12px 40px; }
__GNB_CSS__  .back { display: inline-block; margin: 0 8px 12px; font-size: 14px; font-weight: 600; color: #2a52d4; text-decoration: none; }
  .head { background: #fff; border-radius: 20px; padding: 22px 20px; box-shadow: 0 4px 18px rgba(16,24,40,.07); }
  .span { font-size: 14px; font-weight: 600; color: #6b7684; }
  h1 { font-size: 26px; font-weight: 800; line-height: 1.35; margin: 6px 0 8px; letter-spacing: -0.03em; }
  h1 em { font-style: normal; color: #2a52d4; }
  .lead { margin: 0 0 16px; font-size: 15px; line-height: 1.6; color: #4e5968; }
  .toggle { width: 100%; height: 48px; border: 0; border-radius: 12px; background: #eff3fd; color: #2a52d4; font: 700 15px Pretendard, -apple-system, sans-serif; cursor: pointer; }
  .day { margin-top: 20px; }
  .day h2 { font-size: 15px; font-weight: 700; color: #4e5968; margin: 0 8px 8px; }
  .day h2 a { color: #191f28; text-decoration: none; margin-left: 4px; }
  .grid { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
  .w { display: flex; flex-direction: column; justify-content: center; gap: 4px; min-height: 76px; padding: 12px 14px; border: 0; border-radius: 16px;
       background: #fff; box-shadow: 0 2px 10px rgba(16,24,40,.06); text-align: left; cursor: pointer; font-family: inherit; color: inherit; }
  .w .en { font-size: 17px; font-weight: 700; letter-spacing: 0; overflow-wrap: anywhere; }
  .w .ko { font-size: 14px; line-height: 1.5; color: #4e5968; visibility: hidden; }
  .w[aria-expanded="true"] { background: #eff3fd; }
  .w[aria-expanded="true"] .ko { visibility: visible; }
__FOOTER_CSS__</style>
<script async src="https://www.googletagmanager.com/gtag/js?id=G-43L9WRDB2N"></script>
<script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments);}gtag('js',new Date());gtag('config','G-43L9WRDB2N',{anonymize_ip:true});</script>
<script>(function(c,l,a,r,i,t,y){c[a]=c[a]||function(){(c[a].q=c[a].q||[]).push(arguments)};t=l.createElement(r);t.async=1;t.src="https://www.clarity.ms/tag/"+i;y=l.getElementsByTagName(r)[0];y.parentNode.insertBefore(t,y);})(window,document,"clarity","script","yxuphaowch");</script>
</head>
<body>
__GNB__<main>
  <a class="back" href="../../archive/">← 지난 지문</a>
  <div class="head">
    <div class="span">__SPAN__</div>
    <h1>이번 주 <em>단어 __TOTAL__개</em> 복습</h1>
    <p class="lead">__COUNT__일 동안 나온 주요 단어예요. 뜻을 먼저 떠올려 보고, 카드를 눌러 확인하세요.</p>
    <button class="toggle" id="all" type="button">뜻 모두 보기</button>
  </div>
__GROUPS__
</main>
__FOOTER__<script>
  var cards = [].slice.call(document.querySelectorAll('.w')), all = document.getElementById('all'), open = false;
  cards.forEach(function (c) {
    c.addEventListener('click', function () { c.setAttribute('aria-expanded', String(c.getAttribute('aria-expanded') !== 'true')); });
  });
  all.addEventListener('click', function () {
    open = !open;
    cards.forEach(function (c) { c.setAttribute('aria-expanded', String(open)); });
    all.textContent = open ? '뜻 모두 가리기' : '뜻 모두 보기';
  });
</script>
__GNB_JS__</body></html>
"""


if __name__ == "__main__":
    if "--email" in sys.argv:
        json.dump(build_email(sys.argv[1], sys.argv[2]), sys.stdout, ensure_ascii=False)
    else:
        print(build_page(sys.argv[1], sys.argv[2]))
