"""모든 페이지가 같이 쓰는 위 메뉴(GNB). 승인 시안 A(design/gnb-mobile G01, G02, G03, 2026-11-03).

- 휴대폰: 화면 위에 붙은 흰 바. 왼쪽 오리+독해한입(→ /), 오른쪽 언어 칩 "<언어> ▾"와 "메일로 받기".
  언어 칩을 누르면 아래 시트가 열린다(언어 3개, 언어별 지난 지문, 그 언어 이번 주 단어 복습). 햄버거 버튼은 없다.
- PC(768px 이상): 언어 세그먼트 탭 + "지난 지문" + "메일로 받기". 칩과 시트는 쓰지 않는다.
- 언어 링크는 처음에 언어 첫 화면(/<언어>/)을 가리키고, 스크립트가 /latest.json 을 읽어 그 언어 오늘 지문으로 바꾼다.
  지난 페이지를 매일 다시 만들지 않아도 "오늘 지문"이 맞게 된다.

랜딩(landing/, Next.js)은 같은 CSS(landing/src/app/gnb.css, 테스트가 이 파일의 CSS 와 같은지 본다)와 같은 마크업을 React 로 그린다.
"""
import datetime as dt
import html
import json
import re
from pathlib import Path

import langs

ROOT = Path(__file__).resolve().parent.parent

