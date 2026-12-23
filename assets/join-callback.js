// 로그인 콜백(/join/callback/, 시안 K03 처리 중, K04 실패).
// 카카오: ?code= 를 api Worker(/kakao/token)에서 id_token 으로 바꾸고 signInWithIdToken. state 는 가입 화면이 남긴 값과 같아야 한다.
// Google: ?code= 를 Supabase exchangeCodeForSession 으로 바꾼다(PKCE 검증값은 supabase-js 가 저장해 둔 것).
// 세션이 생기면 이 기기의 단어 기록을 계정 기록과 합친다. 코드가 주소창과 기록에 남지 않게 바로 지운다.
// 이 페이지는 광고, 통계 스크립트를 부르지 않는다(코드가 담긴 주소가 밖으로 나가지 않게).
(function () {
  "use strict";
  var A = window.dkhAuth;
  var NEXT_KEY = "dkh-next", OIDC_KEY = "dkh-oidc";
  var NEXT_TTL = 60 * 60 * 1000, OIDC_TTL = 10 * 60 * 1000, NEW_USER_WINDOW = 60 * 60 * 1000;

  var q = new URLSearchParams(location.search);
  var code = q.get("code"), state = q.get("state"), failed = q.get("error") || q.get("error_description");
  history.replaceState(null, "", location.pathname);

  var saved = null, oidc = null;
  try { saved = JSON.parse(localStorage.getItem(NEXT_KEY) || "null"); localStorage.removeItem(NEXT_KEY); } catch (e) {}
  if (!saved || !(Date.now() - saved.at < NEXT_TTL)) saved = { next: "/", mail: false, agreed: false };  // 동의 여부를 모르면 동의 화면을 거친다
  var next = A.safeNext(saved.next);
  try { oidc = JSON.parse(localStorage.getItem(OIDC_KEY) || "null"); localStorage.removeItem(OIDC_KEY); } catch (e) {}

  function $(id) { return document.getElementById(id); }
  // 행동 기록(퍼널 7단계, 가입 실패): 이 페이지는 통계 스크립트를 부르지 않으므로, 보내기 대기열(dkh-tq)에 적어 두면
  // 다음 페이지의 track.js 가 보낸다(assets/track.js 의 "이전에 못 보낸 줄"). 끈 기기에는 적지 않는다
  function tq(name, props) {
    try {
      var off = localStorage.getItem("dkh-track-off");
      if (off === "1" || (off === null && navigator.globalPrivacyControl === true) || !crypto.randomUUID) return;
      var q = JSON.parse(localStorage.getItem("dkh-tq") || "[]");
      q.push({ id: crypto.randomUUID(), at: Date.now(), name: name, visit: null, page: location.pathname, lang: null, day: null, props: props, flags: ["queued"] });
      localStorage.setItem("dkh-tq", JSON.stringify(q.slice(-200)));
    } catch (e) {}
  }
  function fail(text, kakaoDown, code) {
    tq("join_fail", { method: oidc && oidc.p, code: code || (kakaoDown ? "kakao_down" : "other") });
    $("spin").hidden = true; $("errIc").hidden = false;
    $("title").textContent = kakaoDown ? "카카오 로그인 연결이 잠깐 안 돼요" : "로그인하지 못했어요";
    $("status").textContent = text;
    // 다시 시도해도 가입 화면에서 고른 메일 받기와 언어, 수준이 그대로 남게 한다
    var rq = { next: next };
    var base = saved.agreed === false ? "/login/?" : "/join/?";  // 로그인 화면에서 왔으면 로그인 화면으로
    if (saved.mail === true) { rq.mail = "1"; rq.lang = saved.lang || "en"; rq.level = saved.level || "b"; }
    $("retryLink").href = base + new URLSearchParams(rq).toString();
    // 카카오 토큰 교환(api Worker)이 안 되면(하루 한도, 횟수 제한, 장애) Worker 를 거치지 않는 Google 로그인을 먼저 권한다(시안 K30)
    if (kakaoDown) {
      $("googleLink").href = $("retryLink").href; $("googleLink").hidden = false;
      $("retryLink").textContent = "카카오로 다시 시도"; $("retryLink").classList.add("line");
    }
    $("homeLink").href = next.replace(/#drill$/, "");
    $("retry").hidden = false;
  }
  function count() {
    try { var v = JSON.parse(localStorage.getItem(A.drillKey)); return v && v.items ? Object.keys(v.items).length : 0; } catch (e) { return 0; }
  }

  if (!A.ready) { fail("로그인은 아직 준비 중이에요."); return; }
  if (failed) { fail("동의 화면을 닫았거나 연결이 잠깐 끊겼어요. 이 기기의 기록은 그대로 남아 있어요.", false, /access_denied|cancel/i.test(failed) ? "cancel" : "other"); return; }
  if (!code) {
    A.isMember().then(function (m) { if (m) location.replace(next); else fail("로그인 정보가 없어요. 다시 해 주세요."); });
    return;
  }
  if (!oidc || !(Date.now() - oidc.at < OIDC_TTL) || (oidc.p !== "kakao" && oidc.p !== "google") ||
      (oidc.p === "kakao" && (typeof oidc.state !== "string" || oidc.state !== state || typeof oidc.nonce !== "string"))) {
    fail("로그인 시간이 지났거나 다른 브라우저에서 열렸어요. 가입 화면에서 다시 해 주세요.");
    return;
  }

  // 운영 화면 로그인(admin/admin.js): 사이트 세션을 만들지 않고 id_token 과 nonce 를 이 탭(sessionStorage)으로만 넘긴다.
  // 운영 화면이 메모리 세션으로 바꾸고 바로 지운다. 이 페이지는 외부 스크립트를 부르지 않는다
  if (oidc.admin === true) {
    if (oidc.p !== "kakao") { fail("운영자 로그인은 카카오만 돼요."); return; }
    fetch(A.api + "/kakao/token", { method: "POST", credentials: "omit", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ code: code }) })
      .then(function (r) { if (!r.ok) throw new Error("exchange " + r.status); return r.json(); })
      .then(function (t) {
        if (!t || typeof t.id_token !== "string") throw new Error("no id_token");
        sessionStorage.setItem("dkh-admin-tok", JSON.stringify({ t: t.id_token, n: oidc.nonce, at: Date.now() }));
        location.replace("/admin/");
      })
      .catch(function () { fail("운영자 로그인을 마치지 못했어요. 운영 화면에서 다시 해 주세요."); });
    return;
  }

  var needEmail = false, mailDone = false, mailRetry = false, needAgree = false, needMarketing = false;
  var n = count();
  if (n) $("status").textContent = "이 기기의 단어 기록 " + n + "개를 함께 옮기고 있어요.";

  function down() { var e = new Error("kakao unavailable"); e.kakaoDown = true; return e; }
  function signIn(c) {
    if (oidc.p === "google") return c.auth.exchangeCodeForSession(code);
    return fetch(A.api + "/kakao/token", {
      method: "POST", credentials: "omit", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ code: code })
    }).then(function (r) {
      if (r.status === 429 || r.status >= 500) throw down();
      if (!r.ok) throw new Error("exchange " + r.status);
      return r.json();
    }, function () { throw down(); })  // 한도를 넘으면 Cloudflare 오류 페이지라 CORS 로 막혀 연결 실패로 온다
      .then(function (t) {
        if (!t || typeof t.id_token !== "string") throw new Error("no id_token");
        return c.auth.signInWithIdToken({ provider: "kakao", token: t.id_token, nonce: oidc.nonce });
      });
  }

  A.client().then(function (c) {
    return signIn(c).then(function (r) {
      if (r.error || !r.data || !r.data.user) throw r.error || new Error("no session");
      var isNew = Date.now() - Date.parse(r.data.user.created_at) < NEW_USER_WINDOW;
      if (typeof gtag === "function") gtag("event", isNew ? "sign_up" : "login", { method: oidc.p });
      tq(isNew ? "signup" : "login", { method: oidc.p });
      var uid = r.data.user.id;
      // 위 메뉴의 마이페이지 동그라미가 쓰는 닉네임(첫 글자)을 이 기기에 둔다
      // 가입 화면에서 필수 동의를 했으면 서버에 남긴다(agree_terms, 0009). 동의 기록이 없는 계정은 동의 화면(K33)을 거친다
      var agree = saved.agreed === true ? c.rpc("agree_terms").then(function (a) {
        // 가입 화면에서 고른 광고성 정보(선택, 시안 K34)를 남긴다. 못 남기면 아래에서 한 번 더 묻는다
        if (!a.error) return c.rpc("set_marketing", { agree: saved.ad === true, src: "web", via: "signup", text_version: "m1" });
      }).then(function () {}, function () {}) : Promise.resolve();
      var nick = agree.then(function () {
        return c.from("profiles").select("nickname, email, agreed_at").eq("user_id", uid).maybeSingle();
      }).then(function (p) {
        if (p.error) throw p.error;
        if (!(p.data && p.data.agreed_at)) { needAgree = true; return; }
        // 광고성 정보를 아직 묻지 않은 기존 회원은 한 번 묻는다(시안 K35). 따로 읽어서, 실패해도(0012 전 등) 로그인 흐름은 그대로 간다
        var asked = c.from("profiles").select("marketing_asked_at").eq("user_id", uid).maybeSingle().then(function (m) {
          if (!m.error && m.data && !m.data.marketing_asked_at) needMarketing = true;
        }, function () {});
        try { localStorage.setItem("dkh-me", JSON.stringify({ n: (p.data && p.data.nickname) || "" })); } catch (e) {}
        // 가입 화면에서 메일 받기를 골랐으면 고른 언어, 수준과 함께 켠다(시안 K21).
        // 주소가 없으면(카카오) 주소 적는 화면(K17), 있으면(Google) 가입 완료 화면(K24)으로 보낸다.
        if (saved.mail === true) {
          if (!(p.data && p.data.email)) needEmail = true; else mailDone = true;
          return Promise.all([asked, c.from("profiles").update({
            mail_opt_in: true,
            mail_lang: ["en", "ja", "de"].indexOf(saved.lang) >= 0 ? saved.lang : "en",
            mail_level: saved.level === "a" ? "a" : "b"
          }).eq("user_id", uid).select("user_id").maybeSingle().then(function (u) {
            if (u.error || !u.data) throw u.error || new Error("profile not updated");
          })]);
        }
        return asked;
      }).catch(function () {
        if (saved.agreed !== true) needAgree = true;  // 동의 기록을 읽지 못했으면 로그인 화면에서 온 사람은 동의 화면에서 다시 확인한다
        // 메일 설정을 저장하지 못했으면 메일이 간다고 말하지 않고, 마이페이지가 고른 설정으로 한 번 더 켜게 한다(me.js)
        if (saved.mail === true) { needEmail = false; mailDone = false; mailRetry = true; }
      });
      return Promise.all([A.logEvent(isNew ? "signup" : "login"), A.sync().catch(function () { return null; }), nick]);
    });
  }).then(function () {
    $("title").textContent = "로그인했어요";
    $("status").textContent = "이어서 공부하러 가요.";
    var nq = "?" + new URLSearchParams({ next: next }).toString();
    var mq = "?" + new URLSearchParams({ mail: "1", lang: saved.lang || "en", level: saved.level || "b" }).toString();
    if (needAgree) { location.replace("/join/agree/" + nq); return; }
    if (needMarketing && !needEmail && !mailDone && !mailRetry) { location.replace("/join/marketing/" + nq); return; }
    location.replace(mailRetry ? "/me/" + mq + "#mailcard" : needEmail ? "/join/email/" + nq : mailDone ? "/join/done/" + nq : next);
  }).catch(function (e) {
    if (e && e.kakaoDown) fail("로그인 서버에 요청이 몰렸거나 연결이 끊겼어요. Google로 로그인하거나 잠시 뒤에 다시 해 주세요. 이 기기의 기록과 고른 메일 설정은 그대로 남아 있어요.", true);
    else fail("로그인을 마치지 못했어요. 이 기기의 기록은 그대로 남아 있어요.", false, e && /^exchange/.test(e.message || "") ? "exchange" : e && e.name === "TypeError" ? "network" : "other");
  });
})();
