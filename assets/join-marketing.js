// 광고성 정보 한 번 묻기(/join/marketing/, 시안 design/kakao-login K35, 2026-12-21 사용자 결정: 기존 회원은 로그인 때 한 번 묻기).
// 콜백이 아직 묻지 않은 계정(profiles.marketing_asked_at 없음)을 이리로 보낸다. 고르면 set_marketing(0012)으로 남기고 돌아갈 곳으로.
(function () {
  "use strict";
  var A = window.dkhAuth;
  function $(id) { return document.getElementById(id); }
  var next = A.safeNext(new URLSearchParams(location.search).get("next") || "/");
  var c = null;
  function day(t) { var d = new Date(t); return d.getFullYear() + "." + (d.getMonth() + 1) + "." + d.getDate(); }
  function say(t, err) { var m = $("msg"); m.textContent = t; m.classList.toggle("err", !!err); m.hidden = !t; }
  if (!A.ready) return;
  A.client().then(function (client) { c = client; return c.auth.getSession(); }).then(function (r) {
    if (!(r && r.data && r.data.session)) location.replace(next);
  }).catch(function () { location.replace(next); });
  function pick(on, b) {
    if (!c) return;
    b.disabled = true;
    try { if (window.dkhT) window.dkhT("join_marketing", { consent: on ? "yes" : "no" }); } catch (e) {}
    c.rpc("set_marketing", { agree: on, src: "web", via: "ask", text_version: "m1" }).then(function (r) {
      if (r.error) throw r.error;
      if (!on) { location.replace(next); return; }
      // 동의 처리 결과(날짜와 결과)를 알린 뒤 돌아간다(정보통신망법 제50조)
      say("광고성 정보 수신 동의(" + day(r.data) + ")");
      setTimeout(function () { location.replace(next); }, 1800);
    }).catch(function () { b.disabled = false; say("저장하지 못했어요. 잠시 뒤에 다시 해 주세요.", true); });
  }
  $("mkYes").addEventListener("click", function () { pick(true, $("mkYes")); });
  $("mkNo").addEventListener("click", function () { pick(false, $("mkNo")); });
})();