# 색은 페이지마다 CSS 변수가 달라 직접 쓴다. 파랑만 --gnb-blue 로 바꿀 수 있게 둔다(랜딩은 자기 강조색).
CSS = """.gnb { position: sticky; top: 0; z-index: 40; background: #fff; border-bottom: 1px solid #e5e8eb; font-family: Pretendard, -apple-system, BlinkMacSystemFont, "Apple SD Gothic Neo", "Noto Sans KR", sans-serif; letter-spacing: -0.01em; line-height: normal; }
.gnb a, .gnb button { color: inherit; text-decoration: none; -webkit-tap-highlight-color: transparent; }
.gnb button { font: inherit; background: none; border: 0; padding: 0; margin: 0; cursor: pointer; }
.gnb svg, .gnb-sheet svg, .gnb-menu svg { width: 16px; height: 16px; flex: none; fill: none; stroke: currentColor; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; }
.gnb-in { display: flex; align-items: center; gap: 4px; height: 56px; padding: 0 12px 0 16px; }
.gnb-brand { display: flex; align-items: center; gap: 6px; height: 44px; margin-right: auto; flex: none; font-size: 17px; font-weight: 800; letter-spacing: -0.035em; color: #191f28; white-space: nowrap; }
.gnb-brand img { display: block; height: 26px; width: auto; }
/* 누르는 영역(44px)과 보이는 모양(36px)을 나눈다 */
.gnb-tap { display: inline-flex; align-items: center; justify-content: center; min-height: 44px; min-width: 44px; flex: none; }
.gnb-chip .gnb-pill { display: inline-flex; align-items: center; gap: 2px; height: 36px; padding: 0 8px 0 12px; border-radius: 999px; background: #f2f4f6; font-size: 14px; font-weight: 700; color: #191f28; white-space: nowrap; }
.gnb-chip .gnb-pill svg { color: #6b7684; }
.gnb-chip[aria-expanded="true"] .gnb-pill { background: #eff3fd; color: var(--gnb-blue, #2a52d4); }
.gnb-mail .gnb-pill { display: inline-flex; align-items: center; height: 36px; padding: 0 14px; border-radius: 10px; background: var(--gnb-blue, #2a52d4); color: #fff; font-size: 14px; font-weight: 700; white-space: nowrap; }
.gnb-mail:hover .gnb-pill { filter: brightness(.92); }
.gnb-seg, .gnb-past { display: none; }
/* 로그인과 마이페이지(시안 design/kakao-login K15): 휴대폰은 동그라미만, 로그인 뒤 첫 글자와 연속 학습일 배지 */
.gnb-me { position: relative; }
.gnb-me .gnb-pill { display: inline-flex; align-items: center; justify-content: center; gap: 6px; width: 36px; height: 36px; border-radius: 999px; background: #f2f4f6; color: #191f28; font-size: 14px; font-weight: 700; white-space: nowrap; }
.gnb-me .gm-ic svg { width: 20px; height: 20px; color: #4e5968; display: block; }
.gnb-me .gm-t { display: none; }
.gnb-me .gm-av { display: none; align-items: center; justify-content: center; width: 32px; height: 32px; border-radius: 50%; background: var(--gnb-blue, #2a52d4); color: #fff; font-size: 14px; font-weight: 800; }
.gnb-me.in .gnb-pill { background: none; }
.gnb-me.in .gm-ic { display: none; }
.gnb-me.in .gm-av { display: inline-flex; }
.gnb-me .gm-b { position: absolute; right: -2px; bottom: 2px; display: inline-flex; align-items: center; height: 18px; padding: 0 5px; border-radius: 999px; background: #fff; border: 1px solid #e5e8eb; font-size: 11px; font-weight: 800; color: #d12c38; box-shadow: 0 1px 3px rgba(16,24,40,.12); }
.gnb-me .gm-b[hidden] { display: none; }
.gnb a:focus-visible, .gnb button:focus-visible, .gnb-sheet a:focus-visible { outline: 2px solid var(--gnb-blue, #2a52d4); outline-offset: 2px; border-radius: 10px; }
@media (max-width: 350px) { .gnb-brand span { display: none; } }
@media (min-width: 768px) {
  .gnb-in { max-width: 760px; margin: 0 auto; height: 64px; gap: 8px; box-sizing: content-box; padding: 0 24px; }
  .gnb-brand { font-size: 18px; margin-right: 24px; }
  .gnb-brand img { height: 28px; }
  .gnb-chip { display: none; }
  /* 보이는 칸은 36px, 누르는 칸은 바 높이 44px 전체. 켜진 칸의 흰 알약은 ::before 로 그린다 */
  .gnb-seg { display: flex; width: 260px; height: 44px; padding: 0 4px; gap: 2px; border-radius: 12px; background: #f2f4f6; box-sizing: border-box; }
  .gnb-seg a { position: relative; z-index: 0; flex: 1 1 0; min-width: 0; display: flex; align-items: center; justify-content: center; padding: 0 16px; font-size: 14px; font-weight: 600; color: #4e5968; white-space: nowrap; }
  .gnb-seg a:hover { color: #191f28; }
  .gnb-seg a.on { color: #191f28; font-weight: 700; }
  .gnb-seg a.on::before { content: ""; position: absolute; z-index: -1; inset: 4px 0; border-radius: 9px; background: #fff; box-shadow: 0 1px 3px rgba(16,24,40,.10); }
  .gnb-past { display: inline-flex; align-items: center; height: 44px; padding: 0 12px; margin-left: auto; border-radius: 10px; font-size: 15px; font-weight: 600; color: #4e5968; white-space: nowrap; }
  .gnb-past:hover { background: #f2f4f6; }
  .gnb-past.on { color: #191f28; font-weight: 700; }
  .gnb-me .gnb-pill { width: auto; padding: 0 12px 0 10px; }
  .gnb-me .gnb-pill:hover { background: #e9ecef; }
  .gnb-me .gm-ic svg { width: 18px; height: 18px; }
  .gnb-me .gm-t { display: inline; }
  .gnb-me.in .gnb-pill { background: #f2f4f6; padding: 0 12px 0 4px; }
  .gnb-me .gm-av { width: 28px; height: 28px; font-size: 13px; }
  .gnb-me .gm-b { position: static; border: 0; box-shadow: none; background: #ffeeee; }
}
/* 언어 시트(휴대폰) */
.gnb-scrim { position: fixed; inset: 0; z-index: 60; background: rgba(16,24,40,.40); }
.gnb-sheet { position: fixed; left: 0; right: 0; bottom: 0; z-index: 61; max-width: 560px; margin: 0 auto; box-sizing: border-box; background: #fff; border-radius: 24px 24px 0 0;
             padding: 8px 16px calc(12px + env(safe-area-inset-bottom)); box-shadow: 0 -8px 30px rgba(16,24,40,.12); color: #191f28;
             font-family: Pretendard, -apple-system, BlinkMacSystemFont, "Apple SD Gothic Neo", "Noto Sans KR", sans-serif; letter-spacing: -0.01em; line-height: normal; text-align: left; }
.gnb-scrim[hidden], .gnb-sheet[hidden] { display: none; }
/* 열 때 포커스는 시트 자체로 옮긴다(링크로 옮기면 iOS Safari가 파란 테두리를 그린다). 시트에는 테두리를 그리지 않는다 */
.gnb-sheet:focus { outline: none; }
html.gnb-lock, html.gnb-lock body { overflow: hidden; }
.gnb-sheet a { color: inherit; text-decoration: none; -webkit-tap-highlight-color: transparent; }
.gnb-sheet .gs-handle { width: 36px; height: 5px; border-radius: 3px; background: #e5e8eb; margin: 0 auto 14px; }
/* 세로 기준선 하나: 제목, 안내, 구분선, 배지 왼쪽이 모두 시트 안쪽 28px(16 + 12)에서 시작 */
.gnb-sheet .gs-title { font-size: 20px; font-weight: 800; letter-spacing: -0.03em; padding: 0 12px; margin: 0; line-height: 1.4; }
.gnb-sheet .gs-hint { font-size: 14px; color: #6b7684; margin: 4px 12px 12px; line-height: 1.5; }
/* 줄 전체가 링크: .gs-tx 가 배지+이름+설명을 덮는다. "지난 지문"만 따로 */
.gs-row { display: flex; align-items: stretch; min-height: 68px; padding-right: 8px; border-radius: 16px; box-sizing: border-box; }
.gs-row.on { background: #eff3fd; }
.gs-badge { flex: none; width: 40px; height: 40px; border-radius: 12px; display: grid; place-items: center; background: #f2f4f6; font-size: 13px; font-weight: 800; color: #4e5968; letter-spacing: 0.02em; }
.gs-row.on .gs-badge { background: #fff; color: var(--gnb-blue, #2a52d4); }
.gs-tx { flex: 1; min-width: 0; display: flex; align-items: center; gap: 12px; padding: 10px 0 10px 12px; border-radius: 16px; }
.gs-tt { flex: 1; min-width: 0; }
.gs-nm { display: flex; align-items: center; gap: 4px; font-size: 16px; font-weight: 700; }
.gs-row.on .gs-nm { color: var(--gnb-blue, #2a52d4); }
.gs-ds { display: block; font-size: 13px; color: #6b7684; margin-top: 2px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.gs-past { flex: none; align-self: center; display: inline-flex; align-items: center; gap: 2px; height: 44px; padding: 0 6px 0 12px; border-radius: 12px; font-size: 14px; font-weight: 600; color: #4e5968; white-space: nowrap; }
.gs-row.on .gs-past { color: var(--gnb-blue, #2a52d4); }
.gnb-sheet hr { border: 0; height: 1px; background: #e5e8eb; margin: 8px 12px; }
.gs-review { display: flex; align-items: center; gap: 12px; min-height: 60px; padding: 8px 8px 8px 12px; border-radius: 16px; }
.gs-review[hidden] { display: none; }
.gs-review .gs-badge { color: var(--gnb-blue, #2a52d4); background: #eff3fd; }
.gs-review .gs-badge svg { width: 20px; height: 20px; }
.gs-review > svg { width: 20px; height: 20px; color: #6b7684; }
/* 키보드 포커스 테두리는 줄 모양(둥근 16px) 안쪽에 그린다 */
.gnb-sheet .gs-tx:focus-visible, .gnb-sheet .gs-review:focus-visible { outline-offset: -2px; border-radius: 16px; }
/* 메뉴(☰, 시안 C design/gnb-mobile G13, G14): 로그인, 지난 지문, 단어 복습, 해설 언어, 안내 페이지. 언어 칩과 메일로 받기는 위 메뉴에 그대로 */
.gnb-burger .gnb-pill { display: grid; place-items: center; width: 36px; height: 36px; border-radius: 12px; color: #191f28; }
.gnb-burger .gnb-pill svg { width: 22px; height: 22px; }
.gnb-burger:hover .gnb-pill, .gnb-burger[aria-expanded="true"] .gnb-pill { background: #f2f4f6; }
.gnb-menu { position: fixed; top: 0; right: 0; bottom: 0; z-index: 61; width: min(320px, 86vw); box-sizing: border-box; display: flex; flex-direction: column; overflow-y: auto;
            background: #fff; box-shadow: -8px 0 30px rgba(16,24,40,.12); color: #191f28; padding-bottom: env(safe-area-inset-bottom);
            font-family: Pretendard, -apple-system, BlinkMacSystemFont, "Apple SD Gothic Neo", "Noto Sans KR", sans-serif; letter-spacing: -0.01em; line-height: normal; text-align: left; }
.gnb-menu[hidden] { display: none; }
.gnb-menu:focus { outline: none; }
.gnb-menu a { color: inherit; text-decoration: none; -webkit-tap-highlight-color: transparent; }
.gm-head { display: flex; align-items: center; justify-content: space-between; height: 56px; padding: 0 12px 0 20px; border-bottom: 1px solid #e5e8eb; flex: none; }
.gm-head p { margin: 0; font-size: 17px; font-weight: 800; }
.gm-x { display: grid; place-items: center; width: 44px; height: 44px; border: 0; background: none; color: #191f28; cursor: pointer; }
.gm-x svg { width: 22px; height: 22px; }
.gm-acct { margin: 16px 16px 4px; border-radius: 14px; background: #f7f8fa; overflow: hidden; }
.gnb-menu .gnb-me { display: flex; }
.gnb-menu .gnb-me .gnb-pill { width: 100%; height: auto; min-height: 64px; justify-content: flex-start; gap: 12px; padding: 0 14px; border-radius: 0; background: none; font-size: 15px; }
.gnb-menu .gnb-me .gm-ic { display: grid; place-items: center; width: 36px; height: 36px; border-radius: 50%; background: #eff3fd; }
.gnb-menu .gnb-me .gm-ic svg { color: var(--gnb-blue, #2a52d4); }
.gnb-menu .gnb-me .gm-t { display: block; }
.gnb-menu .gnb-me:not(.in) .gm-t::after { content: "단어 기록을 여러 기기에서 이어 봐요"; display: block; margin-top: 2px; font-size: 12.5px; font-weight: 500; color: #6b7684; }
.gnb-menu .gnb-me.in .gnb-pill { background: none; }
.gm-acct #gnb-mailset { padding-left: 64px; border-top: 1px solid #eceef1; }
.gnb-menu .gnb-me.in .gm-ic { display: none; }
.gnb-menu .gnb-me .gm-av { width: 36px; height: 36px; }
.gnb-menu .gnb-me .gm-b { position: static; margin-left: auto; height: 22px; padding: 0 8px; gap: 3px; border: 0; box-shadow: none; background: #ffeeee; font-size: 12px; }
.gnb-me .gm-b::before { content: ""; width: 12px; height: 12px; background: #d12c38; -webkit-mask: var(--gm-flame) center / contain no-repeat; mask: var(--gm-flame) center / contain no-repeat; }
.gnb-me { --gm-flame: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Cpath d='M12 2c1 3.5-1 5-2.5 6.8C8 10.6 7 12.4 7 14.5a5 5 0 0 0 10 0c0-2.6-1.4-4.5-2.6-5.9.2 1.6-.4 2.9-1.6 3.6.4-3.2-.1-6.6-.8-10.2z'/%3E%3C/svg%3E"); }
.gm-sec { margin: 14px 20px 4px; font-size: 12.5px; font-weight: 700; color: #6b7684; }
.gm-row { display: flex; align-items: center; justify-content: space-between; min-height: 48px; padding: 0 16px 0 20px; font-size: 15.5px; font-weight: 600; }
.gm-row svg { width: 18px; height: 18px; color: #b0b8c1; }
.gm-row .gm-n { margin-left: auto; margin-right: 6px; min-width: 22px; height: 22px; padding: 0 7px; box-sizing: border-box; border-radius: 999px; background: #d12c38; color: #fff; font-size: 12px; font-weight: 800; display: inline-grid; place-items: center; }
.gm-row[hidden] { display: none; }
.gm-row .gm-d { display: block; font-size: 12.5px; font-weight: 500; color: #6b7684; margin-top: 2px; }
.gm-row[aria-current="page"] { color: var(--gnb-blue, #2a52d4); }
.gnb-menu .gm-row > span { padding: 6px 0; }
.gnb-menu .gs-review { margin: 0 8px; }
/* 언어 고르기(시안 design/gnb-mobile G16, G18). 언어 이름은 그 언어로, 고른 값은 브라우저에 남긴다(localStorage hl) */
.gm-sec svg { display: inline-block; width: 16px; height: 16px; vertical-align: -3px; margin-right: 4px; }
.gm-lang { display: flex; gap: 8px; margin: 6px 16px 0; }
.gm-lang a { flex: 1; display: flex; align-items: center; justify-content: space-between; height: 48px; padding: 0 14px; border-radius: 12px; border: 1.5px solid #e2e6ea; font-size: 15px; font-weight: 700; color: #4e5968; }
.gm-lang a svg { display: none; width: 16px; height: 16px; }
.gm-lang a[aria-current="true"] { border-color: var(--gnb-blue, #2a52d4); background: #eff3fd; color: var(--gnb-blue, #2a52d4); }
.gm-lang a[aria-current="true"] svg { display: block; }
.gm-hl[hidden] { display: none; }
.gm-foot { margin-top: auto; display: flex; flex-wrap: wrap; padding: 6px 8px 20px; border-top: 1px solid #e5e8eb; font-size: 14px; color: #4e5968; }
.gm-foot a { display: inline-flex; align-items: center; min-height: 44px; padding: 0 12px; }
.gnb-mail[hidden] { display: none; }
/* 열고 닫기 움직임(시안 U01): 서랍은 오른쪽에서, 시트는 아래에서, 바깥은 서서히. 위치 이동은 transform 만 써서 화면이 밀리지 않는다 */
@keyframes gm-in { from { transform: translateX(100%); } }
@keyframes gs-in { from { transform: translateY(100%); } }
@keyframes gm-fade { from { opacity: 0; } }
.gnb-menu:not([hidden]) { animation: gm-in .22s cubic-bezier(.2,.8,.2,1); }
.gnb-sheet:not([hidden]) { animation: gs-in .24s cubic-bezier(.2,.8,.2,1); }
.gnb-scrim:not([hidden]) { animation: gm-fade .22s ease-out; }
/* 지문 페이지에서 읽어 내려가면 위 메뉴를 숨기고, 조금이라도 올리면 다시(시안 U03) */
header.gnb { transition: transform .25s ease; }
header.gnb.gnb-up { transform: translateY(-100%); }
@media (prefers-reduced-motion: reduce) {
  .gnb-menu:not([hidden]), .gnb-sheet:not([hidden]), .gnb-scrim:not([hidden]) { animation: none; }
  header.gnb { transition: none; }
}
/* PC(768px 이상): 화면 끝 서랍 대신 ☰ 바로 아래에 붙는 펼침 창(시안 U04). 위 메뉴 안쪽 폭(760px) 오른쪽 끝에 맞춘다 */
@media (min-width: 768px) {
  .gnb-menu { top: 70px; bottom: auto; right: max(16px, calc(50vw - 380px)); width: 320px; max-height: calc(100vh - 86px); border: 1px solid #e5e8eb; border-radius: 16px; box-shadow: 0 12px 40px rgba(16,24,40,.18); }
  .gnb-menu .gm-head { display: none; }
  .gnb-menu:not([hidden]) { animation: gm-fade .16s ease-out; }
  .gnb-scrim { background: transparent; }
  html.gnb-lock, html.gnb-lock body { overflow: visible; }
}
.gnb-menu .gm-row:focus-visible, .gnb-menu .gs-review:focus-visible, .gnb-menu .gnb-me:focus-visible { outline-offset: -2px; }
"""

