"""지문 아래 '내용 확인 문제' 카드(시안 design/reading-habit H01~H03, 2026-12-02 지문부터).

content JSON 의 quiz(3문제, ROUTINE.common.md 9절)가 있는 날만 넣는다. 지문 카드 바로 뒤에 STEP 2 로 넣고
뒤 카드들의 STEP 번호를 하나씩 민다. publish.patch_page 가 돌릴 때마다 같은 결과가 나온다.
푼 날은 단어 외우기처럼 학습한 날(drill:v1 의 days)로 남겨 마이페이지 달력에 칠한다.
"""
import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSION = "1"
NUMS = "①②③"

CSS = """  .quiz .desc { margin: -8px 0 14px; color: var(--sub); font-size: 14px; }
  .qz { margin: 0 0 18px; border: 0; padding: 0; min-width: 0; }
  #passage .sent.flash { background: #fff3c4; border-radius: 12px; transition: background .3s; }
  .qz-q { font-size: 16px; font-weight: 700; margin: 0 0 10px; line-height: 1.5; padding: 0; }
  .qz-q span { color: var(--blue); margin-right: 6px; }
  .qz-o { display: flex; align-items: center; gap: 10px; width: 100%; min-height: 48px; text-align: left; font: inherit; font-size: 15px;
    color: var(--ink); background: #f4f6f8; border: 1.5px solid #e2e6ea; border-radius: 12px; padding: 11px 14px; margin: 0 0 8px; cursor: pointer; }
  .qz-o[aria-pressed="true"] { border-color: var(--blue); background: var(--blue-soft); }
  .qz-o:disabled { cursor: default; opacity: 1; }
  .qz-n { color: var(--muted); font-weight: 700; flex: none; }
  .qz-o i { margin-left: auto; font-style: normal; font-size: 12px; font-weight: 700; white-space: nowrap; flex: none; }
  .qz-o.ok { background: #e8f7f1; border-color: #0f9d6b; }
  .qz-o.ok i, .qz-o.ok .qz-n { color: #0f9d6b; }
  .qz-o.no { background: #ffeeee; border-color: #f04452; }
  .qz-o.no i, .qz-o.no .qz-n { color: #f04452; }
  .qz-why { margin: 2px 0 0; padding: 12px 14px; border-radius: 12px; background: #f4f6f8; font-size: 14px; line-height: 1.6; color: var(--sub); }
  .qz-why a { display: block; color: var(--blue); font-weight: 700; text-decoration: none; margin-bottom: 4px; }
  .qz-score { padding: 14px 16px; border-radius: 14px; background: var(--blue-soft); margin: -4px 0 18px; font-size: 16px; }
  .qz-score b { color: var(--blue); }
  .qz-score span { display: block; font-size: 13px; color: var(--sub); margin-top: 2px; }
  .qz-go { display: block; width: 100%; border: 0; border-radius: 14px; padding: 15px; font: inherit; font-size: 16px; font-weight: 700;
    color: #fff; background: var(--blue); cursor: pointer; }
  .qz-go:disabled { background: #e2e6ea; color: var(--muted); cursor: default; }
"""

SCRIPT = """<script id="quiz-js">
(function () {
  var card = document.getElementById('quiz'); if (!card) return;
  var qs = [].slice.call(card.querySelectorAll('.qz')), go = card.querySelector('.qz-go'), pick = {};
  var p = location.pathname.split('/'), lang = p[1] || '', day = p[2] || '';
  function ready() { var n = Object.keys(pick).length; go.disabled = n < qs.length; go.textContent = n < qs.length ? qs.length + '문제 모두 고르면 채점해요' : '채점하기'; }
  qs.forEach(function (q, i) {
    q.querySelectorAll('.qz-o').forEach(function (b) {
      b.addEventListener('click', function () {
        if (card.classList.contains('done')) return;
        pick[i] = +b.getAttribute('data-o');
        q.querySelectorAll('.qz-o').forEach(function (x) { x.setAttribute('aria-pressed', String(x === b)); });
        ready();
      });
    });
  });
  // 근거 문장으로 옮기고 잠깐 비춘다
  card.addEventListener('click', function (e) {
    var a = e.target.closest('a[data-ref]'); if (!a) return;
    e.preventDefault();
    var s = document.querySelectorAll('#passage .sent')[+a.getAttribute('data-ref') - 1];
    if (s) { s.scrollIntoView({ block: 'center', behavior: 'smooth' }); s.classList.add('flash'); setTimeout(function () { s.classList.remove('flash'); }, 1600); }
  });
  go.addEventListener('click', function () {
    var ok = 0;
    qs.forEach(function (q, i) {
      var ans = +q.getAttribute('data-a');
      q.querySelectorAll('.qz-o').forEach(function (b) {
        var o = +b.getAttribute('data-o'), tag = '';
        b.disabled = true;
        if (o === ans) { b.classList.add('ok'); tag = '정답'; }
        else if (o === pick[i]) { b.classList.add('no'); tag = '내 답'; }
        if (tag) { var t = document.createElement('i'); t.textContent = tag; b.appendChild(t); }
      });
      if (pick[i] === ans) ok++; else q.querySelector('.qz-why').hidden = false;
    });
    card.classList.add('done');
    var sc = card.querySelector('.qz-score');
    sc.querySelector('b').textContent = qs.length + '문제 중 ' + ok + '개';
    sc.querySelector('span').textContent = ok === qs.length ? '모두 맞혔어요. 오늘 지문을 잘 읽었어요' : '틀린 문제는 근거 문장을 다시 읽어 보세요';
    sc.hidden = false; go.hidden = true; card.querySelector('.desc').hidden = true;
    sc.scrollIntoView({ block: 'nearest' });
    // 학습한 날로 남긴다(단어 외우기 drill.js commit 과 같은 키). 로그인했으면 서버 기록과 합친다
    try {
      var A = window.dkhAuth, key = (A && A.drillKey) || 'drill:v1', db = JSON.parse(localStorage.getItem(key) || 'null') || { items: {} };
      var d = new Date(), t = d.getFullYear() + '-' + ('0' + (d.getMonth() + 1)).slice(-2) + '-' + ('0' + d.getDate()).slice(-2);
      db.days = (db.days || []).filter(function (x) { return x !== t; }).concat([t]).slice(-400);
      localStorage.setItem(key, JSON.stringify(db));
      if (A && A.hasSession && A.hasSession() && A.sync) A.sync().catch(function () {});
    } catch (e) {}
    if (typeof gtag === 'function') gtag('event', 'quiz_done', { lang: lang, day: day, score: ok, total: qs.length,
      level: document.documentElement.classList.contains('level-a') ? 'a' : 'b' });
  });
  ready();
})();
</script>
"""

