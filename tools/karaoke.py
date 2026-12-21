"""노래방 강조(docs/KARAOKE_PLAN.md, 시안 design/karaoke H02, 2026-12-21 사용자 결정 "단어채로"):
문장 음성을 듣는 동안 읽은 단어는 파랗게, 지금 단어는 연한 파란 칸으로 표시한다.

단어 시각은 음성 옆 시각 파일(audio/s1.mp3 → audio/s1.json, tools/timing.py)에서 읽는다. 없으면 글자 수 비율로
추정한다. 내장 음성(SpeechSynthesis)으로 읽을 때와 window.DKH_NO_KARAOKE 가 있을 때(토스 미니앱)는 하지 않는다.
앱은 window.DKH_KW(주소)로 오프라인에 남겨 둔 시각 파일을 넘길 수 있다.
템플릿은 그대로 두고 patch_page 에서 apply() 로 넣는다(seek.py 와 같은 방식). 여러 번 돌려도 같다.
"""
import re

CSS = """  /* karaoke-css */
  #passage .sent.playing .kon, #passage .sent.playing .kon .ck .e { color: var(--ink); }
  #passage .kw { border-radius: 5px; transition: background-color .12s, box-shadow .12s; }
  #passage .sent.playing .kw.kr { color: var(--blue); }
  #passage .sent.playing .kw.kc { color: var(--blue); background: var(--blue-soft); box-shadow: 0 0 0 2px var(--blue-soft); }
  /* /karaoke-css */
"""

JS = """  // karaoke-js
  var _kCache = {}, _kRow = -1, _kEl = null, _kUnits = null, _kCur = -2, _kRaf = 0;
  // 강조할 본문: 지금 보이는 것(끊어 읽기면 .chunks, 기초 수준이면 -a). 후리가나(rt, rp), 배지, 끊어 읽기의 / 와 덩어리 뜻은 건너뛴다
  function kEl(r) {
    var sel = isLevelA() ? ['.chunks-a', '.en-a', '.chunks', '.en'] : ['.chunks', '.en'];
    for (var x = 0; x < sel.length; x++) { var el = r.querySelector(sel[x]); if (el && el.getClientRects().length) return el; }
    return (isLevelA() && r.querySelector('.en-a')) || r.querySelector('.en');
  }
  function kNodes(el) {
    var out = [], w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT, { acceptNode: function (n) {
      for (var p = n.parentNode; p && p !== el; p = p.parentNode) {
        if (p.nodeName === 'RT' || p.nodeName === 'RP' || (p.classList && (p.classList.contains('badge') || p.classList.contains('s') || p.classList.contains('k')))) return NodeFilter.FILTER_REJECT;
      }
      return NodeFilter.FILTER_ACCEPT;
    } });
    while (w.nextNode()) out.push(w.currentNode);
    return out;
  }
  // 단어 글자 범위를 <span class="kw" data-k> 로 감싼다(태그를 넘나드는 단어는 조각마다). 한 본문에 한 번만
  function kWrap(el, words) {
    if (el._kw) return el._kw;
    var nodes = kNodes(el), full = '', at = [];
    nodes.forEach(function (n) { at.push(full.length); full += n.nodeValue; });
    var ranges = [], cur = 0;
    words.forEach(function (w, k) {
      var a = full.indexOf(w, cur);
      if (a < 0) return;
      ranges.push([a, a + w.length, k]); cur = a + w.length;
    });
    for (var x = ranges.length - 1; x >= 0; x--) {
      var r = ranges[x];
      for (var j = nodes.length - 1; j >= 0; j--) {
        var n = nodes[j], s = at[j], e = s + n.nodeValue.length;
        if (e <= r[0] || s >= r[1]) continue;
        var a = Math.max(r[0], s) - s, b = Math.min(r[1], e) - s;
        if (b < n.nodeValue.length) n.splitText(b);
        var mid = a ? n.splitText(a) : n;
        var sp = document.createElement('span');
        sp.className = 'kw'; sp.setAttribute('data-k', r[2]);
        mid.parentNode.insertBefore(sp, mid); sp.appendChild(mid);
      }
    }
    el._kw = true;
    return true;
  }
  // 시각 파일이 없을 때: 글자 수 비율로 추정(일본어는 문장부호로 끊는다). 시각은 길이 비율(0~1)
  function kGuess(el) {
    var text = kNodes(el).map(function (n) { return n.nodeValue; }).join('');
    var parts = '{{lang}}' === 'ja' ? text.match(/[^、。！？「」]+[、。！？」]*/g) : text.match(/\\S+/g);
    parts = (parts || []).map(function (p) { return p.trim(); }).filter(Boolean);
    var total = parts.reduce(function (s, p) { return s + p.length; }, 0) || 1, run = 0;
    return { rel: true, w: parts.map(function (p) { var a = run / total; run += p.length; return [p, a, run / total]; }) };
  }
  function kClear() {
    if (_kEl) { _kEl.classList.remove('kon'); [].forEach.call(_kEl.querySelectorAll('.kw'), function (s) { s.classList.remove('kr', 'kc'); }); }
    _kCur = -2;
  }
  function kMark(i) {
    kClear(); _kRow = i; _kEl = null; _kUnits = null;
    if (i < 0 || window.DKH_NO_KARAOKE) return;
    var src = isLevelA() ? (AUDIO_A[i] || null) : (AUDIO[i] || null);
    if (!src) return;  // 내장 음성은 단어 시각을 알 수 없다
    var el = kEl(rows[i]), url = src.replace(/\\.mp3(\\?.*)?$/, '.json'), row = i;
    function use(d) {
      if (_kRow !== row) return;
      d = d || kGuess(el);
      kWrap(el, d.w.map(function (w) { return w[0]; }));
      _kEl = el; _kUnits = d; el.classList.add('kon'); kLoop();
    }
    if (!(url in _kCache) && window.DKH_KW) {  // 앱이 오프라인으로 남겨 둔 시각 파일
      try { var kept = window.DKH_KW(new URL(url, document.baseURI).href); if (kept && kept.w) _kCache[url] = kept; } catch (e) {}
    }
    if (url in _kCache) { use(_kCache[url]); return; }
    fetch(url).then(function (r) { return r.ok ? r.json() : null; }).catch(function () { return null; })
      .then(function (d) { _kCache[url] = d && d.w && d.w.length ? d : null; use(_kCache[url]); });
  }
  function kTick() {
    _kRaf = 0;
    if (!_kEl || !_kUnits) return;
    if (kEl(rows[_kRow]) !== _kEl) { kMark(_kRow); return; }  // 듣는 중에 수준이나 끊어 읽기를 바꿨다
    var t = player.currentTime, d = player.duration, w = _kUnits.w, k = -1;
    if (_kUnits.rel) { if (!d || !isFinite(d)) { kLoop(); return; } t = t / d; }
    else t += 0.05;  // 칠하는 데 걸리는 틈만큼 조금 앞서
    for (var x = 0; x < w.length; x++) { if (w[x][1] <= t) k = x; else break; }
    if (player.ended) k = w.length;
    if (k !== _kCur) {
      _kCur = k;
      [].forEach.call(_kEl.querySelectorAll('.kw'), function (s) {
        var n = +s.getAttribute('data-k');
        s.classList.toggle('kr', n < k); s.classList.toggle('kc', n === k);
      });
    }
    kLoop();
  }
  function kLoop() { if (!_kRaf && !player.paused && _kEl) _kRaf = requestAnimationFrame(kTick); }
  player.addEventListener('play', kLoop);
  player.addEventListener('seeked', function () { _kCur = -2; if (!_kRaf && _kEl) _kRaf = requestAnimationFrame(kTick); });
  // /karaoke-js
"""