# 지문 페이지에만 쓰는 것: 카드 안 "읽기 수준" 세그먼트, PC 첫 카드(글 왼쪽, 사진 오른쪽), PC 본문 폭.
DAY_CSS = """.lvl { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-top: 16px; padding-top: 14px; border-top: 1px solid #e5e8eb; }
.lvl .lb { font-size: 14px; font-weight: 600; color: var(--sub); white-space: nowrap; }
.lvl-seg { display: flex; flex: none; width: 152px; height: 44px; padding: 0 4px; gap: 2px; border-radius: 12px; background: var(--bg); box-sizing: border-box; }
.lvl-seg a { position: relative; z-index: 0; flex: 1 1 0; display: flex; align-items: center; justify-content: center; font-size: 14px; font-weight: 600; color: var(--muted); text-decoration: none; white-space: nowrap; }
html:not(.level-a) #to-level-b, html.level-a #to-level-a { color: var(--ink); font-weight: 700; }
html:not(.level-a) #to-level-b::before, html.level-a #to-level-a::before { content: ""; position: absolute; z-index: -1; inset: 4px 0; border-radius: 9px; background: #fff; box-shadow: 0 1px 3px rgba(16,24,40,.10); }
.top h1 { font-size: 24px; line-height: 1.36; letter-spacing: -0.035em; }
/* 오른쪽 위 76px 썸네일 자리는 사진 배너가 있는 날에는 필요 없다 */
.top:has(> .hero) h1 { padding-right: 0; }
@media (min-width: 768px) {
  body > main { max-width: 784px; }
  main .pbar { max-width: 760px; }
  .top { padding: 28px 28px 24px; margin-top: 24px; }
  .top h1 { font-size: 28px; }
  .top:has(> .hero) { position: relative; padding-right: 308px; min-height: 300px; }
  .top > .hero { position: absolute; top: 0; right: 0; bottom: 0; width: 280px; margin: 0; aspect-ratio: auto; border-radius: 0 var(--card-r) var(--card-r) 0; }
}
"""

