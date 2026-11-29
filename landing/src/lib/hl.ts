// 기기 언어로 해설 언어 고르기(tools/hls.py auto_script 와 같은 조건, 시안 design/hl-en).
// 첫 화면은 고른 값이 영어이거나, 기기 언어 목록에 한국어가 없으면 가장 최근 영어 해설 페이지(latest.json 의 hl.en)로 넘긴다.
// 검색 로봇은 넘기지 않는다. 정규식은 tools/hls.py BOT_RE 와 같게 둔다(tests/test_hl.py 가 확인).
export const BOT_RE = "bot|crawl|spider|slurp|yeti|daum|inspectiontool|lighthouse|headless|preview";
export const HL_AUTO_JS =
  "try{(function(){var p=localStorage.getItem('hl'),L=(navigator.languages||[navigator.language||'']).join(',').toLowerCase();" +
  `if(/${BOT_RE}/i.test(navigator.userAgent)||!(p==='en'||(!p&&!/(^|,)ko/.test(L))))return;` +
  "fetch('/latest.json',{cache:'no-store'}).then(function(r){return r.json()}).then(function(d){if(d.hl&&d.hl.en)location.replace(d.hl.en)}).catch(function(){});})()}catch(e){}";