# 옛 재생 스크립트 가운데 바꿀 곳. (옛 문구, 새 문구)
HOOKS = (
    ("function mark(i) { rows.forEach(function (r, k) { r.classList.toggle('playing', k === i); }); }",
     "function mark(i) { rows.forEach(function (r, k) { r.classList.toggle('playing', k === i); }); if (typeof kMark === 'function') kMark(i); }"),
)

_CSS_RE = re.compile(r"  /\* karaoke-css \*/\n.*?  /\* /karaoke-css \*/\n", re.S)
_JS_RE = re.compile(r"  // karaoke-js\n.*?  // /karaoke-js\n", re.S)
_CSS_AT = "  /* seek-css */\n"
_JS_AT = "  // seek-js\n"


def apply(page, lang):
    """재생바 이동(seek)이 들어간 지문 페이지에 노래방 강조를 넣는다. 이미 있으면 지금 내용으로 바꾼다."""
    if _JS_AT not in page:
        return page
    js = JS.replace("{{lang}}", lang)
    if _CSS_RE.search(page):
        page = _CSS_RE.sub(lambda m: CSS, page, count=1)
    else:
        page = page.replace(_CSS_AT, CSS + _CSS_AT, 1)
    if _JS_RE.search(page):
        page = _JS_RE.sub(lambda m: js, page, count=1)
    else:
        page = page.replace(_JS_AT, js + _JS_AT, 1)
    for old, new in HOOKS:
        if new not in page:
            page = page.replace(old, new, 1)
    return page