ICON_DOWN = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 9l6 6 6-6"/></svg>'
ICON_RIGHT = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 6l6 6-6 6"/></svg>'
ICON_CHECK = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>'
ICON_MENU = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16"/></svg>'
ICON_X = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>'
ICON_GLOBE = ('<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/>'
              '<path d="M3 12h18M12 3c2.5 2.6 3.8 5.6 3.8 9s-1.3 6.4-3.8 9c-2.5-2.6-3.8-5.6-3.8-9S9.5 5.6 12 3z"/></svg>')
# 메뉴 안 언어 고르기(시안 G16). 영어 페이지 메뉴(publish.hl_header)도 같은 마크업을 쓴다
LANG_PICK = ('  <div class="gm-hl" id="gnb-hl" hidden><p class="gm-sec">' + ICON_GLOBE + '화면 언어 (Language)</p><nav class="gm-lang" aria-label="Language">'
             '<a data-hl="ko" lang="ko" aria-current="true">한국어' + ICON_CHECK + '</a><a data-hl="en" lang="en">English' + ICON_CHECK + '</a></nav></div>\n')
# 메뉴 맨 아래 안내 페이지(publish.FOOTER_PAGES 와 같은 주소와 이름)
FOOT_LINKS = '<a href="/about/">소개</a><a href="/privacy/">개인정보처리방침</a><a href="/contact/">연락처</a>'
ICON_CARDS = '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3.5" y="6" width="13" height="15" rx="2.5"/><path d="M8 3h9.5A3 3 0 0 1 20.5 6v11"/></svg>'

