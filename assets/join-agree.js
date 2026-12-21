// 가입 동의(/join/agree/, 시안 design/kakao-login K33). 서버에 동의 기록(profiles.agreed_at)이 없는 계정을 콜백과 마이페이지가 이리로 보낸다.
// 동의하면 agree_terms 로 서버에 남기고 돌아갈 곳으로, 동의하지 않으면 방금 만든 계정을 지우고(delete_my_account) 로그아웃한다.
(function () {
  "use strict";
  var A = window.dkhAuth;
  function $(id) { return document.getElementById(id); }
  var next = A.safeNext(new URLSearchParams(location.search).get("next") || "/");
  var age = $("agreeAge"), priv = $("agreePriv"), ad = $("agreeAd"), all = $("agreeAll"), c = null;
  // 모두 동의: 필수 두 개와 광고성 정보(선택)를 한 번에
  var boxes = [age, priv, ad];
  all.addEventListener("change", function () { boxes.forEach(function (x) { if (x.checked !== all.checked) { x.checked = all.checked; x.dispatchEvent(new Event("change")); } }); });
  boxes.forEach(function (x) { x.addEventListener("change", function () { all.checked = boxes.every(function (y) { return y.checked; }); }); });
  function say(t, err) { var m = $("msg"); m.textContent = t; m.classList.toggle("err", !!err); m.hidden = !t; }
  function both() { return age.checked && priv.checked; }
  [age, priv].forEach(function (x) { x.addEventListener("change", function () { if (both()) { document.querySelector(".agree").classList.remove("need"); $("needMsg").hidden = true; } }); });
  if (!A.ready) return;
  A.client().then(function (client) { c = client; return c.auth.getSession(); }).then(function (r) {
    if (!(r && r.data && r.data.session)) location.replace("/login/?" + new URLSearchParams({ next: next }).toString());
  }).catch(function () { say("서버에 연결하지 못했어요. 잠시 뒤에 다시 열어 주세요.", true); });
  $("agreeGo").addEventListener("click", function () {
    if (!both()) { document.querySelector(".agree").classList.add("need"); $("needMsg").hidden = false; return; }
    if (!c) return;
    $("agreeGo").disabled = true;
    c.rpc("agree_terms").then(function (r) {
      if (r.error) throw r.error;
      // 광고성 정보(선택, 0012)는 가입을 막지 않는다. 못 남기면 다음 로그인 때 한 번 묻는다
      return c.rpc("set_marketing", { agree: ad.checked, src: "web", via: "signup", text_version: "m1" }).then(function () {}, function () {});
    }).then(function () {
      location.replace(next);
    }).catch(function () { $("agreeGo").disabled = false; say("동의를 저장하지 못했어요. 잠시 뒤에 다시 해 주세요.", true); });
  });
  $("agreeNo").addEventListener("click", function () {
    if (!c) return;
    $("agreeNo").disabled = true;
    c.rpc("delete_my_account").then(function (r) {
      if (r.error) throw r.error;
      try { localStorage.removeItem("dkh-me"); } catch (e) {}
      return c.auth.signOut({ scope: "local" });
    }).then(function () { location.replace(next.replace(/#drill$/, "")); },
      function () { $("agreeNo").disabled = false; say("계정을 지우지 못했어요. 잠시 뒤에 다시 해 주세요.", true); });
  });
})();