STEP_RE = re.compile(r'(<div class="step"[^>]*>)STEP \d+(</div>)')
CARD_RE = re.compile(r'  <section class="card quiz" id="quiz".*?</section>\n\n?', re.S)
ANCHOR = '  <section class="card">\n    <div class="step" id="step-words">'


def load(lang, day):
    p = ROOT / "content" / lang / f"{day}.json"
    q = json.loads(p.read_text(encoding="utf-8")).get("quiz") if p.exists() else None
    return q if valid(q) else None


def valid(quiz):
    """check_content.check_quiz 와 같은 기준. 틀린 quiz 는 카드 없이 발행한다(페이지와 메일이 멈추지 않게)."""
    def one(q):
        o = q.get("options") if isinstance(q, dict) else None
        ref = q.get("ref") if isinstance(q, dict) else None
        return (isinstance(q, dict) and isinstance(q.get("q"), str) and q["q"].strip()
                and isinstance(o, list) and len(o) == 3 and all(isinstance(x, str) and x.strip() for x in o)
                and q.get("answer") in (0, 1, 2) and not isinstance(q.get("answer"), bool)
                and isinstance(ref, list) and ref and all(isinstance(r, int) and not isinstance(r, bool) and r > 0 for r in ref)
                and isinstance(q.get("why"), str) and q["why"].strip())
    return isinstance(quiz, list) and len(quiz) == 3 and all(one(q) for q in quiz)


def card_html(quiz):
    e = html.escape
    o = [f'  <section class="card quiz" id="quiz" data-v="{VERSION}">\n    <div class="step">STEP 2</div>\n    <h2>내용 확인 문제</h2>\n',
         f'    <p class="desc">지문을 읽고 풀어 보세요. {len(quiz)}문제예요.</p>\n',
         '    <div class="qz-score" role="status" hidden><b></b> 맞혔어요<span></span></div>\n']
    for i, q in enumerate(quiz):
        o.append(f'    <fieldset class="qz" data-a="{int(q["answer"])}"><legend class="qz-q"><span>Q{i + 1}</span>{e(q["q"])}</legend>\n')
        for j, op in enumerate(q["options"]):
            o.append(f'      <button class="qz-o" type="button" data-o="{j}" aria-pressed="false"><span class="qz-n">{NUMS[j]}</span>{e(op)}</button>\n')
        refs = [int(r) for r in q.get("ref") or []]
        link = f'<a href="#passage" data-ref="{refs[0]}">근거: {", ".join(str(r) for r in refs)}번 문장 다시 읽기</a>' if refs else ""
        o.append(f'      <p class="qz-why" hidden>{link}{e(q["why"])}</p>\n    </fieldset>\n')
    o.append('    <button class="qz-go" type="button" disabled></button>\n  </section>\n')
    return "".join(o)


def renumber(page):
    n = iter(range(1, 100))
    return STEP_RE.sub(lambda m: f"{m.group(1)}STEP {next(n)}{m.group(2)}", page)


def apply(page, lang, day):
    """quiz 가 있는 날 지문 카드 뒤에 문제 카드를 넣고 STEP 번호를 다시 매긴다. 없는 날은 그대로 둔다."""
    quiz = load(lang, day)
    if not quiz:
        return page
    page = CARD_RE.sub("", page, count=1)
    page = re.sub(r'<script id="quiz-js">.*?</script>\n', "", page, count=1, flags=re.S)
    page = re.sub(r"  /\* quiz-css \*/\n.*?  /\* /quiz-css \*/\n", "", page, count=1, flags=re.S)
    if ANCHOR not in page:
        return page
    page = page.replace(ANCHOR, card_html(quiz) + "\n" + ANCHOR, 1)
    page = page.replace("  .gnb {", "  /* quiz-css */\n" + CSS + "  /* /quiz-css */\n  .gnb {", 1)
    page = page.replace("</body>", SCRIPT + "</body>", 1)
    return renumber(page)