# 언어가 정해지지 않은 페이지(랜딩)의 칩 문구
CHIP_ANY = "언어"


def public_langs(current=None):
    """메뉴에 보일 언어: 공개(noindex 아님) 언어와, 지금 보고 있는 언어(비공개여도)."""
    return [c for c in langs.LANGS if not langs.LANGS[c].get("noindex") or c == current]


def latest_review(lang):
    """그 언어의 가장 최근 주간 복습: (날짜, 단어 수). 없으면 None."""
    rdir = ROOT / lang / "review"
    days = sorted((p.name for p in rdir.iterdir() if p.is_dir() and (p / "index.html").exists()), reverse=True) if rdir.exists() else []
    if not days:
        return None
    end = dt.date.fromisoformat(days[0])
    n = 0
    for i in range(7):
        f = ROOT / "content" / lang / f"{(end - dt.timedelta(days=i)).isoformat()}.json"
        if f.exists():
            n += len(json.loads(f.read_text(encoding="utf-8")).get("words", []))
    return days[0], n


def review_desc(lang, words):
    return f"{langs.LANGS[lang]['name']} 단어 {words}개를 다시 봐요"


def header_html(lang=None, mail="#subscribe", on_archive=False):
    """위 메뉴 바와 언어 시트. lang=None 이면 언어가 정해지지 않은 페이지(랜딩)."""
    codes = public_langs(lang)
    chip = langs.LANGS[lang]["name"] if lang else CHIP_ANY
    chip_label = f"언어 고르기, 지금 {chip}" if lang else "언어 고르기"
    seg = "".join(
        f'<a href="/{c}/" data-today="{c}"' + (' class="on" aria-current="page"' if c == lang else "") + f'>{langs.LANGS[c]["name"]}</a>'
        for c in codes
    )
    past = (f'<a class="gnb-past{" on" if on_archive else ""}" href="/{lang}/archive/"' + (' aria-current="page"' if on_archive else "") + '>지난 지문</a>') if lang else ""
    rows = []
    for c in codes:
        L = langs.LANGS[c]
        on = c == lang
        rows.append(
            f'  <div class="gs-row{" on" if on else ""}">'
            f'<a class="gs-tx" href="/{c}/" data-today="{c}"' + (' aria-current="true"' if on else "") + '>'
            f'<span class="gs-badge" aria-hidden="true">{c.upper()}</span><span class="gs-tt">'
            f'<span class="gs-nm">{L["name"]}{ICON_CHECK if on else ""}</span>'
            f'<span class="gs-ds" data-ds="{c}" data-level="{html.escape(L["level"])}">{html.escape(L["level"])} {L["name"]} 읽기</span></span></a>'
            f'<a class="gs-past" href="/{c}/archive/" aria-label="{L["name"]} 지난 지문">지난 지문{ICON_RIGHT}</a></div>\n'
        )
    review = ""
    if lang:
        r = latest_review(lang)
        href, desc = (f"/{lang}/review/{r[0]}/", review_desc(lang, r[1])) if r else (f"/{lang}/archive/", "")
        # 이름은 '오늘 복습할 단어'와 헷갈리지 않게 '모아 보기'(시안 U02)
        review = (
            f'  <a class="gm-row" id="gnb-review" data-lang="{lang}" href="{href}"' + ("" if r else " hidden") + '>'
            f'<span>이번 주 단어 모아 보기<small class="gm-d" id="gnb-review-ds">{desc}</small></span>{ICON_RIGHT}</a>\n'
        )
    # 시트 제목은 본문 h1 보다 앞에 나오므로 heading 이 아닌 p 로 둔다(시트 이름은 aria-labelledby 로 읽힌다)
    return (
        "<!-- gnb -->\n"
        '<header class="gnb"><div class="gnb-in">'
        '<a class="gnb-brand" href="/"><img src="/assets/brand/duck-lying-64.png" alt="" width="40" height="26"><span>독해한입</span></a>'
        f'<nav class="gnb-seg" aria-label="언어">{seg}</nav>{past}'
        '<button class="gnb-tap gnb-chip" id="gnb-chip" type="button" aria-haspopup="dialog" aria-expanded="false" aria-controls="gnb-sheet"'
        f' aria-label="{chip_label}">'
        f'<span class="gnb-pill">{chip}{ICON_DOWN}</span></button>'
        f'<a class="gnb-tap gnb-mail" href="{mail}"><span class="gnb-pill">메일로 받기</span></a>'
        '<button class="gnb-tap gnb-burger" id="gnb-burger" type="button" aria-haspopup="dialog" aria-expanded="false" aria-controls="gnb-menu"'
        f' aria-label="메뉴"><span class="gnb-pill">{ICON_MENU}</span></button>'
        "</div></header>\n"
        '<div class="gnb-scrim" id="gnb-scrim" hidden></div>\n'
        '<div class="gnb-sheet" id="gnb-sheet" role="dialog" aria-modal="true" aria-labelledby="gnb-sheet-h" tabindex="-1" hidden>\n'
        '  <div class="gs-handle"></div>\n'
        '  <p class="gs-title" id="gnb-sheet-h">어떤 언어를 읽을까요?</p>\n'
        '  <p class="gs-hint">언어를 누르면 그 언어의 오늘 지문으로 가요</p>\n'
        + "".join(rows) +
        "</div>\n"
        '<div class="gnb-menu" id="gnb-menu" role="dialog" aria-modal="true" aria-labelledby="gnb-menu-h" tabindex="-1" hidden>\n'
        f'  <div class="gm-head"><p id="gnb-menu-h">메뉴</p><button class="gm-x" id="gnb-menu-x" type="button" aria-label="메뉴 닫기">{ICON_X}</button></div>\n'
        '  <div class="gm-acct">' + ME_HTML + "\n"
        # 시안 G21, G22: 로그인 뒤 아침 메일 설정, 학습 묶음(오늘 지문, 오늘 복습할 단어, 이번 주 단어 복습, 지난 지문, 내 해석 노트)
        f'  <a class="gm-row" id="gnb-mailset" href="/me/#mailcard" hidden><span>아침 메일 설정<small class="gm-d" id="gnb-mailset-d"></small></span>{ICON_RIGHT}</a></div>\n'
        '  <p class="gm-sec">학습</p>\n'
        + (f'  <a class="gm-row" data-today="{lang}" href="/{lang}/"><span>오늘 지문<small class="gm-d" data-ds-today="{lang}">'
           f'{langs.LANGS[lang]["name"]}</small></span>{ICON_RIGHT}</a>\n' if lang else "")
        + f'  <a class="gm-row" id="gnb-due" href="/me/" hidden><span>오늘 복습할 단어</span><b class="gm-n" id="gnb-due-n"></b>{ICON_RIGHT}</a>\n'
        + (review + f'  <a class="gm-row" href="/{lang}/archive/">지난 지문{ICON_RIGHT}</a>\n' if lang else "")
        + f'  <a class="gm-row" href="/me/notes/">내 해석 노트{ICON_RIGHT}</a>\n' +
        # 언어: 영어로 볼 곳(같은 날 영어 페이지, 없으면 가장 최근 영어 페이지)이 있을 때 SCRIPT 가 보인다(tools/hls.py)
        LANG_PICK +
        f'  <p class="gm-foot">{FOOT_LINKS}</p>\n'
        "</div>\n"
        "<!-- /gnb -->\n"
    )


