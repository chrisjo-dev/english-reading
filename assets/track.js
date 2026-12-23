// 독해한입 행동 기록(계획 docs/funnel-analytics-plan.md 4~10절). 모은 줄은 api Worker /track 이 Supabase dkh_track 에 넣는다.
// - 사이트: tools/late3p.py 의 로더가 모든 페이지에 이 파일을 붙인다. 앱: 앱 저장소 tools/sync-site.sh 가 번들에 싣고 window.DKH_DEVICE 를 먼저 둔다.
// - 다른 코드는 window.dkhT(이름, props) 와 window.dkhTrack(끄기, 켜기, 기기 번호)만 쓴다. GA 로 보내던 기록은 gtag 를 감싸 새 이름으로도 남긴다(4-3 표).
// - 모으지 않는 것: 내 해석 글, AI 질문과 답, 이메일 칸 값, 이름, 주소 쿼리, 광고 클릭 ID 값. 글 칸은 글자 수만 센다.
// - 끄기(dkh-track-off=1)면 아무것도 모으지 않고, 로더는 GA4 와 Clarity 를 부르지 않는다. 브라우저 GPC 신호가 있으면 처음부터 끈다.
(function () {
  'use strict';
  if (window.dkhTrack) return;
  var W = window, D = document, API = 'https://api.dokhaehanip.com';
  var APP = W.DKH_DEVICE && /^[a-f0-9]{32}$/.test(W.DKH_DEVICE.id) ? W.DKH_DEVICE : null;
  function get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }
  function set(k, v) { try { if (v === null) localStorage.removeItem(k); else localStorage.setItem(k, v); } catch (e) {} }
  function hex(n) {
    var a = new Uint8Array(n), s = '';
    try { crypto.getRandomValues(a); } catch (e) { for (var i = 0; i < n; i++) a[i] = Math.random() * 256 | 0; }
    for (var j = 0; j < n; j++) s += (a[j] < 16 ? '0' : '') + a[j].toString(16);
    return s;
  }
  function uuid() { var h = hex(16); return h.slice(0, 8) + '-' + h.slice(8, 12) + '-4' + h.slice(13, 16) + '-' + '89ab'[parseInt(h[16], 16) & 3] + h.slice(17, 20) + '-' + h.slice(20); }
  function isOff() { var v = get('dkh-track-off'); return v === '1' || (v === null && navigator.globalPrivacyControl === true); }
  var host = location.hostname;
  // 로컬 주소에서는 보내지 않는다(앱은 DKH_DEVICE 가 있을 때만 보낸다)
  var local = !APP && (host === 'localhost' || host === '127.0.0.1' || host === '' || location.protocol === 'file:');
  var device = APP ? APP.id : get('dkh-vid');
  if (!APP && !/^[a-f0-9]{32}$/.test(device || '') && !isOff()) { device = hex(16); set('dkh-vid', device); }
  var surface = APP ? (APP.surface === 'android' ? 'android' : 'ios') : 'web';
  var flags = [];
  if (/[?&]test=1(&|$)/.test(location.search)) flags.push('test');
  if (navigator.webdriver) flags.push('bot');
  if (get('dkh-op') === '1') flags.push('op');

  var PG = W.DKH_PAGE || {};
  var parts = location.pathname.split('/');
  var LANG = PG.lang || (/^(en|ja|de)$/.test(parts[1]) ? parts[1] : null);
  var DAY = PG.day || (/^20\d\d-\d\d-\d\d$/.test(parts[2] || '') ? parts[2] : null);
  var PAGE = PG.page || location.pathname;

  // 보내기: 5초마다 묶어서. 탭을 숨기면 sendBeacon. 실패분은 200줄까지 두었다가 다음에 보낸다
  var buf = [], timer = 0, QKEY = 'dkh-tq';
  var visit = null;
  function now() { return Date.now(); }
  function T(name, props, extra) {
    if (isOff() || local || !device) return;
    if (name !== 'visit') touchVisit();
    var r = { id: uuid(), at: now(), name: name, visit: visit && visit.id, page: PAGE, lang: LANG, day: DAY, props: props || {} };
    if (extra) for (var k in extra) r[k] = extra[k];
    buf.push(r);
    if (buf.length >= 40) flush(); else if (!timer) timer = setTimeout(flush, 5000);
  }
  var kh = null, KHKEY = 'dkh-kh-sent';
  function body(rows, token) {
    var b = { device: device, surface: surface, rows: rows, flags: flags };
    if (APP && APP.ver) b.app_ver = APP.ver;
    if (kh && get(KHKEY) !== device) b.kh = kh;
    if (token) { b.token = token; b.sec = secret; } // 잇기는 이 기기의 비밀값을 함께 보내야 받는다
    return JSON.stringify(b);
  }
  function keep(rows) {
    var q = [];
    try { q = JSON.parse(get(QKEY)) || []; } catch (e) {}
    rows.forEach(function (r) { if (r.name !== 'identify') { r.flags = ['queued']; q.push(r); } });
    set(QKEY, JSON.stringify(q.slice(-200)));
  }
  function flush(beacon) {
    clearTimeout(timer); timer = 0;
    while (buf.length) {
      var rows = buf.splice(0, 50), token = null;
      for (var i = 0; i < rows.length; i++) if (rows[i].name === 'identify') token = rows[i]._t;
      rows.forEach(function (r) { delete r._t; });
      var text = body(rows, token), sentKh = text.indexOf('"kh"') > 0;
      if (beacon && navigator.sendBeacon && text.length < 60000) {
        if (navigator.sendBeacon(API + '/track', new Blob([text], { type: 'text/plain' }))) continue; // 응답을 못 보므로 kh 는 보냈다고 적지 않는다
      }
      (function (rows, sentKh) {
        try {
          origFetch(API + '/track', { method: 'POST', body: text, keepalive: text.length < 60000, headers: { 'Content-Type': 'text/plain' } })
            .then(function (r) { if (r.ok && sentKh) set(KHKEY, device); if (r.status >= 500 || r.status === 429) keep(rows); }, function () { keep(rows); });
        } catch (e) { keep(rows); }
      })(rows, sentKh);
    }
  }
  var origFetch = W.fetch ? W.fetch.bind(W) : null;

  // 방문: 30분 넘게 기록이 없거나 새 utm 으로 들어오면 새 방문(2절)
  var Q = new URLSearchParams(location.search);
  var utm = {};
  ['source', 'medium', 'campaign', 'content', 'term'].forEach(function (k) { var v = Q.get('utm_' + k); if (v) utm[k] = v.slice(0, 60); });
  function touchVisit() {
    var t = now();
    if (!visit || t - visit.last > 18e5) startVisit(t);
    else { visit.last = t; set('dkh-visit', JSON.stringify(visit)); }
  }
  function env() {
    var ua = navigator.userAgent, w = innerWidth;
    var inapp = /KAKAOTALK/i.test(ua) ? 'kakaotalk' : /Instagram/i.test(ua) ? 'instagram' : /FBAN|FBAV/i.test(ua) ? 'facebook'
      : /NAVER/i.test(ua) ? 'naver' : /Line\//i.test(ua) ? 'line' : 'none';
    var os = /iPhone|iPad|iPod/.test(ua) ? 'ios' : /Android/.test(ua) ? 'android' : /Mac OS/.test(ua) ? 'mac' : /Windows/.test(ua) ? 'windows' : 'other';
    var br = /SamsungBrowser/.test(ua) ? 'samsung' : /Edg\//.test(ua) ? 'edge' : /CriOS|Chrome\//.test(ua) ? 'chrome' : /Firefox|FxiOS/.test(ua) ? 'firefox' : /Safari\//.test(ua) ? 'safari' : 'other';
    var c = navigator.connection;
    return { kind: w < 768 ? 'phone' : w < 1024 ? 'tablet' : 'desktop', vw: w, vh: innerHeight, dpr: W.devicePixelRatio || 1,
      browser: br, os: os, inapp: inapp, net: (c && c.effectiveType) || '', build: (D.documentElement.getAttribute('data-build') || (APP && APP.ver) || '').slice(0, 7) };
  }
  function startVisit(t) {
    visit = { id: hex(8), last: t };
    set('dkh-visit', JSON.stringify(visit));
    var ref = '';
    try { var u = new URL(D.referrer); if (u.hostname !== host) ref = u.hostname; } catch (e) {}
    var first = null;
    try { first = JSON.parse(get('dkh-first')); } catch (e) {}
    if (!first) { first = { utm: utm, ref_host: ref, land: PAGE, d: new Date().toISOString().slice(0, 10) }; set('dkh-first', JSON.stringify(first)); }
    T('visit', { utm: utm, click_id: !!(Q.get('gclid') || Q.get('fbclid') || Q.get('msclkid')), ref_host: ref, land: PAGE, first: { ref_host: first.ref_host, land: first.land, d: first.d, utm_source: first.utm && first.utm.source, utm_campaign: first.utm && first.utm.campaign }, env: env() });
  }
  (function () {
    try { visit = JSON.parse(get('dkh-visit')); } catch (e) {}
    var stored = visit && visit.utm;
    if (!visit || now() - visit.last > 18e5 || (utm.campaign && utm.campaign !== stored)) { if (!isOff() && !local) { startVisit(now()); visit.utm = utm.campaign; set('dkh-visit', JSON.stringify(visit)); } }
    // utm 과 광고 클릭 번호는 적은 뒤 주소창에서 지운다
    if (Q.toString() && /(^|&)(utm_|gclid|fbclid|msclkid)/.test(Q.toString())) {
      ['utm_source', 'utm_medium', 'utm_campaign', 'utm_content', 'utm_term', 'gclid', 'fbclid', 'msclkid'].forEach(function (k) { Q.delete(k); });
      try { history.replaceState(history.state, '', location.pathname + (Q.toString() ? '?' + Q : '') + location.hash); } catch (e) {}
    }
  })();

  // 기기 비밀값(지우기 요청용). 서버에는 해시만 간다
  var secret = get('dkh-sec');
  if (!APP && !isOff() && !local) {
    if (!/^[a-f0-9]{32}$/.test(secret || '')) { secret = hex(16); set('dkh-sec', secret); }
    try {
      if (get(KHKEY) !== device && crypto.subtle) crypto.subtle.digest('SHA-256', new TextEncoder().encode(secret)).then(function (d) {
        kh = Array.prototype.map.call(new Uint8Array(d), function (x) { return (x < 16 ? '0' : '') + x.toString(16); }).join('');
      });
    } catch (e) {}
  }

  // 끄고 켜기. 끄면 이 기기에서 모인 줄을 지우는 요청을 보낸다(10절)
  function setOff(on) {
    set('dkh-track-off', on ? '1' : '0');
    if (!on) return;
    buf = []; set(QKEY, null);
    try { W['ga-disable-G-43L9WRDB2N'] = true; if (W.clarity) W.clarity('consent', false); } catch (e) {}
    if (device && /^[a-f0-9]{32}$/.test(secret || '') && origFetch && !APP) {
      origFetch(API + '/track/forget', { method: 'POST', body: JSON.stringify({ device: device, secret: secret }), headers: { 'Content-Type': 'text/plain' } }).catch(function () {});
    }
    if (!APP) { set('dkh-vid', null); set('dkh-sec', null); set(KHKEY, null); set('dkh-visit', null); device = null; secret = null; }
  }
  W.dkhTrack = { isOff: isOff, setOff: setOff, device: function () { return device; }, flush: function () { flush(true); } };
  W.dkhT = T;

  // 이전에 못 보낸 줄
  (function () {
    var q = null;
    try { q = JSON.parse(get(QKEY)); } catch (e) {}
    if (q && q.length && !isOff() && !local) { set(QKEY, null); q.forEach(function (r) { buf.push(r); }); timer = setTimeout(flush, 3000); }
  })();

  // GA 로 보내던 기록을 새 이름으로도 남긴다(4-3 표). GA 에는 지금 이름 그대로 간다
  var GA = {
    audio_play: function () { return null; },  // 듣기는 지문 화면 코드가 dkhT('play') 로 직접 남긴다
    speed_change: function (p) { return ['rate', { speed: p.speed }]; },
    level_switch: function (p) { return ['level_change', { level: p.to }]; },
    ko_toggle: function (p) { return ['view_toggle', { what: 'ko_all', on: !!p.on }]; },
    chunk_toggle: function (p) { return ['view_toggle', { what: 'chunk', on: !!p.on }]; },
    furigana_toggle: function (p) { return ['view_toggle', { what: 'furi', on: !!p.on }]; },
    word_audio: function (p) { return ['word_audio', p.word ? { word: String(p.word).slice(0, 40) } : {}]; },
    copy_passage: function () { return ['copy_passage', {}]; },
    howto_open: function () { return ['ui_open', { ui: 'tour' }]; },
    gnb_menu_open: function () { return ['ui_open', { ui: 'gnb_menu' }]; },
    gnb_sheet_open: function () { return ['ui_open', { ui: 'gnb_menu' }]; },
    quiz_done: function (p) { return ['quiz_done', { right: p.score, total: p.total }]; },
    topic_vote: function (p) { return ['topic_vote', { value: p.vote || p.value }]; },
    feedback: function (p) { return ['feedback', { value: p.type }]; },
    word_drill_start: function (p) { return ['drill_start', { mode: p.mode, scope: p.day === 'review' ? 'review' : 'today' }]; },
    word_drill_done: function (p) { return ['drill_done', { mode: p.mode, scope: p.day === 'review' ? 'review' : 'today', right: p.first_try, total: p.total }]; },
    word_review_start: function () { return ['drill_start', { scope: 'review' }]; },
    word_week_start: function (p) { return ['drill_start', { scope: 'week', mode: p.mode }]; },
    word_gate_shown: function (p) { return ['join_prompt_shown', { from: 'gate_' + p.from }]; },
    retry_start: function (p) { return ['retry_start', { total: p.n }]; },
    retry_done: function (p) { return ['retry_done', { total: p.n, right: p.known }]; },
    answer_paste: function (p) { return ['answer_paste', { len: p.len }]; },
    notes_open: function () { return ['notes_open', {}]; },
    notes_export: function () { return ['notes_export', {}]; },
    line_compare: function () { return null; },  // 문장 번호가 필요해 아래 누름에서 남긴다
    subscribe: function (p) { return ['subscribe_submit', { level: p.level }]; },
    feedback_copy: function () { return ['ask_copy', {}]; },
    login_view: function () { return null; },  // join_view 는 start() 가 직접 남긴다(이 파일이 join.js 보다 늦게 돌 수 있다)
    login_start: function (p) { return ['join_method', { method: p.provider }]; },
    sign_up: function (p) { setTimeout(identify, 500); return ['signup', { method: p.method }]; },
    login: function (p) { setTimeout(identify, 500); return ['login', { method: p.method }]; },
    openchat_join: function () { return ['openchat_join', {}]; },
    openchat_close: function () { return ['openchat_close', {}]; }
  };
  var origGtag = W.gtag;
  function ga(name, p) { try { if (typeof origGtag === 'function') origGtag('event', name, p); } catch (e) {} }
  W.gtag = function (cmd, name, p) {
    try {
      if (cmd === 'event' && GA[name]) { var m = GA[name](p || {}); if (m) T(m[0], m[1]); }
    } catch (e) {}
    if (typeof origGtag === 'function') return origGtag.apply(this, arguments);
  };

  if (isOff() || local) return;

  // 로그인 상태면 잇기 표에 남긴다(하루 한 번). Worker 가 토큰을 확인한다(7절)
  function identify() {
    var a = null;
    try { a = JSON.parse(get('dkh-auth')); } catch (e) {}
    var tok = a && (a.access_token || (a.currentSession && a.currentSession.access_token));
    var uid = a && ((a.user && a.user.id) || (a.currentSession && a.currentSession.user && a.currentSession.user.id));
    var k = uid + '|' + new Date().toISOString().slice(0, 10);
    if (!tok || !uid || get('dkh-idt') === k) return;
    set('dkh-idt', k);
    T('identify', {}, { _t: tok });
  }
  W.dkhTrack.identify = identify;
  identify();

  // 여기부터는 문서가 다 읽힌 뒤에 한다(로더가 이 파일을 머리에서 async 로 붙인다)
  function start() {
  T('page_view', { from_path: (function () { try { var u = new URL(D.referrer); return u.hostname === host ? u.pathname : ''; } catch (e) { return ''; } })() });

  // 요소 이름(5절): data-track, 없으면 고정 id, 없으면 가장 가까운 이름 + 태그 + 순번
  var CLICKABLE = 'a[href], button, input, select, textarea, label, summary, [role=button], [data-track]';
  var IDS = { play: 'passage.play', 'pbar-pp': 'player.toggle', 'pbar-sp': 'passage.speed', 'pbar-close': 'player.close', kobtn: 'view.ko_all',
    chunkbtn: 'view.chunk', furi: 'view.furi', copy: 'passage.copy', copymine: 'mine.ask_copy', 'gnb-me': 'gnb.login' };
  function nameOf(el) {
    if (!el || el === D) return 'none';
    var t = el.closest && el.closest('[data-track]');
    if (t && t === el.closest(CLICKABLE)) return t.getAttribute('data-track');
    var c = el.closest ? el.closest(CLICKABLE) : null;
    if (!c) return 'none';
    if (c.id && !/\d{3,}/.test(c.id)) return IDS[c.id] || c.id.replace(/[^a-z0-9_-]/gi, '').toLowerCase();
    if (c.closest('#passage .sent') && c.classList.contains('no')) return 'passage.sent_play';
    var anc = c.parentElement && c.parentElement.closest('[data-track], [id]');
    var an = anc ? (anc.getAttribute('data-track') || anc.id) : 'page';
    var same = anc ? anc.querySelectorAll(c.tagName) : D.querySelectorAll(c.tagName);
    return an + '>' + c.tagName.toLowerCase() + ':' + Array.prototype.indexOf.call(same, c);
  }

  // 구역(지금 tools/track.py 규칙): 지문, 단어, 체크 포인트, 학습 가이드, 구독 카드
  var hasPassage = !!D.getElementById('passage');
  function card(sel) { var e = D.querySelector(sel); return e && (e.closest('.card') || e); }
  function member() { return get('dkh-auth') !== null; }
  if ('IntersectionObserver' in W) {
    var seen = {}, pts = card('#step-points'), ms = 0, since = 0, read = false, inView = false;
    var enough = function (en) { return en.isIntersecting && en.intersectionRect.height >= Math.min(en.boundingClientRect.height * 0.5, innerHeight * 0.4); };
    var tick = function () {
      var t = now();
      if (since) ms += t - since;
      since = inView && !D.hidden ? t : 0;
      if (!read && ms >= 8000) { read = true; ga('points_read', { lang: LANG || '', day: DAY || '' }); T('points_read', {}); }
    };
    var io = new IntersectionObserver(function (list) {
      list.forEach(function (en) {
        var name = en.target.getAttribute('data-track');
        if (enough(en) && !seen[name]) {
          seen[name] = 1; ga('section_view', { lang: LANG || '', day: DAY || '', section: name }); T('section_view', { section: name });
          if (name === 'subscribe' && !member()) T('join_prompt_shown', { from: 'subscribe_card' });
        }
        if (en.target === pts) { inView = enough(en); tick(); }
      });
    }, { threshold: [0, 0.1, 0.25, 0.5, 0.75, 1] });
    [['passage', '#passage'], ['words', '#step-words'], ['points', '#step-points'], ['guide', '.card.guide'], ['subscribe', '#subscribe']]
      .forEach(function (x) { var e = card(x[1]); if (e) { e.setAttribute('data-track', x[0]); io.observe(e); } });
    setInterval(function () { if (since) tick(); }, 1000);
    D.addEventListener('visibilitychange', tick);

    // 위 메뉴 로그인 단추(비로그인, 페이지당 한 번)
    var gm = D.getElementById('gnb-me');
    if (gm && !member()) new IntersectionObserver(function (l, o) { if (l[0].isIntersecting) { o.disconnect(); T('join_prompt_shown', { from: 'gnb_login' }); } }).observe(gm);
  }
  if (location.pathname === '/me/' && !member()) T('join_prompt_shown', { from: 'me' });

  // 지문 읽음(2절): 마지막 문장이 보였고 지문 카드가 20초 넘게 보였을 때, 또는 전체 듣기가 끝났을 때. 지문마다 하루 한 번
  var doneKey = 'dkh-done:' + LANG + '/' + DAY, today = new Date().toISOString().slice(0, 10);
  var pVisible = 0, pSince = 0, lastSeen = false, done = get(doneKey) === today;
  function level() { return D.documentElement.classList.contains('level-a') ? 'a' : 'b'; }
  function passageDone() {
    if (done) return;
    done = true; set(doneKey, today);
    T('passage_done', { level: level(), visible_ms: pVisible });
  }
  if (hasPassage && DAY) {
    T('passage_open', { level: level() });
    var pc = card('#passage'), rows = D.querySelectorAll('#passage .sent');
    var pTick = function () { var t = now(); if (pSince) pVisible += t - pSince; pSince = pIn && !D.hidden ? t : 0; if (lastSeen && pVisible >= 20000) passageDone(); };
    var pIn = false;
    if ('IntersectionObserver' in W && pc) {
      new IntersectionObserver(function (l) { pIn = l[0].isIntersecting; pTick(); }).observe(pc);
      if (rows.length) new IntersectionObserver(function (l, o) { if (l[0].isIntersecting) { lastSeen = true; o.disconnect(); pTick(); } }).observe(rows[rows.length - 1]);
      setInterval(function () { if (pSince) pTick(); }, 2000);
      D.addEventListener('visibilitychange', pTick);
    }
  }
  W.dkhTrack.passageDone = passageDone;

  // 스크롤 깊이
  var scrollMax = 0;
  function onScroll() {
    var h = D.documentElement.scrollHeight - innerHeight;
    var p = h <= 0 ? 100 : Math.min(100, Math.floor((scrollY / h) * 100));
    [25, 50, 75, 100].forEach(function (s) { if (p >= s && scrollMax < s) T('scroll', { pct: s }); });
    if (p > scrollMax) scrollMax = p >= 100 ? 100 : p >= 75 ? 75 : p >= 50 ? 50 : p >= 25 ? 25 : scrollMax;
  }
  addEventListener('scroll', function () { if (!onScroll.t) onScroll.t = setTimeout(function () { onScroll.t = 0; onScroll(); }, 300); }, { passive: true });

  // 누름, 헛누름, 연타(5절)
  var changed = 0, recent = [];
  if ('MutationObserver' in W) new MutationObserver(function () { changed++; }).observe(D.documentElement, { subtree: true, childList: true, attributes: true, characterData: true });
  D.addEventListener('click', function (e) {
    var el = e.target, c = el.closest && el.closest(CLICKABLE), r = D.documentElement;
    var p = { el: nameOf(el), kind: !c ? 'none' : /^(INPUT|SELECT|TEXTAREA|LABEL)$/.test(c.tagName) ? 'field' : c.tagName === 'A' ? 'link' : 'button',
      x: Math.round(e.clientX / innerWidth * 1000) / 1000, y: Math.round(e.clientY / innerHeight * 1000) / 1000,
      px: Math.round(e.pageX), py: Math.round(e.pageY), vw: innerWidth, vh: innerHeight, sy: Math.round(scrollY) };
    if (c && c.tagName === 'A') {
      try { var u = new URL(c.href); if (u.hostname === host) p.to_path = u.pathname; else if (/apps\.apple\.com|play\.google\.com/.test(u.hostname)) T('app_badge_click', { el: p.el }); } catch (x) {}
    }
    if (c && c.classList.contains('lw-cmp')) { var s = c.closest('.sent'); T('note_compare', { sent: Array.prototype.indexOf.call(D.querySelectorAll('#passage .sent'), s) + 1 }); }
    T('click', p);
    var t = now();
    recent = recent.filter(function (x) { return t - x.t < 1000; });
    recent.push({ t: t, x: e.clientX, y: e.clientY });
    var near = recent.filter(function (x) { return Math.abs(x.x - e.clientX) < 30 && Math.abs(x.y - e.clientY) < 30; });
    if (near.length === 3) T('rage_click', Object.assign({ n: 3 }, p));
    if (!c) {
      var before = changed, sy = scrollY, href = location.href;
      setTimeout(function () { if (changed === before && scrollY === sy && location.href === href) T('dead_click', p); }, 1000);
    }
  }, true);

  // 가입 안(3절 D): 가입 뒤 화면 단계, 동의 칸 켬과 끔(전체 동의가 바꾼 칸도), 이메일 칸 상태(값은 모으지 않는다)
  var STEP = { '/join/agree/': 'agree', '/join/marketing/': 'marketing', '/join/email/': 'email', '/join/done/': 'done' }[location.pathname];
  if (STEP) T('join_step', { step: STEP });
  if (location.pathname === '/join/' || location.pathname === '/login/') T('join_view', { from: new URLSearchParams(location.search).get('from') || (location.pathname === '/login/' ? 'login' : 'direct') });
  var AGREE = { agreeAge: 'agree_age', agreePriv: 'agree_priv', agreeMail: 'agree_mail', agreeAd: 'agree_ad' }, agreeWas = {};
  Object.keys(AGREE).forEach(function (k) { var x = D.getElementById(k); if (x) agreeWas[k] = x.checked; });
  D.addEventListener('change', function (e) {
    var t = e.target;
    if (t && t.type === 'checkbox' && /^agree/.test(t.id)) setTimeout(function () {
      Object.keys(agreeWas).forEach(function (k) {
        var x = D.getElementById(k);
        if (x && x.checked !== agreeWas[k]) { agreeWas[k] = x.checked; T('field_change', { field: AGREE[k], state: x.checked ? 'on' : 'off' }); }
      });
    }, 0);
    if (t && t.type === 'email') T('field_change', { field: 'email', state: !t.value ? 'empty' : t.checkValidity() ? 'filled' : 'invalid' });
  }, true);

  // 내 해석 칸: 떠날 때 글이 있으면 문장 번호와 글자 수만(글은 모으지 않는다)
  D.addEventListener('focusout', function (e) {
    var ta = e.target;
    if (!ta || ta.tagName !== 'TEXTAREA' || !ta.closest('.lw') || !ta.value.trim()) return;
    var s = ta.closest('.sent');
    T('note_write', { sent: Array.prototype.indexOf.call(D.querySelectorAll('#passage .sent'), s) + 1, len: ta.value.trim().length });
  }, true);

  // Clarity 가리기와 기기 번호 태그(10절, 14절 1번)
  [].forEach.call(D.querySelectorAll('textarea, input[type=email], input[type=text], #mine, .lw, .mine'), function (x) { x.setAttribute('data-clarity-mask', 'true'); });
  addEventListener('load', function () { setTimeout(function () { try { if (W.clarity) W.clarity('set', 'device', device); } catch (e) {} }, 100); });

  // 오류(8절)
  function noq(s) { return String(s || '').replace(/[?#][^\s:)]*/g, ''); }
  function short(u) { try { var x = new URL(u, location.href); return x.hostname === host ? x.pathname : x.hostname + x.pathname; } catch (e) { return String(u || '').slice(0, 120); } }
  addEventListener('error', function (e) {
    var t = e.target;
    if (t && t !== W && (t.tagName === 'IMG' || t.tagName === 'AUDIO')) { T('media_fail', { media: short(t.currentSrc || t.src), code: t.tagName === 'IMG' ? 'image' : 'audio' }); return; }
    if (t && t !== W) return;
    T('js_error', { msg: noq(e.message).slice(0, 200), file: short(e.filename), line: e.lineno, col: e.colno,
      stack: e.error && e.error.stack ? noq(e.error.stack).split('\n').slice(0, 4).join('\n').slice(0, 500) : '' });
  }, true);
  addEventListener('unhandledrejection', function (e) {
    var r = e.reason;
    T('js_error', { msg: noq((r && r.message) || r || 'unhandledrejection').slice(0, 200), file: '', line: 0, col: 0,
      stack: r && r.stack ? noq(r.stack).split('\n').slice(0, 4).join('\n').slice(0, 500) : '' });
  });
  if (origFetch) W.fetch = function (input, init) {
    var url = typeof input === 'string' ? input : (input && input.url) || '', t0 = now();
    var watch = /api\.dokhaehanip\.com|supabase\.co/.test(url) && url.indexOf('/track') < 0;
    var p = origFetch(input, init);
    if (watch) p.then(function (r) { if (r.status >= 400) T('req_fail', { url: short(url), status: r.status, dur_ms: now() - t0 }); },
      function () { T('req_fail', { url: short(url), status: 0, dur_ms: now() - t0 }); });
    return p;
  };

  // 성능과 떠남(탭을 처음 숨길 때 한 번)
  var perf = {}, visMs = 0, visSince = D.hidden ? 0 : now(), left = false;
  try {
    new PerformanceObserver(function (l) { var x = l.getEntries(); if (x.length) perf.lcp = Math.round(x[x.length - 1].startTime); }).observe({ type: 'largest-contentful-paint', buffered: true });
    new PerformanceObserver(function (l) { l.getEntries().forEach(function (x) { if (x.name === 'first-contentful-paint') perf.fcp = Math.round(x.startTime); }); }).observe({ type: 'paint', buffered: true });
    new PerformanceObserver(function (l) { l.getEntries().forEach(function (x) { if (!x.hadRecentInput) perf.cls = Math.round(((perf.cls || 0) + x.value) * 1000) / 1000; }); }).observe({ type: 'layout-shift', buffered: true });
    new PerformanceObserver(function (l) { l.getEntries().forEach(function (x) { if (x.interactionId && x.duration > (perf.inp || 0)) perf.inp = x.duration; }); }).observe({ type: 'event', durationThreshold: 40, buffered: true });
  } catch (e) {}
  function leave() {
    if (D.hidden || leave.force) {
      if (visSince) { visMs += now() - visSince; visSince = 0; }
      if (!left) {
        left = true;
        if (W.__dkhAudioReady) perf.audio_ready_ms = W.__dkhAudioReady;
        if (Object.keys(perf).length) T('perf', perf);
        T('page_leave', { visible_ms: visMs, scroll_max: scrollMax });
      }
      flush(true);
    } else visSince = now();
  }
  D.addEventListener('visibilitychange', leave);
  addEventListener('pagehide', function () { leave.force = true; leave(); });

  // 첫 방문 아래 띠(10절): 한 번만. 끄기를 누르면 바로 끈다
  if (!APP && get('dkh-track-off') === null && navigator.globalPrivacyControl !== true && D.body) {
    set('dkh-track-off', '0');
    var bar = D.createElement('div');
    bar.setAttribute('role', 'status');
    bar.setAttribute('data-track', 'trackbar');
    bar.style.cssText = 'position:fixed;left:12px;right:12px;bottom:calc(12px + env(safe-area-inset-bottom));z-index:2147483000;max-width:520px;margin:0 auto;'
      + 'display:flex;gap:10px;align-items:center;background:#191f28;color:#fff;border-radius:14px;padding:11px 12px 11px 16px;font:14px/1.45 Pretendard,system-ui,sans-serif;box-shadow:0 6px 24px rgba(0,0,0,.18)';
    bar.innerHTML = '<span style="flex:1">더 나은 독해한입을 위해 이용 기록을 모아요. <a href="/privacy/#stats" style="color:#9db4ff">자세히</a></span>'
      + '<button type="button" data-track="trackbar.off" style="background:none;border:0;color:#c6ccd4;font:inherit;padding:6px 8px;cursor:pointer">끄기</button>'
      + '<button type="button" data-track="trackbar.ok" style="background:#2a52d4;border:0;color:#fff;font:inherit;font-weight:600;border-radius:9px;padding:6px 12px;cursor:pointer">확인</button>';
    var bs = bar.querySelectorAll('button');
    bs[0].onclick = function () { setOff(true); bar.remove(); };
    bs[1].onclick = function () { bar.remove(); };
    D.body.appendChild(bar);
  }
  }
  if (D.readyState === 'loading') D.addEventListener('DOMContentLoaded', start); else start();
})();
