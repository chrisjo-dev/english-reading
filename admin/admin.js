// 독해한입 운영 화면(계획 docs/funnel-analytics-plan.md 11절, 목업 design/admin A01~A11).
// 운영 화면 전용 카카오 로그인(탭 세션, 아래 kakaoLogin) 뒤 운영자(admins)인지 dkh_is_admin() 으로 보고, 숫자는 admin_* 함수(0013_funnel_track.sql)로만 읽는다.
// 운영자 기기에는 dkh-op=1 을 남겨 사이트 기록에서 뺀다(flags.op).
(function () {
  'use strict';
  var A = window.dkhAuth, root = document.getElementById('root'), sb = null;
  var NAV = [['A01', '웹 퍼널'], ['A02', '앱 퍼널'], ['A03', '지문별'], ['A04', '가입 안'], ['A05', '날짜별과 재방문'], ['A06', '누른 곳'],
    ['A07', '메일'], ['A08', '문제 있는 곳'], ['A09', '한 사람의 여정'], ['A10', '실시간'], ['A11', '알림과 바뀐 시점']];
  var GROUPS = { A01: '흐름', A05: '추이', A08: '문제와 사람', A10: '운영' };
  var WEB = ['들어옴', '지문 펼침', '지문 읽음', '학습함', '가입 권유 봄', '가입 시작', '가입 완료'];
  var APP = ['첫 실행', '첫 화면에서 고름', '첫 지문 열기', '첫 지문 읽음', '학습함'];
  var SRC = { search: '검색', ad: '광고', mail: '메일', social: 'SNS', direct: '직접', app: '앱' };
  var FROM = { gate_entry: '단어 잠금: 들어갈 때', gate_pick: '단어 잠금: 문제 고르기', gate_result: '단어 잠금: 결과 화면', gnb_login: '위 메뉴 로그인',
    subscribe_card: '구독 카드', me: '내 정보(비로그인)', app_welcome: '앱 첫 화면', app_sheet: '앱 로그인 시트' };
  var S = { days: 7, surface: '', src: '', lang: '', level: '' };
  var timer = 0, liveT = 0, last = {};

  function esc(v) { return String(v == null ? '' : v).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function num(n) { return n == null ? '' : Number(n).toLocaleString('ko-KR'); }
  function pct(a, b) { return b ? Math.round(100 * a / b) : 0; }
  function range() { var to = new Date(), from = new Date(); if (S.days === 1) from.setHours(0, 0, 0, 0); else from.setTime(to.getTime() - S.days * 864e5); return { p_from: from.toISOString(), p_to: to.toISOString() }; }
  // 화면마다 실제로 쓰는 필터만 보이고 보낸다. 웹 퍼널은 웹만 세니 화면 필터가 없고, 앱 퍼널은 앱 안에서만 고른다
  var ALL = ['days', 'src', 'surface', 'lang', 'level'];
  var FILTERS = { A01: ['days', 'src', 'lang', 'level'], A02: ['days', 'surface', 'lang', 'level'], A03: ALL, A04: ALL, A05: ALL, A06: ['days'], A07: ['days'], A08: ['days'] };
  var cur = 'A01';
  function filt() {
    var f = {};
    (FILTERS[cur] || []).forEach(function (k) { if (k !== 'days' && S[k]) f[k] = S[k]; });
    if (cur === 'A02' && f.surface !== 'ios' && f.surface !== 'android') delete f.surface;
    return f;
  }
  function rpc(name, args) { return sb.rpc(name, args).then(function (r) { if (r.error) throw r.error; return r.data; }); }
  function sec(s) { if (s == null) return '-'; s = Math.round(s); return s < 60 ? s + '초' : Math.floor(s / 60) + '분 ' + (s % 60) + '초'; }
  function kst(t) { var d = new Date(t); return (d.getMonth() + 1) + '/' + d.getDate() + ' ' + String(d.getHours()).padStart(2, '0') + ':' + String(d.getMinutes()).padStart(2, '0'); }

  // 화면 조각(목업 gen_boards.py 와 같은 모양)
  var CSV = {}, csvN = 0;
  function table(head, rows, numFrom, sel) {
    if (!rows.length) return '<p class="empty">아직 기록이 없어요</p>';
    var th = head.map(function (h, i) { return '<th class="' + (i >= numFrom ? 'n' : '') + '">' + esc(h) + '</th>'; }).join('');
    var tr = rows.map(function (r, j) {
      return '<tr class="' + (sel === j ? 'sel' : '') + '">' + r.map(function (c, i) { return '<td class="' + (i >= numFrom ? 'n' : '') + '">' + (c && c.html != null ? c.html : esc(c)) + '</td>'; }).join('') + '</tr>';
    }).join('');
    return '<table><thead><tr>' + th + '</tr></thead><tbody>' + tr + '</tbody></table>';
  }
  function panel(title, sub, inner, csv) {
    var id = '';
    if (csv) { id = 'c' + (++csvN); CSV[id] = csv; }
    return '<div class="panel"><h2>' + esc(title) + (csv ? '<button class="csv" data-csv="' + id + '" type="button">CSV 받기</button>' : '') + '</h2>'
      + (sub ? '<p class="sub">' + esc(sub) + '</p>' : '') + inner + '</div>';
  }
  function H(s) { return { html: s }; }
  function kpi(label, n, diff, cls) { return '<div class="panel kpi"><div class="label">' + esc(label) + '</div><div class="num">' + esc(n) + '</div><div class="diff ' + (cls || 'note') + '">' + esc(diff || '') + '</div></div>'; }
  function csvOf(head, rows) {
    return [head].concat(rows.map(function (r) { return r.map(function (c) { return c && c.html != null ? c.html.replace(/<[^>]+>/g, '') : c; }); }))
      .map(function (r) { return r.map(function (c) { c = String(c == null ? '' : c); if (/^[=+\-@\t\r]/.test(c)) c = "'" + c; return /[",\n]/.test(c) ? '"' + c.replace(/"/g, '""') + '"' : c; }).join(','); }).join('\n');
  }
  function T(head, rows, numFrom, sel) { return { html: table(head, rows, numFrom, sel), csv: csvOf(head, rows) }; }
  function P(title, sub, t) { return panel(title, sub, t.html, t.csv); }

  function funnelSvg(steps, names, kind, w) {
    w = w || 1080;
    if (!steps.length || !steps[0].n) return '<p class="empty">아직 기록이 없어요</p>';
    var top = steps[0].n, worst = worstStep(steps), y = 4, out = [];
    names.forEach(function (name, i) {
      var s = steps[i] || { n: 0 }, bw = Math.max(6, Math.round(600 * s.n / top)), c = i === worst ? 'var(--coral)' : 'var(--blue)';
      out.push('<text x="0" y="' + (y + 20) + '" font-size="14" fill="var(--ink)" font-weight="600">' + (i + 1) + '. ' + esc(name) + '</text>'
        + '<rect x="200" y="' + y + '" width="600" height="30" rx="6" fill="var(--line-soft)"/><rect x="200" y="' + y + '" width="' + bw + '" height="30" rx="6" fill="' + c + '"/>'
        + '<text x="' + (210 + bw) + '" y="' + (y + 20) + '" font-size="14" font-weight="800" fill="var(--ink)">' + num(s.n) + '</text>');
      if (i) {
        var p = steps[i - 1] ? steps[i - 1].n : 0, cl = i === worst ? 'var(--coral)' : 'var(--sub)';
        // 가입 안 단계(A04)는 퍼널 단계 정의가 없어 떠난 사람 목록을 두지 않는다
        out.push((kind === 'join' ? '' : '<a href="#A09" data-drop="' + kind + ':' + i + '"><text x="840" y="' + (y + 20) + '" font-size="12" font-weight="600" fill="var(--blue)">떠난 사람 보기</text></a>')
          + '<text x="' + w + '" y="' + (y + 13) + '" font-size="13" text-anchor="end" fill="' + cl + '" font-weight="' + (i === worst ? 700 : 500) + '">' + pct(s.n, p) + '% 남음, ' + num(p - s.n) + '명 떠남</text>'
          + '<text x="' + w + '" y="' + (y + 29) + '" font-size="12" text-anchor="end" fill="var(--muted)">앞 단계에서 ' + sec(s.med_sec) + '</text>');
      }
      y += 52;
    });
    return '<svg viewBox="0 0 ' + w + ' ' + y + '" width="100%" role="img" aria-label="단계별 남은 사람">' + out.join('') + '</svg>';
  }
  // 좁은 칸(앱 퍼널, 가입 안)용 퍼널. 목업 gen_boards.py funnel_small 과 같은 모양(너비 560, 이름 위 막대 아래)
  function funnelSmall(steps, names, kind, surface) {
    if (!steps.length || !steps[0].n) return '<p class="empty">아직 기록이 없어요</p>';
    var top = steps[0].n, worst = worstStep(steps), y = 0, out = [];
    names.forEach(function (name, i) {
      var s = steps[i] || { n: 0 }, bw = Math.max(6, Math.round(560 * s.n / top)), bad = i === worst;
      out.push('<text x="0" y="' + (y + 16) + '" font-size="15" font-weight="700" fill="var(--ink)">' + (i + 1) + '. ' + esc(name) + ' <tspan font-weight="800">' + num(s.n) + '</tspan></text>');
      if (i) {
        var p = steps[i - 1] ? steps[i - 1].n : 0;
        var t = '<text x="560" y="' + (y + 16) + '" font-size="14" text-anchor="end" fill="' + (bad ? 'var(--coral)' : 'var(--sub)') + '" font-weight="' + (bad ? 800 : 500) + '">'
          + pct(s.n, p) + '% 남음, ' + num(p - s.n) + '명 떠남' + (s.med_sec != null ? ', ' + sec(s.med_sec) : '') + '</text>';
        // 앱 퍼널은 남음 글자를 누르면 그 단계에서 떠난 사람 목록(A09)으로 간다
        out.push(kind === 'join' ? t : '<a href="#A09" data-drop="' + kind + ':' + i + (surface ? ':' + surface : '') + '"><title>떠난 사람 보기</title>' + t + '</a>');
      }
      out.push('<rect x="0" y="' + (y + 26) + '" width="560" height="16" rx="5" fill="var(--line-soft)"/><rect x="0" y="' + (y + 26) + '" width="' + bw + '" height="16" rx="5" fill="' + (bad ? 'var(--coral)' : 'var(--blue)') + '"/>');
      y += 62;
    });
    return '<svg viewBox="0 0 560 ' + (y - 14) + '" width="100%" role="img" aria-label="단계별 남은 수">' + out.join('') + '</svg>';
  }
  function worstStep(steps) {
    var worst = -1, low = 2, lost = 0;
    for (var i = 1; i < steps.length; i++) {
      var p = steps[i - 1].n, r = p ? steps[i].n / p : 1;
      if (r < low || (r === low && p - steps[i].n > lost)) { low = r; worst = i; lost = p - steps[i].n; }
    }
    return worst;
  }
  function fill(steps, n) { var out = []; for (var i = 1; i <= n; i++) out.push(steps.filter(function (s) { return s.step === i; })[0] || { step: i, n: 0, med_sec: null }); return out; }
  function lead(steps, names, extra) {
    var w = worstStep(steps);
    if (w < 1) return '';
    var p = steps[w - 1].n;
    return '<div class="lead"><strong>가장 많이 떠나는 곳: ' + esc(names[w - 1]) + ' → ' + esc(names[w]) + '</strong><span>앞 단계 대비 ' + pct(steps[w].n, p) + '%만 남았어요(' + num(p - steps[w].n) + '명 떠남). ' + esc(extra || '') + '</span></div>';
  }

  // 화면마다
  var VIEW = {
    A01: function () {
      var r = range(), f = filt();
      return Promise.all([rpc('admin_funnel', { p_kind: 'web', p_from: r.p_from, p_to: r.p_to, p_f: f }),
        rpc('admin_funnel_by', { p_kind: 'web', p_dim: 'src', p_from: r.p_from, p_to: r.p_to, p_f: f }),
        rpc('admin_funnel_by', { p_kind: 'web', p_dim: 'campaign', p_from: r.p_from, p_to: r.p_to, p_f: f }),
        rpc('admin_funnel_by', { p_kind: 'web', p_dim: 'lang', p_from: r.p_from, p_to: r.p_to, p_f: f }),
        rpc('admin_funnel_by', { p_kind: 'web', p_dim: 'kind', p_from: r.p_from, p_to: r.p_to, p_f: f }),
        rpc('admin_funnel_by', { p_kind: 'web', p_dim: 'inapp', p_from: r.p_from, p_to: r.p_to, p_f: f })]).then(function (x) {
        var steps = fill(x[0], 7);
        function by(rows, label, map) { return T([label, '들어옴', '읽음', '가입'], rows.map(function (b) { return [map ? map[b.val] || b.val : b.val, num(b.entered), pct(b.read, b.entered) + '%', (Math.round(1000 * b.last / (b.entered || 1)) / 10) + '%']; }), 1); }
        return '<div class="live" id="live"><span class="dot"></span><strong>지금 들어와 있는 사람 <b>-</b>명</strong></div>' + lead(steps, WEB, '권유는 단어 잠금, 구독 카드, 내 정보에서 본 것만 셉니다(위 메뉴 로그인 단추는 뺌)')
          + P('단계별로 남은 사람', '같은 기기(회원은 묶인 기기)가 앞 단계를 한 뒤에 다음 단계를 해야 셉니다. 오른쪽 아래는 앞 단계에서 걸린 시간 중간값',
            { html: funnelSvg(steps, WEB, 'web'), csv: csvOf(['단계', '사람', '앞 단계에서 걸린 시간(초)'], steps.map(function (s, i) { return [WEB[i], s.n, s.med_sec]; })) })
          + '<div class="grid3">' + P('유입별', '들어온 사람 중 지문 읽음, 가입 완료 비율', by(x[1], '유입', SRC))
          + P('캠페인별', 'utm_campaign', by(x[2], '캠페인')) + P('언어별', '', by(x[3], '언어')) + '</div>'
          + '<div class="grid2e">' + P('기기 종류별', '', by(x[4], '기기')) + P('앱 안 브라우저별', '', by(x[5], '브라우저')) + '</div>';
      });
    },
    A02: function () {
      var r = range(), f = filt();
      // 플랫폼을 고르지 않았으면 iOS, 안드로이드 퍼널도 따로 받아, 안드로이드 기록이 있으면 둘을 나란히 보인다
      function plat(s) { var g = {}; for (var k in f) g[k] = f[k]; g.surface = s; return rpc('admin_funnel', { p_kind: 'app', p_from: r.p_from, p_to: r.p_to, p_f: g }); }
      return Promise.all([rpc('admin_funnel', { p_kind: 'app', p_from: r.p_from, p_to: r.p_to, p_f: f }), rpc('admin_app_extra', { p_from: r.p_from, p_to: r.p_to, p_f: f }),
        rpc('admin_funnel_by', { p_kind: 'app', p_dim: 'app_ver', p_from: r.p_from, p_to: r.p_to, p_f: f }),
        rpc('admin_funnel_by', { p_kind: 'app', p_dim: 'surface', p_from: r.p_from, p_to: r.p_to, p_f: f }),
        f.surface ? null : plat('ios'), f.surface ? null : plat('android')]).then(function (x) {
        var steps = fill(x[0], 5), e = x[1] || {};
        var ios = x[4] && fill(x[4], 5), and = x[5] && fill(x[5], 5), split = !!(and && and[0].n);
        function fun(title, st, s) { return P(title, '설치 번호 기준. 다음 날 다시 옴은 날짜별과 재방문 화면에서 봅니다', { html: funnelSmall(st, APP, 'app', s), csv: csvOf(['단계', '설치', '걸린 시간(초)'], st.map(function (q, i) { return [APP[i], q.n, q.med_sec]; })) }); }
        var ch = (e.by_choice || []).map(function (c) { return [c.choice === 'join' ? '가입하고 시작' : c.choice === 'browse' ? '일단 둘러볼래요' : c.choice, num(c.n), pct(c.s3, c.n) + '%', pct(c.s4, c.n) + '%', pct(c.s5, c.n) + '%', (c.d1 || 0) + '%']; });
        var rb = (e.remind_back || []).map(function (c) { return [c.on ? '켬' : '안 켬', num(c.n), (c.d1 || 0) + '%', (c.d7 || 0) + '%']; });
        function by(rows, label) { return T([label, '첫 실행', '읽음', '학습함'], rows.map(function (b) { return [b.val === 'ios' ? H('<span class="tag ios">iOS</span>') : b.val === 'android' ? H('<span class="tag and">안드로이드</span>') : b.val, num(b.entered), pct(b.read, b.entered) + '%', pct(b.last, b.entered) + '%']; }), 1); }
        return lead(steps, APP, '알림 켬은 처음 홈에서 묻기 때문에 단계에서 빼고 옆에 따로 셉니다')
          + (split ? '<div class="grid2e">' + fun('iOS 단계별로 남은 설치', ios, 'ios') + fun('안드로이드 단계별로 남은 설치', and, 'android') + '</div><div class="grid2e">'
            : '<div class="grid2">' + fun((f.surface === 'ios' ? 'iOS ' : f.surface === 'android' ? '안드로이드 ' : '') + '단계별로 남은 설치', steps, f.surface || ''))
          + '<div style="' + (split ? 'display:contents' : 'display:flex;flex-direction:column;gap:16px') + '">' + kpi('알림 켠 비율', (e.remind_rate || 0) + '%', '첫 실행 ' + num(e.first) + '대 중 한 번이라도 켬')
          + P('첫 화면 선택별', '고른 쪽마다 다음 단계 비율과 다음 날 다시 옴', T(['선택', '설치', '지문 열기', '읽음', '학습', '다음 날'], ch, 1)) + '</div></div>'
          + '<div class="grid3">' + P('플랫폼별', '', by(x[3], '플랫폼')) + P('버전별', '', by(x[2], '버전'))
          + P('알림 켬과 재방문', '첫 실행 뒤 다음 날, 7일 안에 다시 연 비율', T(['알림', '설치', '다음 날', '7일 안'], rb, 1)) + '</div>';
      });
    },
    A03: function () {
      var r = range();
      return rpc('admin_passages', { p_from: r.p_from, p_to: r.p_to, p_f: filt() }).then(function (rows) {
        var t = T(['날짜', '언어', '수준', '펼침', '읽음', '듣기 끝', '빨리 떠남', '문제 정답률', '많이 누른 단어', '반응 좋음 / 아쉬움'], rows.map(function (p) {
          return [p.day, p.lang, p.level === 'a' ? '기초' : '중급', num(p.opened), p.done_pct + '%', p.listen_pct + '%',
            H('<span class="' + (p.quick_pct >= 30 ? 'bad' : '') + '">' + p.quick_pct + '%</span>'), p.quiz_pct == null ? '-' : p.quiz_pct + '%', p.words || '-', p.up + ' / ' + p.down];
        }), 3);
        return P('지문마다', '펼친 사람 기준 비율. 빨리 떠남은 30초 안에 스크롤 25% 못 가고 떠남. 단어는 발음 단추를 많이 누른 것', t)
          + '<div class="panel"><h2>한 지문의 떠난 위치</h2><p class="sub">날짜와 언어를 고르면 떠날 때 스크롤 깊이 분포를 봅니다</p><div class="row">'
          + '<input class="field" id="dDay" placeholder="2026-12-20" size="11"><select class="pick" id="dLang"><option>en</option><option>ja</option><option>de</option></select>'
          + '<button class="pick" id="dGo" type="button">보기</button></div><div id="dOut"></div></div>';
      });
    },
    A04: function () {
      var r = range();
      return rpc('admin_join', { p_from: r.p_from, p_to: r.p_to, p_f: filt() }).then(function (j) {
        var bf = j.by_from || [], best = bf.filter(function (b) { return b.from !== 'gnb_login'; }).sort(function (a, b) { return b.start_pct - a.start_pct; })[0];
        var st = j.steps || [0, 0, 0, 0], c = j.consent || {};
        var steps = st.map(function (n, i) { return { step: i + 1, n: n }; });
        return (best ? '<div class="lead"><strong>' + esc(FROM[best.from] || best.from) + '에서 본 사람이 가장 많이 가입을 시작해요</strong><span>노출 대비 가입 시작 ' + best.start_pct + '%</span></div>' : '')
          + '<div class="grid2">' + P('권유를 본 곳별', 'join_prompt_shown 의 from. 위 메뉴 로그인은 단계 계산에서 빼고 여기만 보입니다',
            T(['본 곳', '본 사람', '가입 시작', '가입 완료'], bf.map(function (b) { return [FROM[b.from] || b.from, num(b.n), b.start_pct + '%', b.done_pct + '%']; }), 1))
          + P('가입 안 단계', '웹 /join/ 기준', { html: funnelSmall(steps, ['가입 화면 열림', '필수 동의 둘 체크', '방법 누름', '계정 만들어짐'], 'join'), csv: csvOf(['단계', '사람'], st.map(function (n, i) { return [i + 1, n]; })) }) + '</div>'
          + '<div class="grid3">' + P('방법별', '', T(['방법', '누름', '완료', '실패'], (j.methods || []).map(function (m) { return [m.method, num(m.n), num(m.done), H('<span class="' + (m.fail ? 'bad' : '') + '">' + num(m.fail) + '</span>')]; }), 1))
          + P('실패 코드', 'join_fail code', T(['코드', '건', '최근'], (j.fails || []).map(function (x) { return [x.code, num(x.n), kst(x.last)]; }), 1))
          + P('동의와 메일', '', T(['항목', '값'], [['광고성 정보 동의', pct(c.ad_yes, c.ad_all) + '% (' + num(c.ad_yes) + '/' + num(c.ad_all) + ')'], ['가입자 중 메일 켬', pct(c.mail, c.signup) + '%'],
            ['메일 확인 전(직접 적은 주소)', num(c.pending)], ['메일 대기 명단', num(c.wait)]], 1)) + '</div>';
      });
    },
    A05: function () {
      var r = range();
      return Promise.all([rpc('admin_daily', { p_from: r.p_from, p_to: r.p_to, p_f: filt() }), rpc('admin_cohort', { p_app: false, p_weeks: 8 }), rpc('admin_cohort', { p_app: true, p_weeks: 8 }),
        rpc('admin_versions', { p_from: r.p_from, p_to: r.p_to }), rpc('admin_notes', { p_from: r.p_from, p_to: r.p_to })]).then(function (x) {
        var d = x[0], lastD = d[d.length - 1] || {}, sum = function (k) { return d.reduce(function (a, b) { return a + (b[k] || 0); }, 0); };
        function coh(rows, label) { return T([label, '사람', '다음 날', '7일 안', '30일 안'], rows.map(function (c) { return [c.week + ' 주', num(c.n), c.d1 == null ? H('<span class="note">아직</span>') : c.d1 + '%', c.d7 == null ? H('<span class="note">아직</span>') : c.d7 + '%', c.d30 == null ? H('<span class="note">아직</span>') : c.d30 + '%']; }), 1); }
        var max = Math.max.apply(null, d.map(function (x) { return x.devices; }).concat([1])), W = 980, n = Math.max(d.length - 1, 1);
        var pts = d.map(function (x, i) { return (30 + i * (W - 60) / n) + ',' + (190 - 160 * x.devices / max); }).join(' ');
        var lines = (x[4] || []).filter(function (t) { return t.kind !== 'alert'; }).map(function (t) {
          var i = d.length ? (new Date(t.at) - new Date(d[0].d)) / (new Date(d[d.length - 1].d) - new Date(d[0].d) || 1) : 0;
          if (i < 0 || i > 1) return '';
          var X = 30 + i * (W - 60);
          return '<line x1="' + X + '" y1="20" x2="' + X + '" y2="200" stroke="var(--amber)" stroke-dasharray="4 4"/><text x="' + (X + 6) + '" y="30" font-size="12" fill="var(--amber)" font-weight="700">' + esc(t.text.slice(0, 24)) + '</text>';
        }).join('');
        var chart = '<svg viewBox="0 0 ' + W + ' 220" width="100%"><polyline points="' + pts + '" fill="none" stroke="var(--blue)" stroke-width="3"/>' + lines
          + d.map(function (x, i) { return '<text x="' + (30 + i * (W - 60) / n) + '" y="215" font-size="11" text-anchor="middle" fill="var(--muted)">' + x.d.slice(5) + '</text>'; }).join('') + '</svg>';
        return '<div class="grid4">' + kpi('웹 방문 사람(기간 합)', num(sum('devices')), '오늘 ' + num(lastD.devices)) + kpi('지문 읽음 비율(오늘)', (lastD.read_pct || 0) + '%', '펼친 사람 중')
          + kpi('가입(기간 합)', num(sum('signups')), '오늘 ' + num(lastD.signups)) + kpi('앱 사용(기간 합)', num(sum('app_devices')), '오늘 ' + num(lastD.app_devices)) + '</div>'
          + P('하루 웹 방문 사람', '점선은 바뀐 시점(배포, 홍보). 알림과 바뀐 시점 화면에서 전후 7일을 견줘 봅니다',
            { html: d.length ? chart : '<p class="empty">아직 기록이 없어요</p>', csv: csvOf(['날짜', '웹 사람', '읽음 %', '가입', '앱 사람'], d.map(function (x) { return [x.d, x.devices, x.read_pct, x.signups, x.app_devices]; })) })
          + '<div class="grid3">' + P('웹 재방문', '처음 온 날을 0일로, 창이 다 안 지난 묶음은 아직', coh(x[1], '첫 방문 주')) + P('앱 재방문', '설치 번호 기준(app_days 로도 검산)', coh(x[2], '설치 주'))
          + P('앱 버전', '기간 안 앱 기기의 마지막 버전. 스토어 설치 수는 알림과 바뀐 시점 화면에 손으로 남깁니다', T(['플랫폼', '버전', '기기'], x[3].map(function (v) { return [v.surface, v.app_ver, num(v.n)]; }), 2)) + '</div>';
      });
    },
    A06: function () {
      var r = range();
      S.page = S.page || 'passage'; S.size = S.size || 'phone';
      return rpc('admin_clicks', { p_from: r.p_from, p_to: r.p_to, p_page: S.page, p_size: S.size }).then(function (c) {
        var pts = c.points || [], H0 = Math.max.apply(null, pts.map(function (p) { return p[1]; }).concat([900]));
        var heat = '<svg viewBox="0 0 400 ' + Math.min(H0, 6000) * 400 / (S.size === 'phone' ? 390 : S.size === 'tablet' ? 800 : 1280) + '" width="100%" style="max-width:300px;display:block;margin:auto;background:#fff;border:1px solid var(--line);border-radius:18px">'
          + pts.map(function (p) { var k = 400 / (S.size === 'phone' ? 390 : S.size === 'tablet' ? 800 : 1280); return '<circle cx="' + (p[0] * 400) + '" cy="' + (p[1] * k) + '" r="' + (p[2] ? 7 : 5) + '" fill="' + (p[2] ? 'none' : 'var(--coral)') + '" stroke="' + (p[2] ? 'var(--ink)' : 'none') + '" opacity="' + (p[2] ? 1 : .35) + '"/>'; }).join('') + '</svg>';
        return '<div class="top"><select class="pick" id="pPage">' + [['passage', '지문 페이지'], ['home', '첫 화면'], ['join', '가입'], ['me', '내 정보'], ['other', '그 밖']].map(function (o) { return '<option value="' + o[0] + '"' + (S.page === o[0] ? ' selected' : '') + '>페이지: ' + o[1] + '</option>'; }).join('') + '</select>'
          + '<select class="pick" id="pSize">' + [['phone', '휴대폰(768 미만)'], ['tablet', '태블릿'], ['desktop', '컴퓨터']].map(function (o) { return '<option value="' + o[0] + '"' + (S.size === o[0] ? ' selected' : '') + '>화면 크기: ' + o[1] + '</option>'; }).join('') + '</select>'
          + '<a class="link" href="https://clarity.microsoft.com/projects/view/zxhcu7qwnv/heatmaps" target="_blank" rel="noopener">녹화와 Clarity 열 지도 보기</a></div>'
          + '<div class="grid3">' + panel('열 지도', '누른 위치(문서 좌표, 최근 3000번). 검은 테두리는 헛누름', pts.length ? '<div class="scroll">' + heat + '</div>' : '<p class="empty">아직 기록이 없어요</p>')
          + P('많이 누른 요소', 'data-track 이름 기준', T(['요소', '누름', '누른 사람'], (c.top || []).map(function (x) { return [x.el, num(x.n), num(x.people)]; }), 1))
          + P('헛누름과 연타', '누를 수 없는 곳을 눌렀는데 1초 안에 아무 일도 없음', T(['어디', '종류', '건', '사람'], (c.dead || []).map(function (x) { return [x.el, x.kind === 'rage_click' ? '연타' : '헛누름', num(x.n), num(x.people)]; }), 2)) + '</div>';
      });
    },
    A07: function () {
      var r = range();
      return rpc('admin_mail', { p_from: r.p_from, p_to: r.p_to }).then(function (rows) {
        return P('캠페인별 메일 유입', '메일 링크(utm_campaign)로 들어온 사람과 그날 지문 읽음, 학습. 메일 주소와 기기는 잇지 않습니다. 발송, 열기, 누름 수는 Buttondown 화면에서 봅니다',
          T(['캠페인', '들어온 사람', '지문 읽음', '학습함'], rows.map(function (m) { return [m.campaign || '(없음)', num(m.visits), pct(m.read, m.visits) + '%', pct(m.learned, m.visits) + '%']; }), 1))
          + '<p class="note">Buttondown 열기, 누름 숫자 연결은 아직 없어요(계획 3절 C, API 와 추적 설정 확인 뒤).</p>';
      });
    },
    A08: function () {
      var r = range();
      return rpc('admin_problems', { p_from: r.p_from, p_to: r.p_to }).then(function (rows) {
        var KIND = { js_error: 'JS 오류', req_fail: '요청 실패', media_fail: '음성, 그림 실패', dead_click: '헛누름', rage_click: '연타', join_fail: '가입 실패' };
        var people = rows.filter(function (x) { return x.kind === 'js_error'; }).reduce(function (a, b) { return a + b.people; }, 0);
        return '<div class="grid4">' + kpi('JS 오류 겪은 사람', num(people)) + kpi('새 오류 묶음', num(rows.filter(function (x) { return x.is_new; }).length), '기간 안에 처음 봄', 'bad')
          + kpi('음성, 그림 실패', num(rows.filter(function (x) { return x.kind === 'media_fail'; }).reduce(function (a, b) { return a + b.n; }, 0)) + '건') + kpi('요청 실패', num(rows.filter(function (x) { return x.kind === 'req_fail'; }).reduce(function (a, b) { return a + b.n; }, 0)) + '건') + '</div>'
          + P('종류별 목록', '같은 종류, 메시지, 어디를 한 묶음으로. 직전 행동을 누르면 겪은 사람의 앞 5줄을 봅니다',
            T(['', '종류', '내용', '어디', '사람', '건', '처음 봄', ''], rows.map(function (x) {
              return [x.is_new ? H('<span class="tag new">새로</span>') : '', KIND[x.kind] || x.kind, H('<span class="wrap">' + esc(x.msg) + '</span>'), x.place, num(x.people), num(x.n), kst(x.first_seen),
                H('<button class="link" data-before="' + esc(x.kind) + '" data-msg="' + esc(x.msg) + '" type="button">직전 행동</button>')];
            }), 4)) + '<div id="before"></div>';
      });
    },
    A09: function () {
      var who = S.who || '';
      var head = '<div class="top"><input class="field" id="who" size="40" placeholder="기기 번호(32자리) 또는 회원 번호" value="' + esc(who) + '"><button class="pick" id="whoGo" type="button">보기</button>'
        + (S.drop ? '<span class="note">' + esc(S.drop.label) + '에서 떠난 사람 ' + S.drop.list.length + '명</span>' : '') + '</div>';
      var dropList = S.drop ? P('떠난 사람', '줄을 누르면 그 사람의 여정을 봅니다', T(['사람', '그 단계에 닿은 때', '마지막 기록', '마지막 때', '페이지'],
        S.drop.list.map(function (d) { return [H('<button class="link" data-who="' + esc(d.person) + '" type="button">' + esc(d.person.slice(0, 12)) + '</button>'), kst(d.reached_at), d.last_name, kst(d.last_at), d.last_page || '']; }), 9)) : '';
      if (!who) return Promise.resolve(head + dropList + '<p class="empty">퍼널의 떠난 사람 보기, 문제 목록, 아래 목록에서 사람을 고르거나 번호를 넣어 주세요</p>');
      return rpc('admin_journey', { p_who: who, p_limit: 500 }).then(function (rows) {
        var TAG = { web: '<span class="tag web">웹</span>', ios: '<span class="tag ios">iOS</span>', android: '<span class="tag and">안드로이드</span>' };
        var devs = {}; rows.forEach(function (x) { devs[x.device] = x.surface; });
        var t = T(['시각', '화면', '기기', '기록', '페이지', '내용'], rows.map(function (x) {
          var p = x.props || {}, detail = Object.keys(p).filter(function (k) { return k !== 'env' && k !== 'first'; }).map(function (k) { return k + '=' + (typeof p[k] === 'object' ? JSON.stringify(p[k]) : p[k]); }).join(', ');
          return [kst(x.at), H(TAG[x.surface] || x.surface), x.device.slice(0, 8), H(/signup|js_error|join_fail/.test(x.name) ? '<b>' + esc(x.name) + '</b>' : esc(x.name)), x.page || '', H('<span class="wrap">' + esc(detail.slice(0, 160)) + '</span>')];
        }), 9);
        return head + '<div class="grid2">' + P('시간 순서(최근 것부터)', '내 해석 글과 이메일은 모으지 않아 보이지 않습니다', { html: '<div class="scroll">' + t.html + '</div>', csv: t.csv })
          + '<div style="display:flex;flex-direction:column;gap:16px">' + panel('이 사람', '', table(['기기', '화면'], Object.keys(devs).map(function (d) { return [d, devs[d]]; }), 9))
          + panel('녹화', '웹 기기 번호로 Clarity 녹화 찾기(Clarity 맞춤 태그 device)', '<a class="link" href="https://clarity.microsoft.com/projects/view/zxhcu7qwnv/impressions" target="_blank" rel="noopener">Clarity 에서 녹화 보기</a>')
          + '</div></div>' + dropList;
      });
    },
    A10: function () {
      return rpc('admin_realtime', {}).then(function (x) {
        var m = x.minutes || [], mx = Math.max.apply(null, m.map(function (a) { return a.n; }).concat([1]));
        var bars = m.map(function (a, i) { var h = 140 * a.n / mx; return '<rect x="' + (10 + i * 32) + '" y="' + (150 - h) + '" width="22" height="' + h + '" rx="3" fill="var(--blue)"/>'; }).join('');
        var b = x.by_surface || {};
        return '<div class="grid4">' + kpi('지금(최근 5분) 들어와 있는 사람', num(x.now), '30초마다 새로 고침') + kpi('웹', num(b.web || 0)) + kpi('iOS', num(b.ios || 0)) + kpi('안드로이드', num(b.android || 0)) + '</div>'
          + panel('최근 30분 분당 사람', '', '<svg viewBox="0 0 980 160" width="100%">' + bars + '</svg>')
          + '<div class="grid2e">' + P('페이지별', '', T(['페이지', '사람'], (x.pages || []).map(function (p) { return [p.page, num(p.n)]; }), 1))
          + P('유입과 캠페인별', '', T(['유입', '캠페인', '사람'], (x.sources || []).map(function (p) { return [SRC[p.src] || p.src, p.campaign || '', num(p.n)]; }), 2)) + '</div>';
      });
    },
    A11: function () {
      var r = range(), from30 = new Date(Date.now() - 90 * 864e5).toISOString();
      return rpc('admin_notes', { p_from: from30, p_to: r.p_to }).then(function (rows) {
        var KIND = { deploy: '코드 배포', worker: 'Worker 배포', app: '앱 출시', promo: '홍보', alert: '알림', other: '기타' };
        var alerts = rows.filter(function (x) { return x.kind === 'alert'; }), notes = rows.filter(function (x) { return x.kind !== 'alert'; });
        return '<div class="grid2e">' + panel('알림 규칙', '매시 정각 Worker 가 판정해 Slack 으로 보냅니다. 같은 알림은 6시간에 한 번', table(['규칙', '기준'], [
          ['새 오류', '처음 본 오류를 한 시간에 3명 이상'], ['오류 급증', '오류 겪은 비율이 지난주 같은 시간의 2배(사람 20명 넘을 때)'],
          ['퍼널 급락', '한 단계 비율이 7일 평균보다 30% 넘게 떨어짐(그날 방문 100 이상, 매일 9시에 어제 판정)'],
          ['기록 끊김', '7~23시 한 시간 줄 수가 지난주 같은 시간의 70% 미만, 발행이 늦은 날 7시는 건너뜀']], 9))
          + P('최근 알림(90일)', '', T(['시각', '알림'], alerts.map(function (a) { return [kst(a.at), a.text]; }), 9)) + '</div>'
          + P('바뀐 시점(90일)', '코드 배포는 main push 중 tools/, assets/, worker/, join/, me/, privacy/ 가 바뀐 커밋만 자동으로 들어옵니다. 나머지는 아래에서 넣어요. 전후 7일을 누르면 웹 퍼널을 견줍니다',
            T(['시각', '종류', '내용', ''], notes.map(function (n) { return [kst(n.at), KIND[n.kind] || n.kind, n.text, H('<button class="link" data-cmp="' + esc(n.at) + '" type="button">전후 7일 비교</button>')]; }), 9))
          + '<div id="cmp"></div><div class="panel"><h2>바뀐 시점 넣기</h2><div class="row" style="margin-top:10px"><input class="field" id="nAt" type="datetime-local">'
          + '<select class="pick" id="nKind"><option value="worker">Worker 배포</option><option value="app">앱 출시</option><option value="promo">홍보</option><option value="other">기타</option></select>'
          + '<input class="field" id="nText" maxlength="300" size="40" placeholder="예: App Store 설치 이번 주 240(손 입력)"><button class="btn" id="nAdd" type="button">넣기</button></div></div>';
      });
    }
  };

  function shell(id) {
    var nav = NAV.map(function (n) { return (GROUPS[n[0]] ? '<div class="grp">' + GROUPS[n[0]] + '</div>' : '') + '<a href="#' + n[0] + '" class="' + (n[0] === id ? 'on' : '') + '">' + n[1] + '</a>'; }).join('');
    var title = NAV.filter(function (n) { return n[0] === id; })[0][1];
    function sel(k, opts) { return '<select class="pick" data-k="' + k + '">' + opts.map(function (o) { return '<option value="' + o[0] + '"' + (String(S[k]) === String(o[0]) ? ' selected' : '') + '>' + o[1] + '</option>'; }).join('') + '</select>'; }
    var OPT = { days: [[1, '기간: 오늘'], [7, '기간: 최근 7일'], [30, '기간: 최근 30일'], [90, '기간: 최근 90일']],
      src: [['', '유입: 전체'], ['search', '검색'], ['mail', '메일'], ['social', 'SNS'], ['ad', '광고'], ['direct', '직접']],
      surface: id === 'A02' ? [['', '화면: 앱 전체'], ['ios', 'iOS'], ['android', '안드로이드']] : [['', '화면: 전체'], ['web', '웹'], ['ios', 'iOS'], ['android', '안드로이드'], ['app', '앱 전체']],
      lang: [['', '언어: 전체'], ['en', '영어'], ['ja', '일본어'], ['de', '독일어']], level: [['', '수준: 전체'], ['a', '기초'], ['b', '중급']] };
    var picks = (FILTERS[id] || []).map(function (k) { return sel(k, OPT[k]); }).join('');
    root.innerHTML = '<div class="app"><nav class="side"><div class="brand"><img src="/admin/duck.png" alt=""><div>독해한입<small>운영 화면</small></div></div>' + nav
      + '<div class="who">운영자<br><button class="link" id="out" type="button">로그아웃</button></div></nav>'
      + '<main class="main"><div class="top"><h1>' + title + '</h1><span class="note">기기 기준(회원은 묶은 기기), 운영자와 시험과 봇 뺌</span>' + picks + '</div><div id="view" class="loading"></div></main></div>';
  }

  // 홈(A01) 위 실시간 줄: 최근 5분 들어와 있는 사람(admin_realtime). 30초마다 이 줄만 새로 고친다
  function live() {
    clearTimeout(liveT);
    if (!document.getElementById('live')) return;
    rpc('admin_realtime', {}).then(function (x) {
      var el = document.getElementById('live'), b = x.by_surface || {};
      if (el) el.innerHTML = '<span class="dot"></span><strong>지금 들어와 있는 사람 <b>' + num(x.now) + '</b>명</strong><span>웹 ' + num(b.web || 0) + ', iOS ' + num(b.ios || 0)
        + ', 안드로이드 ' + num(b.android || 0) + ' (최근 5분, 30초마다 새로 고침)</span><a href="#A10">실시간 보기</a>';
    }, function () {}).then(function () { if (document.getElementById('live')) liveT = setTimeout(live, 30000); });
  }

  function show() {
    var id = (location.hash.match(/^#(A\d\d)/) || [])[1] || 'A01';
    clearTimeout(timer);
    cur = id; shell(id); CSV = {}; csvN = 0;
    var v = document.getElementById('view');
    VIEW[id]().then(function (html) { v.innerHTML = html; v.classList.remove('loading'); last.id = id; live(); },
      function (e) { v.classList.remove('loading'); v.innerHTML = '<p class="empty">숫자를 불러오지 못했어요: ' + esc(e && (e.message || e.code)) + '</p>'; });
    if (id === 'A10') timer = setTimeout(function () { if (location.hash.indexOf('A10') === 1) show(); }, 30000);
  }

  root.addEventListener('change', function (e) {
    var k = e.target.getAttribute('data-k');
    if (k) { S[k] = k === 'days' ? Number(e.target.value) : e.target.value; show(); }
    if (e.target.id === 'pPage') { S.page = e.target.value; show(); }
    if (e.target.id === 'pSize') { S.size = e.target.value; show(); }
  });
  root.addEventListener('click', function (e) {
    var t = e.target.closest('[data-csv], [data-drop], [data-who], [data-before], [data-cmp], #whoGo, #nAdd, #dGo, #out');
    if (!t) return;
    if (t.dataset.csv) {
      var a = document.createElement('a');
      a.href = URL.createObjectURL(new Blob(['\ufeff' + CSV[t.dataset.csv]], { type: 'text/csv' }));
      a.download = 'dokhaehanip-' + (last.id || 'admin') + '-' + new Date().toISOString().slice(0, 10) + '.csv'; a.click();
    } else if (t.dataset.drop) {
      e.preventDefault();
      var p = t.dataset.drop.split(':'), r = range(), names = p[0] === 'web' ? WEB : APP, df = filt();
      if (p[2]) df.surface = p[2];  // 나란히 보인 플랫폼 퍼널에서 눌렀으면 그 플랫폼만
      rpc('admin_dropped', { p_kind: p[0], p_step: Number(p[1]), p_from: r.p_from, p_to: r.p_to, p_f: df }).then(function (list) {
        S.drop = { label: (p[2] === 'ios' ? 'iOS ' : p[2] === 'android' ? '안드로이드 ' : '') + names[Number(p[1]) - 1] + ' → ' + names[Number(p[1])], list: list }; S.who = '';
        if (location.hash === '#A09') show(); else location.hash = '#A09';
      });
    } else if (t.dataset.who) { S.who = t.dataset.who; show(); }
    else if (t.id === 'whoGo') { S.who = document.getElementById('who').value.trim(); show(); }
    else if (t.dataset.before) {
      var rr = range();
      rpc('admin_problem_before', { p_kind: t.dataset.before, p_msg: t.dataset.msg, p_from: rr.p_from, p_to: rr.p_to }).then(function (rows) {
        document.getElementById('before').innerHTML = panel('직전 행동', '같은 묶음을 겪은 기록마다 앞 5줄(30분 안). 1이 오류 자신', table(['사람', '때', '순서', '기록', '내용'],
          rows.map(function (x) { return [H('<button class="link" data-who="' + esc(x.person) + '" type="button">' + esc(x.person.slice(0, 10)) + '</button>'), kst(x.at), x.seq, x.name, x.detail || '']; }), 9));
      });
    } else if (t.dataset.cmp) {
      var at = new Date(t.dataset.cmp).getTime(), w = 7 * 864e5;
      Promise.all([rpc('admin_funnel', { p_kind: 'web', p_from: new Date(at - w).toISOString(), p_to: new Date(at).toISOString(), p_f: {} }),
        rpc('admin_funnel', { p_kind: 'web', p_from: new Date(at).toISOString(), p_to: new Date(at + w).toISOString(), p_f: {} })]).then(function (x) {
        var a = fill(x[0], 7), b = fill(x[1], 7);
        document.getElementById('cmp').innerHTML = panel('전후 7일 웹 퍼널', kst(at) + ' 앞뒤. 비율은 앞 단계 대비', table(['단계', '앞 7일', '비율', '뒤 7일', '비율'], WEB.map(function (n, i) {
          return [n, num(a[i].n), i ? pct(a[i].n, a[i - 1].n) + '%' : '', num(b[i].n), i ? H('<span class="' + (pct(b[i].n, b[i - 1].n) < pct(a[i].n, a[i - 1].n) ? 'bad' : 'good') + '">' + pct(b[i].n, b[i - 1].n) + '%</span>') : ''];
        }), 1));
      });
    } else if (t.id === 'nAdd') {
      var txt = document.getElementById('nText').value.trim(), when = document.getElementById('nAt').value;
      if (!txt) return;
      rpc('admin_note_add', { p_at: when ? new Date(when).toISOString() : null, p_kind: document.getElementById('nKind').value, p_text: txt }).then(show, function (er) { alert('넣지 못했어요: ' + (er.message || er)); });
    } else if (t.id === 'dGo') {
      var rd = range(), day = document.getElementById('dDay').value.trim(), lang = document.getElementById('dLang').value;
      rpc('admin_passage_depth', { p_lang: lang, p_day: day, p_from: new Date(Date.now() - 90 * 864e5).toISOString(), p_to: rd.p_to }).then(function (rows) {
        var tot = rows.reduce(function (a, b) { return a + b.n; }, 0);
        document.getElementById('dOut').innerHTML = table(['떠날 때 스크롤', '사람', '비율'], rows.map(function (x) { return [x.pct + '%', num(x.n), pct(x.n, tot) + '%']; }), 1);
      });
    } else if (t.id === 'out') { end().then(function () { location.reload(); }); }
  });

  function gate(title, text, btn) {
    root.innerHTML = '<div class="gate"><img src="/admin/duck.png" alt=""><h1>' + esc(title) + '</h1><p>' + esc(text) + '</p>' + (btn || '') + '</div>';
  }
  // 2단계 인증(인증 앱 6자리). 숫자 함수는 DB 가 aal2 토큰만 받는다(0015). 처음이면 등록, 다음부터는 코드만
  function mfa(r) { if (r.error) throw r.error; return r.data; }
  function codeForm(title, text, extra, onCode) {
    gate(title, text, (extra || '') + '<form id="mfa" class="mfa"><input id="mfa-code" inputmode="numeric" autocomplete="one-time-code" maxlength="6" pattern="[0-9]{6}" placeholder="6자리 코드" required><button class="btn">확인</button></form><p id="mfa-err" class="mfa-err"></p>');
    var f = document.getElementById('mfa'), err = document.getElementById('mfa-err'), inp = document.getElementById('mfa-code');
    inp.focus();
    return new Promise(function (done) {
      f.addEventListener('submit', function (e) {
        e.preventDefault(); err.textContent = '';
        onCode(inp.value.trim()).then(done, function (x) { err.textContent = '코드가 맞지 않아요. 새 코드로 다시 넣어 주세요.'; inp.value = ''; inp.focus(); void x; });
      });
    });
  }
  function verify(id, code) { return sb.auth.mfa.challengeAndVerify({ factorId: id, code: code }).then(mfa); }
  function twoStep() {
    return sb.auth.mfa.getAuthenticatorAssuranceLevel().then(mfa).then(function (l) {
      if (l.currentLevel === 'aal2') return;
      return sb.auth.mfa.listFactors().then(mfa).then(function (f) {
        var ok = (f.totp || []).filter(function (x) { return x.status === 'verified'; })[0];
        if (ok) return codeForm('2단계 인증', '인증 앱에 보이는 6자리 코드를 넣어 주세요.', '', function (c) { return verify(ok.id, c); });
        // 처음: 끝나지 않은 등록은 지우고 새로 등록한다
        var stale = (f.all || []).filter(function (x) { return x.status !== 'verified'; });
        return Promise.all(stale.map(function (x) { return sb.auth.mfa.unenroll({ factorId: x.id }); }))
          .then(function () { return sb.auth.mfa.enroll({ factorType: 'totp', friendlyName: '독해한입 운영' }).then(mfa); })
          .then(function (e) {
            var qr = '<img class="mfa-qr" alt="인증 앱 등록 QR" src="' + esc(e.totp.qr_code) + '"><p class="mfa-key">직접 넣을 때: <code>' + esc(e.totp.secret) + '</code></p>';
            return codeForm('2단계 인증 등록', '인증 앱(Google Authenticator 등)으로 QR 을 찍고, 앱에 보이는 6자리 코드를 넣어 주세요.', qr, function (c) { return verify(e.id, c); });
          });
      });
    });
  }

  // 운영자 로그인: 사이트 로그인(dkh-auth)과 따로, 이 탭에만 있는 세션을 쓴다(auth.js memClient).
  // 카카오 인가 뒤 콜백(join-callback.js)이 id_token 을 이 탭 sessionStorage 로만 넘긴다. 세션도 이 탭 sessionStorage 에 둔다(auth.js memClient)
  function hex(b) { return Array.prototype.map.call(new Uint8Array(b), function (x) { return ('0' + x.toString(16)).slice(-2); }).join(''); }
  function rand() { var b = new Uint8Array(32); crypto.getRandomValues(b); return hex(b); }
  function kakaoLogin() {
    var state = rand(), nonce = rand();
    crypto.subtle.digest('SHA-256', new TextEncoder().encode(nonce)).then(function (h) {
      localStorage.setItem('dkh-oidc', JSON.stringify({ p: 'kakao', state: state, nonce: nonce, at: Date.now(), admin: true }));
      location.href = 'https://kauth.kakao.com/oauth/authorize?' + new URLSearchParams({ client_id: A.kakaoClientId, redirect_uri: location.origin + '/join/callback/',
        response_type: 'code', scope: 'openid profile_nickname', state: state, nonce: hex(h) }).toString();
    });
  }
  function takeToken() {
    var v = null;
    try { v = JSON.parse(sessionStorage.getItem('dkh-admin-tok') || 'null'); sessionStorage.removeItem('dkh-admin-tok'); } catch (e) {}
    return v && typeof v.t === 'string' && typeof v.n === 'string' && Date.now() - v.at < 5 * 60 * 1000 ? v : null;
  }
  // 이 세션만 끝낸다(scope local). 사이트와 앱 로그인은 그대로 둔다
  function end() { return sb ? sb.auth.signOut({ scope: 'local' }).then(function () {}, function () {}) : Promise.resolve(); }
  document.addEventListener('click', function (e) { if (e.target && e.target.id === 'kakaoIn') kakaoLogin(); });

  if (!A || !A.ready || !A.memClient) { gate('준비 중', '로그인 설정을 읽지 못했어요.'); return; }
  var tok = takeToken();
  A.memClient().then(function (c) {
    sb = c;
    // 카카오에서 막 돌아왔으면 새 세션, 아니면 이 탭에 남은 세션(새로고침)을 쓴다
    return tok ? c.auth.signInWithIdToken({ provider: 'kakao', token: tok.t, nonce: tok.n }) : c.auth.getSession();
  }).then(function (r) {
    if (r.error) throw r.error;
    if (!(r.data && r.data.session)) { gate('운영자 로그인', '운영자 카카오 계정으로 로그인해 주세요. 이 화면의 로그인은 사이트 로그인과 따로이고, 이 탭을 닫으면 끝나요.', '<button class="btn" id="kakaoIn" type="button">카카오로 로그인</button>'); return; }
    return rpc('dkh_is_admin', {}).then(function (ok) {
      if (!ok) { end(); gate('운영자만 볼 수 있어요', '이 계정은 운영자 목록에 없어요.'); return; }
      try { localStorage.setItem('dkh-op', '1'); } catch (e) {}  // 운영자 기기의 사이트 기록은 숫자에서 뺀다
      return twoStep().then(function () { addEventListener('hashchange', show); show(); });
    });
  }).catch(function (e) { gate('불러오지 못했어요', String((e && e.message) || e), '<button class="btn" id="kakaoIn" type="button">다시 로그인</button>'); });
})();