# 로그인 버튼. 로그인 상태(dkh-auth), 닉네임(dkh-me), 공부한 날(drill:v1 의 days)은 브라우저 저장값으로 SCRIPT 가 그린다
ME_HTML = ('<a class="gnb-tap gnb-me" id="gnb-me" href="/login/" aria-label="로그인"><span class="gnb-pill">'
           '<span class="gm-ic"><svg viewBox="0 0 24 24"><circle cx="12" cy="8" r="4"/><path d="M4 21c1.5-4 4.5-6 8-6s6.5 2 8 6"/></svg></span><span class="gm-av"></span><span class="gm-t">로그인</span>'
           '<span class="gm-b" hidden></span></span></a>')


# 시트 열고 닫기(바깥 누르기, ESC, 포커스 가두기와 되돌리기)와 /latest.json 으로 오늘 지문 링크 맞추기
SCRIPT = r"""<script id="gnb-js">(function(){
  var me=document.getElementById('gnb-me');
  if(me){try{
    var on=localStorage.getItem('dkh-auth')!==null,info=JSON.parse(localStorage.getItem('dkh-me')||'null')||{};
    if(on){
      var nick=String(info.n||''),days=(JSON.parse(localStorage.getItem('drill:v1')||'null')||{}).days||[],set={},n=0,d=new Date();
      days.forEach(function(x){set[x]=1;});
      function k(t){return t.getFullYear()+'-'+('0'+(t.getMonth()+1)).slice(-2)+'-'+('0'+t.getDate()).slice(-2);}
      if(!set[k(d)])d.setDate(d.getDate()-1);
      while(set[k(d)]){n++;d.setDate(d.getDate()-1);}
      me.href='/me/';me.classList.add('in');me.setAttribute('aria-label','마이페이지'+(n?', 연속 '+n+'일':''));
      me.querySelector('.gm-av').textContent=nick?nick.charAt(0):'나';
      me.querySelector('.gm-t').textContent='마이페이지';
      var b=me.querySelector('.gm-b');if(n){b.textContent=n+'일';b.hidden=false;}
      // 메일을 이미 받는 중이면 위 메뉴의 메일로 받기를 뺀다(설정은 메뉴 계정 칸 안, 시안 U02)
      if(info.mo===true)[].forEach.call(document.querySelectorAll('.gnb-mail'),function(a){a.hidden=true;});
      var ms=document.getElementById('gnb-mailset');if(ms){ms.hidden=false;
        // 설명은 마이페이지가 이 기기에 남긴 메일 설정(dkh-me 의 ml, mo)으로. 모르면 비워 둔다
        var md=document.getElementById('gnb-mailset-d');if(md&&typeof info.mo==='boolean')md.textContent=info.mo?({en:'영어',ja:'일본어',de:'독일어'}[info.ml]||'영어')+', 매일 아침':'받지 않는 중';}
    }else if(/^\/[A-Za-z0-9._\/-]*$/.test(location.pathname)&&location.pathname.indexOf('/join/')!==0&&location.pathname.indexOf('/login/')!==0){
      me.href='/login/?next='+encodeURIComponent(location.pathname);
    }
  }catch(e){}}
  var chip=document.getElementById('gnb-chip'),sheet=document.getElementById('gnb-sheet'),scrim=document.getElementById('gnb-scrim');
  var burger=document.getElementById('gnb-burger'),menu=document.getElementById('gnb-menu');
  if(!chip||!sheet||!scrim)return;
  // 메일로 받기(시안 K28b): 아래 메일 칸으로 내리지 않고 바로 가입 화면으로. 이 지문의 언어와 수준을 채운다. 로그인했으면 마이페이지 메일 칸
  [].forEach.call(document.querySelectorAll('.gnb-mail'),function(a){a.addEventListener('click',function(e){try{
    var p=location.pathname,l=p.split('/')[1];
    if(p.indexOf('/me/')===0){var mc=document.getElementById('mailcard');if(mc){e.preventDefault();mc.scrollIntoView({behavior:'smooth',block:'start'});return;}}
    var q={mail:'1',lang:/^(en|ja|de)$/.test(l)?l:'en',level:document.documentElement.classList.contains('level-a')?'a':'b'};
    if(localStorage.getItem('dkh-auth')!==null){e.preventDefault();location.href='/me/?'+new URLSearchParams(q)+'#mailcard';return;}
    q.next=/^\/[A-Za-z0-9._\/-]*$/.test(p)&&p.indexOf('/join/')!==0&&p.length<=100?p:'/';q.from='gnb';
    e.preventDefault();location.href='/join/?'+new URLSearchParams(q);
  }catch(x){}});});
  var root=document.documentElement;
  // 시트가 열린 동안 iOS 상태 표시줄도 어둡게: 흰 바탕 위 rgba(16,24,40,.40) 합성색. 닫으면 원래대로(없었으면 지운다)
  var tm=null,tprev=null;
  function tint(on){
    if(on){tm=document.querySelector('meta[name="theme-color"]');tprev=tm?tm.getAttribute('content'):null;
      if(!tm){tm=document.createElement('meta');tm.name='theme-color';document.head.appendChild(tm);}
      tm.setAttribute('content','#9fa3a9');}
    else if(tm){if(tprev===null)tm.remove();else tm.setAttribute('content',tprev);tm=null;}
  }
  // 언어 시트(chip)와 메뉴(burger) 중 열린 하나: 바깥 누르기, ESC, 포커스 가두기와 되돌리기는 둘이 같다
  var cur=null,btn=null;
  function items(){return [].filter.call(cur.querySelectorAll('a[href],button'),function(a){return !a.hidden&&!a.closest('[hidden]');});}
  function key(e){
    if(e.key==='Escape'){e.preventDefault();close();return;}
    if(e.key!=='Tab')return;
    var f=items();if(!f.length)return;
    var a=f[0],z=f[f.length-1];
    if(document.activeElement===cur){e.preventDefault();(e.shiftKey?z:a).focus();}
    else if(e.shiftKey&&document.activeElement===a){e.preventDefault();z.focus();}
    else if(!e.shiftKey&&document.activeElement===z){e.preventDefault();a.focus();}
    else if(!cur.contains(document.activeElement)){e.preventDefault();a.focus();}
  }
  function open(b,panel){
    if(cur)shut();
    cur=panel;btn=b;
    panel.hidden=false;scrim.hidden=false;b.setAttribute('aria-expanded','true');root.classList.add('gnb-lock');
    tint(true);panel.focus();
    document.addEventListener('keydown',key);
    try{if(typeof gtag==='function')gtag('event',panel===sheet?'gnb_sheet_open':'gnb_menu_open',{lang:location.pathname.split('/')[1]||''});}catch(e){}
  }
  function shut(){
    cur.hidden=true;scrim.hidden=true;btn.setAttribute('aria-expanded','false');root.classList.remove('gnb-lock');tint(false);
    document.removeEventListener('keydown',key);
  }
  function close(){
    if(!cur)return;
    var b=btn;shut();cur=null;btn=null;b.focus();
  }
  chip.addEventListener('click',function(){cur===sheet?close():open(chip,sheet);});
  if(burger&&menu){
    burger.addEventListener('click',function(){cur===menu?close():open(burger,menu);});
    document.getElementById('gnb-menu-x').addEventListener('click',close);
  }
  // 언어(메뉴 안): 한국어는 지금 페이지, English 는 같은 날 영어 페이지(hreflang), 없으면 아래 latest.json 의 가장 최근 영어 페이지
  var hl=document.getElementById('gnb-hl'),hen=hl&&hl.querySelector('[data-hl="en"]'),he=document.querySelector('link[rel="alternate"][hreflang="en"]');
  if(hl){hl.querySelector('[data-hl="ko"]').href=location.pathname;if(he){hen.href=new URL(he.href).pathname;hl.hidden=false;}}
  // 고른 언어는 브라우저에 남긴다. 다음에 들어와도 기기 언어보다 이 값을 먼저 따른다(tools/hls.py auto_script)
  document.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('[data-hl]');if(a)try{localStorage.setItem('hl',a.getAttribute('data-hl'));}catch(x){}});
  scrim.addEventListener('click',close);
  // 지문 페이지: 내려 읽으면 위 메뉴를 숨기고 4px 이상 올리면 다시(시안 U03). 메뉴가 열렸거나 키보드 포커스가 위 메뉴에 있으면 숨기지 않는다(메뉴를 닫고 단추에 남은 포커스는 막지 않는다)
  var gh=document.querySelector('header.gnb');
  if(gh&&document.getElementById('passage')){var ly=scrollY;addEventListener('scroll',function(){var y=scrollY,dy=y-ly;if(Math.abs(dy)<4)return;
    gh.classList.toggle('gnb-up',dy>0&&y>80&&!cur&&!gh.querySelector(':focus-visible'));ly=y;},{passive:true});}
  addEventListener('pageshow',function(){if(cur){shut();cur=null;btn=null;}});
  if(!window.fetch)return;
  fetch('/latest.json',{cache:'no-store'}).then(function(r){return r.ok?r.json():null;}).then(function(d){
    if(!d||!d.langs)return;
    [].forEach.call(document.querySelectorAll('[data-today]'),function(a){var x=d.langs[a.getAttribute('data-today')];if(x&&x.latest)a.href='/'+a.getAttribute('data-today')+'/'+x.latest+'/';});
    [].forEach.call(sheet.querySelectorAll('[data-ds]'),function(s){var x=d.langs[s.getAttribute('data-ds')];
      if(x&&x.topic)s.textContent=s.getAttribute('data-level')+', 오늘은 '+String(x.topic).replace(/\{([^{}|]+)\|[^{}|]+\}/g,'$1');});
    if(hl&&hl.hidden&&d.hl&&d.hl.en){hen.href=d.hl.en;hl.hidden=false;}
    [].forEach.call(document.querySelectorAll('[data-ds-today]'),function(s){var c=s.getAttribute('data-ds-today'),x=d.langs[c];
      if(x&&x.topic)s.textContent=s.textContent.split(',')[0]+', 오늘은 '+String(x.topic).replace(/\{([^{}|]+)\|[^{}|]+\}/g,'$1');});
    // 오늘 복습할 단어: 이 기기 단어 기록(drill:v1)에서 오늘까지 복습할 것. 가장 많은 언어의 최신 지문 단어 카드로(마이페이지 me.js 와 같은 규칙)
    var dg=document.getElementById('gnb-due');
    if(dg)try{var db=JSON.parse(localStorage.getItem('drill:v1')||'null')||{},t=new Date(),ty=t.getFullYear()+'-'+('0'+(t.getMonth()+1)).slice(-2)+'-'+('0'+t.getDate()).slice(-2),dn={},dt=0;
      Object.keys(db.items||{}).forEach(function(k){var it=db.items[k];if(it.due&&it.due<=ty){dt++;dn[it.l]=(dn[it.l]||0)+1;}});
      var dl=Object.keys(dn).sort(function(a,b){return dn[b]-dn[a];})[0];
      if(dt&&dl&&d.langs[dl]&&d.langs[dl].latest){dg.href='/'+dl+'/'+d.langs[dl].latest+'/#drill';document.getElementById('gnb-due-n').textContent=dn[dl];dg.hidden=false;}
    }catch(x){}
    var rv=document.getElementById('gnb-review');
    if(rv){var x=d.langs[rv.getAttribute('data-lang')];
      if(x&&x.review&&x.review.day){rv.href='/'+rv.getAttribute('data-lang')+'/review/'+x.review.day+'/';
        document.getElementById('gnb-review-ds').textContent=x.review.desc||'';rv.hidden=false;}}
  }).catch(function(){});
})();</script>
"""

