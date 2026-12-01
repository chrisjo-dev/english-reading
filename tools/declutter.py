"""지문 페이지 문구 정리(시안 design/page-declutter D02, 2026-12-01 승인).

템플릿(tools/template.html)에서 나온 부분을 지난 페이지까지 한 번에 고친다. publish.patch_page 가 한국어 페이지에만,
다른 카드(linewrite, drill, quiz)를 넣은 뒤 돌린다. 여러 번 돌려도 같다.
- 제목 카드: 칩은 문장 수와 걸리는 시간만 보인다(가운데 수준 칩은 메일이 읽으므로 HTML 에 두고 CSS 로 숨긴다), 요약은 첫 문장만, 소개 한 줄(.intro)은 뺀다
- STEP 1: 겉에는 전체 듣기, 해석 보기, ⋯ 만. 지문 복사, 끊어 읽기, 후리가나는 ⋯ 를 누르면 나온다
- STEP 4 '먼저 해석해보세요' 카드는 뺀다(같은 안내가 지문 아래 한 줄로 있다). STEP 번호를 다시 매긴다
"""
import re

import quiz

SUM_RE = re.compile(r'(<p class="sum-b">)(.*?)(</p>)', re.S)
INTRO_RE = re.compile(r' *<p class="intro">.*?</p>\n')
GUIDE_RE = re.compile(r'\n? *<section class="card guide">.*?</section>\n', re.S)
TOOLS_RE = re.compile(r'(<div class="tools">)(.*?)(\n    </div>\n)', re.S)
BTN_RE = re.compile(r'\n? *<button class="tool" id="(copy|chunkbtn|furi)".*?</button>', re.S)
MORE = ('\n      <button class="tool more" id="morebtn" type="button" aria-expanded="false" aria-controls="tools-x" aria-label="더 보기">'
        '<svg viewBox="0 0 20 20" fill="currentColor" aria-hidden="true"><circle cx="4.5" cy="10" r="1.6"/><circle cx="10" cy="10" r="1.6"/>'
        '<circle cx="15.5" cy="10" r="1.6"/></svg></button>')
CSS = """  /* declutter-css */
  .top .chips .chip:not(:first-child):not(:last-child) { display: none; }
  #passage .tools:not(.tools-x) { flex-wrap: nowrap; }
  #passage .tools:not(.tools-x) .tool { flex: 1 1 0; max-width: none; }
  #passage .tools .tool.more { flex: 0 0 52px; }
  #passage .tools .tool.more svg { width: 20px; height: 20px; }
  #passage .tools.tools-x { margin-top: -8px; }
  #passage .tools.tools-x[hidden] { display: none; }
  /* /declutter-css */
"""
CSS_RE = re.compile(r"  /\* declutter-css \*/\n.*?  /\* /declutter-css \*/\n", re.S)
SCRIPT = """<script id="declutter-js">(function(){var b=document.getElementById('morebtn'),x=document.getElementById('tools-x');if(!b||!x)return;
b.addEventListener('click',function(){x.hidden=!x.hidden;b.setAttribute('aria-expanded',String(!x.hidden));});})();</script>
"""
# 학습 방법 안내는 화면에 보이는 버튼만 비춘다(⋯ 안 버튼은 닫혀 있으면 건너뛴다)
TOUR_OLD = "(x[0] === null || document.querySelector(x[0])); });"
TOUR_NEW = "(x[0] === null || (document.querySelector(x[0]) && !document.querySelector(x[0]).closest('[hidden]'))); });"


def first_sentence(t):
    m = re.match(r"(.*?[.。!?])\s", t.strip() + " ", re.S)
    return m.group(1) if m else t



def tools(m):
    body = m.group(2)
    if 'id="morebtn"' in body:
        return m.group(0)
    extra = "".join(b.group(0) for b in BTN_RE.finditer(body))
    if not extra:
        return m.group(0)
    return (m.group(1) + BTN_RE.sub("", body) + MORE + m.group(3)
            + '    <div class="tools tools-x" id="tools-x" hidden>' + extra + m.group(3))


def apply(page):
    if 'id="passage"' not in page:
        return page
    page = SUM_RE.sub(lambda m: m.group(1) + first_sentence(m.group(2)) + m.group(3), page, count=1)
    page = INTRO_RE.sub("", page, count=1)
    page = TOOLS_RE.sub(tools, page, count=1)
    page = GUIDE_RE.sub("\n", page, count=1)
    page = page.replace(TOUR_OLD, TOUR_NEW, 1)
    if CSS_RE.search(page):  # 있던 자리에서 바꾼다(순서가 매번 같게)
        page = CSS_RE.sub(lambda m: CSS, page, count=1)
    else:
        page = page.replace("  .gnb {", CSS + "  .gnb {", 1)
    # 스크립트는 지우고 맨 뒤에 다시 넣는다(다른 패치도 그렇게 해서 순서가 매번 같다)
    page = re.sub(r'<script id="declutter-js">.*?</script>\n', "", page, count=1, flags=re.S)
    page = page.replace("</body>", SCRIPT + "</body>", 1)
    return quiz.renumber(page)
