// 지문 페이지 오픈채팅 홍보 팝업(시안 design/openchat-popup O01). 첫 화면(landing/src/lib/openchat.ts)과 같은 규칙, 같은 저장 키라
// 한쪽에서 닫거나 들어가면 다른 쪽에서도 안 뜬다. 규칙을 바꾸면 두 파일을 같이 고친다(tests/openchat.test.mjs 가 둘을 맞춰 본다).
(function () {
  var URL_ = "https://open.kakao.com/o/gQGcsVYi", KEY = "dkh-openchat", WEEK = 7 * 864e5;
  var END = "";  // 홍보를 끝낼 날(이 날 0시 KST부터 안 뜬다). 빈 값이면 끝없이

  function shouldShow(saved, now, end) {
    end = end === undefined ? END : end;
    if (end && now >= new Date(end + "T00:00:00+09:00").getTime()) return false;
    for (var i = 0; i < saved.length; i++) {
      var v = saved[i];
      if (!v) continue;
      if (v === "joined") return false;
      var until = Number(v);
      if (isFinite(until) && until > now && until - now <= WEEK) return false;  // 7일보다 먼 값은 시계 오류로 보고 무시
    }
    return true;
  }
  window.dkhOpenChat = { shouldShow: shouldShow, WEEK: WEEK };

  function readSaved() {
    var ls = null, ck = null;
    try { ls = localStorage.getItem(KEY); } catch (e) {}
    try { var m = document.cookie.match(new RegExp("(?:^|; )" + KEY + "=([^;]*)")); ck = m ? decodeURIComponent(m[1]) : null; } catch (e) {}
    return [ls, ck];
  }
  function save(v, sec) {
    try { localStorage.setItem(KEY, v); } catch (e) {}
    try { document.cookie = KEY + "=" + encodeURIComponent(v) + "; max-age=" + sec + "; path=/; SameSite=Lax"; } catch (e) {}
  }
  function ev(name, p) { try { if (window.gtag) window.gtag("event", name, p || {}); } catch (e) {} }

  if (!document.body || !shouldShow(readSaved(), Date.now())) return;

  var css = ".oc-dim{position:fixed;inset:0;z-index:1000;background:rgba(17,24,39,.55);display:flex;align-items:center;justify-content:center;padding:24px;animation:oc-in .2s ease-out}"
    + ".oc-card{position:relative;width:100%;max-width:360px;background:#fff;border-radius:20px;padding:28px 22px 16px;text-align:center;box-shadow:0 12px 40px rgba(17,24,39,.22);font-family:inherit}"
    + ".oc-x{position:absolute;top:12px;right:12px;width:36px;height:36px;border:0;border-radius:50%;background:#f5f5f5;color:#666;display:flex;align-items:center;justify-content:center;cursor:pointer;padding:0}"
    + ".oc-x svg{width:16px;height:16px}.oc-duck{display:block;width:96px;height:auto;margin:0 auto 10px}"
    + ".oc-k{margin:0;font-size:13px;font-weight:700;color:#2a52d4}"
    + ".oc-t{margin:6px 0 10px;font-size:22px;font-weight:800;line-height:1.35;letter-spacing:-.02em;color:#191f28}"
    + ".oc-d{margin:0 0 22px;font-size:15px;line-height:1.6;color:#666}"
    + ".oc-go{display:flex;align-items:center;justify-content:center;gap:8px;height:54px;border-radius:12px;background:#fee500;color:#191919;font-size:16px;font-weight:700;text-decoration:none}"
    + ".oc-go svg{width:22px;height:22px}"
    + ".oc-later{display:block;width:100%;margin:0;padding:12px 0 4px;border:0;background:none;font:inherit;font-size:13px;color:#666;cursor:pointer}"
    + ".oc-go:focus-visible,.oc-x:focus-visible,.oc-later:focus-visible{outline:2px solid #2a52d4;outline-offset:2px}"
    + "@keyframes oc-in{from{opacity:0}}@media (prefers-reduced-motion:reduce){.oc-dim{animation:none}}";
  var st = document.createElement("style");
  st.textContent = css;
  document.head.appendChild(st);

  var dim = document.createElement("div");
  dim.className = "oc-dim";
  dim.innerHTML = '<div class="oc-card" role="dialog" aria-modal="true" aria-labelledby="oc-t">'
    + '<button type="button" class="oc-x" aria-label="닫기"><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3 3l10 10M13 3L3 13" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg></button>'
    + '<img class="oc-duck" src="/assets/brand/duck-lying-512.png" alt="" width="96" height="96">'
    + '<p class="oc-k">새 소식</p><h2 class="oc-t" id="oc-t">독해한입 오픈채팅방이<br>열렸어요</h2>'
    + '<p class="oc-d">오늘 지문 이야기, 해석 질문,<br>공부 기록을 같이 나눠요.<br>닉네임으로 편하게 들어오세요.</p>'
    + '<a class="oc-go" href="' + URL_ + '" target="_blank" rel="noopener noreferrer"><svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M12 3C6.5 3 2 6.6 2 11c0 2.8 1.9 5.3 4.7 6.7l-1 3.6c-.1.3.3.6.6.4l4.3-2.8c.5.1.9.1 1.4.1 5.5 0 10-3.6 10-8S17.5 3 12 3z"/></svg>카카오톡 오픈채팅 들어가기</a>'
    + '<button type="button" class="oc-later">일주일 동안 보지 않기</button></div>';
  document.body.appendChild(dim);

  function remove() {
    if (!dim.parentNode) return;
    dim.parentNode.removeChild(dim);
    document.removeEventListener("keydown", onKey);
    window.removeEventListener("storage", onStorage);
  }
  function close(how) { save(String(Date.now() + WEEK), WEEK / 1000); remove(); ev("openchat_close", { how: how }); }
  function onKey(e) { if (e.key === "Escape") close("esc"); }
  function onStorage(e) { if (e.key === KEY && !shouldShow(readSaved(), Date.now())) remove(); }  // 다른 탭에서 닫으면 이 탭도

  dim.addEventListener("click", function (e) { if (e.target === dim) close("outside"); });
  dim.querySelector(".oc-x").addEventListener("click", function () { close("x"); });
  dim.querySelector(".oc-later").addEventListener("click", function () { close("week"); });
  dim.querySelector(".oc-go").addEventListener("click", function () { save("joined", 400 * 86400); remove(); ev("openchat_join"); });
  document.addEventListener("keydown", onKey);
  window.addEventListener("storage", onStorage);
  dim.querySelector(".oc-go").focus();
})();