MARK_CSS = ("  /* gnb-a */\n", "  /* /gnb-a */\n")
MARK_DAY_CSS = ("  /* day-a */\n", "  /* /day-a */\n")


def css_block(day=False):
    """페이지 <style> 안에 넣는 블록. 첫 줄은 다른 패치들이 기준으로 쓰는 '  .gnb {' 로 시작한다(그 앞에 CSS 를 끼워 넣는다)."""
    body = "".join("  " + line + "\n" if line else "\n" for line in CSS.rstrip("\n").split("\n"))
    first, rest = body.split("\n", 1)
    out = first + "\n" + MARK_CSS[0] + rest + MARK_CSS[1]
    if day:
        out += MARK_DAY_CSS[0] + "".join("  " + line + "\n" for line in DAY_CSS.rstrip("\n").split("\n")) + MARK_DAY_CSS[1]
    return out


_BLOCK_RE = re.compile(r"  \.gnb \{[^\n]*\n  /\* gnb-a \*/\n.*?  /\* /gnb-a \*/\n(?:  /\* day-a \*/\n.*?  /\* /day-a \*/\n)?", re.S)
# 예전 위 메뉴 CSS: '.gnb {', '.gnb .brand ...', '.gnb nav ...' 줄과 좁은 화면 줄, 다른 언어 알약 줄
_LEGACY_RE = re.compile(r"^  (?:\.gnb[ {][^\n]*|/\* gnb-narrow \*/[^\n]*|a\.lang-go \{[^\n]*|\.lang-row[ {][^\n]*|\.level-link[ {][^\n]*)\n", re.M)


def apply_css(page, day=False):
    """새 블록으로 바꾼다. 예전 .gnb 줄은 지우고, 첫 줄이 있던 자리에 새 블록을 넣는다(여러 번 돌려도 같다)."""
    m = _BLOCK_RE.search(page)
    at = None
    if m:
        at = m.start()
        page = page[:m.start()] + page[m.end():]
    legacy = list(_LEGACY_RE.finditer(page))
    if legacy:
        first = legacy[0].start() if at is None else min(at, legacy[0].start())
        # 뒤에서부터 지워 앞 위치가 흔들리지 않게 한다. 지운 줄 중 first 앞의 것이 없으므로 first 는 그대로다
        for x in reversed(legacy):
            page = page[:x.start()] + page[x.end():]
        at = first
    if at is None:
        at = page.index("</style>")
    return page[:at] + css_block(day) + page[at:]


_HEADER_RE = re.compile(r"<!-- gnb -->\n.*?<!-- /gnb -->\n|[ \t]*<header class=\"gnb\">.*?</header>\n", re.S)


def apply_html(page, lang, mail="#subscribe", on_archive=False):
    """위 메뉴를 <main> 바로 앞(본문 밖, 화면 폭 전체)에 둔다. 예전 자리(main 안)의 메뉴는 지운다."""
    page = _HEADER_RE.sub("", page)
    return page.replace("<main>", header_html(lang, mail, on_archive) + "<main>", 1)


def apply_script(page):
    page = re.sub(r'<script id="gnb-js">.*?</script>\n', "", page, flags=re.S)
    return page.replace("</body>", SCRIPT + "</body>", 1)


def apply(page, lang, mail="#subscribe", on_archive=False, day=False):
    return apply_script(apply_html(apply_css(page, day), lang, mail, on_archive))


def refresh(page):
    """이미 만든 페이지의 위 메뉴를 지금 모양으로 맞춘다(CSS 블록, 로그인 버튼, 스크립트). 여러 번 돌려도 같다."""
    if "<!-- gnb -->" not in page:
        return page
    day = MARK_DAY_CSS[0] in page
    if _BLOCK_RE.search(page):
        page = apply_css(page, day)
    if 'id="gnb-me"' not in page:
        page = page.replace('<span class="gnb-pill">메일로 받기</span></a>', '<span class="gnb-pill">메일로 받기</span></a>' + ME_HTML, 1)
    # 스크립트는 제자리에서 바꾼다(다른 스크립트와 순서가 바뀌지 않게)
    page = re.sub(r'<script id="gnb-js">.*?</script>\n', lambda m: SCRIPT, page, count=1, flags=re.S)
    return page
