# 독해한입 퍼널 분석과 행동 수집, 어드민 계획 5판 (2026-12-23)

1판 `funnel-analytics-plan-v1.md`, 2판 `-v2.md`, 3판 `-v3.md`, 4판 `-v4.md`. 5판은 4차 채점(65/66)의 끄기 대상 분류(첫 화면은 랜딩 빌드, 정보와 계정 페이지는 발행이 다시 만듦)를 고쳤다. 4판은 3차 채점(65/66, 필수 C2만 1점)의 끄기 범위(지난 주간 복습 페이지, 404.html)를 고쳤다. 3판은 2차 채점(58/66)의 지적(앱 옮기기 도구, 메일 구독 길, 끄기가 지난 페이지에 먹는 방법, 어드민 배포 목록, 옮기기 표 빈칸, 퍼널 기록 보관)을 고쳤다. 2판은 1차 채점(44/66, `funnel-analytics-rubric.md`)의 지적을 고쳤다: Clarity 빠짐, 가입 흐름과 앱 지문 화면이 코드와 다름, 기록 사전 빈칸, 앱 퍼널 순서, 알림 길, 메일 링크 파일.

사용자 원문: "이 서비스도 릴리랑 여기처럼 퍼널 분석을 해야해 계획짜.", "기준표 만들어서 채점하고 통과할 때까지 고쳐"

본보기: 릴리랑 `lilyrang/plans/funnel-analytics-plan-v3.md`. 같은 생각을 쓰되, 독해한입에 맞지 않는 부분(재생기, 아이, 결제)은 이 문서 안에 독해한입 이름으로 다시 적었다.

목적: 홍보나 광고를 키우기 전에, 들어온 사람이 어디서 왜 빠지는지 숫자로 보고 고칠 곳을 고른다. 고친 뒤 정말 나아졌는지 같은 화면에서 본다. 들어오는 길이 셋(웹, 앱, 메일)이라 셋을 한 사람으로 이어 보는 것이 릴리랑과 가장 다른 점이다.

## 1. 지금 있는 것 (english-reading main e6018945, 앱 release/1.2 기준)

| 장치 | 어디 | 무엇을 아나 | 퍼널에 못 쓰는 까닭 |
|---|---|---|---|
| GA4 `G-43L9WRDB2N` | 사이트 전체, `tools/late3p.py`가 load 뒤 불러옴 | 약 30개 기록(4-3 표) | 우리 DB와 이어지지 않아 회원, 앱, 메일과 잇지 못한다 |
| Microsoft Clarity `yxuphaowch` | 같은 `late3p.py` | 화면 녹화, 열 지도, 헛누름(그쪽 화면) | 숫자를 우리 퍼널과 잇지 못한다. 처리방침 1절 "방문 통계"에 적혀 있다 |
| `site_events` | Worker `/events`(`worker/events.js`) | 주제 반응, 언어 요청, 건의 누름. 익명 번호 `dkh-vid`, 유입 `src`(메일 반응 링크의 `from=email`) | 3종뿐 |
| `events` | Supabase `0001_init.sql` | 회원 `signup, login, logout, delete_account, gate_shown, gate_join_click` | 로그인한 사람만 |
| `app_days` | Worker `/app/stats`(`worker/appstats.js`), 앱 `src/ios/stats.ts` | 설치(`iid`)마다 하루 한 줄 | 하루 요약이라 순서가 없다 |
| Buttondown | `tools/send_email.py`(발송), 본문은 `tools/build_email.py` | 열기, 누름(그쪽 화면) | 본문 "읽으러 가기" 링크에 유입 표시가 없어 사이트 방문과 잇지 못한다 |
| `marketing_consent_log` | `0012` | 광고성 정보 동의 기록 | 동의율 계산에 쓴다 |
| 감시 cron | `worker/watch.js`, `wrangler.jsonc` triggers | 사이트 열림, 발행 확인, Slack | 알림 길로 재사용한다(11절) |

정리: 재료는 흩어져 있고, 같은 사람의 앞뒤 행동과 웹, 앱, 메일을 잇는 값이 없다. 어드민 없음.

## 2. 지표 정의

- **사람 = 기기.** 웹 `dkh-vid`, 앱 `iid`를 그대로 기기 번호로 쓴다. 회원은 잇기 표로 묶인 기기들을 한 사람으로 합친다(7절). 화면에 "기기 기준"이라고 적는다.
- **방문** = 같은 기기에서 30분 넘게 기록이 없거나 새 utm으로 들어오면 새 방문. 앱은 앱을 앞으로 가져올 때(`app_open`)도 30분 규칙을 따른다.
- **퍼널 순서 규칙**: 고른 기간 안에서 같은 사람이 앞 단계를 한 **뒤에** 다음 단계를 해야 센다(방문을 넘어가도 됨). 건너뛰면 그 뒤 단계에 세지 않는다.
- **가장 큰 이탈** = 바로 앞 단계 대비 남은 비율이 가장 낮은 단계, 같으면 떠난 수가 많은 쪽. 첫 단계는 비교하지 않는다.
- **비교 기준** = 고른 기간과 바로 앞의 같은 길이 기간.
- **지문 읽음(`passage_done`)** = 한 지문 페이지에서 (1) 마지막 문장이 화면에 보였고 지문 카드가 보인 시간이 합쳐 20초 이상이거나, (2) 전체 듣기가 마지막 문장까지 재생돼 끝났을 때(`listen_done`). 지문마다 하루 한 번.
- **학습함** = `drill_done`, `quiz_done`, 내 해석 한 문장 이상(`note_write`) 중 하나.
- **재방문**(퍼널 단계가 아니라 A05의 따로 지표): 처음 온 날(한국 시간)을 0일로 둘 때
  - D1 = 1일째에 방문이 있는 비율
  - 7일 안 = 1~7일째에 한 번이라도
  - 30일 안 = 1~30일째에 한 번이라도
  - 창이 다 지나지 않은 묶음은 숫자 대신 "아직". 웹은 `visit`, 앱은 `app_open`을 방문으로 본다. 앱은 `app_days`로도 같은 숫자를 내 서로 검산한다.
- **숫자 검증 시험**: 13절.

## 3. 퍼널

### A. 웹 첫 방문에서 가입까지

| 단계 | 기록 이름 |
|---|---|
| 1. 들어옴 | `visit` |
| 2. 지문 펼침 | `section_view`(section=passage) |
| 3. 지문 읽음 | `passage_done` |
| 4. 학습함 | `drill_done`, `quiz_done`, `note_write` |
| 5. 가입 권유 봄 | `join_prompt_shown`(from이 gate_*, subscribe_card, me인 것만. `gnb_login`은 비로그인 모든 페이지에서 나가 단계를 무의미하게 만들므로 단계에서 빼고 A04 노출 지점 표에만 보인다) |
| 6. 가입 시작 | `join_method`(카카오나 Google 누름) |
| 7. 가입 완료 | `signup` |

단계마다 남은 사람, 바로 앞 대비 비율, 떠난 수, 앞 단계에서 걸린 시간 중간값. 유입(검색, 광고, 메일, SNS, 직접), 캠페인, 언어(en, ja, de), 수준(a 기초, b 중급), 기기, 앱 안 브라우저로 나눠 본다. 메일 구독은 가입한 사람만 받으므로(`assets/join.js` 22줄 주석) 7단계 뒤의 따로 비율(가입자 중 `mail_subscribe`)로 본다. `mail_subscribe`가 나가는 곳은 3절 D 끝.

### B. 앱 설치에서 학습까지

| 단계 | 기록 이름 |
|---|---|
| 1. 첫 실행 | `app_first_open` |
| 2. 첫 화면에서 고름 | `welcome_choice`(join, browse) |
| 3. 첫 지문 열기 | `passage_open` |
| 4. 첫 지문 읽음 | `passage_done` |
| 5. 학습함 | `drill_done`, `quiz_done`, `note_write` |

- 나눠 보기: 플랫폼(ios, android), 앱 버전, 첫 화면 선택(가입, 둘러보기), 가입 여부.
- **알림 켬은 퍼널 단계에서 뺀다.** 앱은 처음 홈과 "둘러보기" 직후 알림을 묻는다(앱 `src/main.ts` 269, 946줄 `askReminder`). 그래서 순서 규칙으로 세면 처음에 켠 사람이 빠진다. 대신 "기간 안 첫 실행 기기 중 한 번이라도 `remind_on`" 비율을 퍼널 옆에 따로 보이고, 알림 켬과 안 켬의 재방문 차이를 A05에서 본다.
- 다음 날 다시 옴은 A05 재방문(2절)으로 본다.

### C. 메일 구독자의 하루

발송 → 열기 → 누름(Buttondown 숫자) → 사이트 들어옴(`visit`, utm_source=mail) → 지문 읽음(`passage_done`).
- 날짜와 언어, 수준 묶음 숫자만 본다. 메일 주소를 기기와 잇지 않는다.
- 유입 표시 방법은 7절. Buttondown에서 열기와 누름 수를 받는 API와 추적 설정이 켜져 있는지는 아직 확인하지 않았다(12절 1단계에서 공식 문서와 계정 설정으로 확인). 받을 수 없으면 A07은 사이트 들어옴부터 보인다.

### D. 가입 안 (지금 코드 그대로)

**권유 노출 지점**(`join_prompt_shown`의 `from`):
- `gate_entry`, `gate_pick`, `gate_result`: 단어 문제 잠금(`assets/drill.js` 24줄 `gateShown(from)`. 지금 GA `word_gate_shown`의 from 값 `entry`, `pick`, `result`(519, 558, 591줄) 앞에 `gate_`를 붙인다)
- `gnb_login`: 위 메뉴 로그인 단추가 보일 때(페이지당 한 번)
- `subscribe_card`: 지문 페이지 구독 카드가 보일 때(지금 `section_view: subscribe`)
- `me`: 비로그인으로 /me/ 열림
- `app_welcome`, `app_sheet`: 앱 첫 화면, 앱 로그인 시트

**웹 단계**(`assets/join.js`, `assets/join-callback.js` 115~125줄):
1. `join_view`(from): /join/ 또는 /login/ 열림
2. 필수 동의 두 칸(만 14세 이상, 개인정보)과 선택 두 칸(메일, 광고성 정보) 체크: `field_change`(field=agree_age, agree_priv, agree_mail, agree_ad, state=on/off). 로그인 화면에는 이 칸이 없다
3. `join_method`(method=kakao, google)
4. 콜백 결과: `signup`(새 계정) 또는 `login`, 실패면 `join_fail`(code)
5. 동의 기록이 없는 계정만 /join/agree/(`join_step` step=agree), 아직 안 물은 기존 회원만 /join/marketing/(step=marketing, 고른 값은 `join_marketing` consent=yes/no). 메일을 골랐을 때: 카카오 가입자는 주소가 없으므로 /join/email/(step=email)에서 주소를 저장하면 같은 화면에서 안내를 보이고 끝난다(`assets/join-email.js` 1~16줄, /join/done/으로 가지 않음). Google 가입자는 /join/done/(step=done)으로 간다(join-callback.js 125줄). 나머지는 `next`로

**앱 단계**: 첫 화면이나 로그인 시트 → `join_method`(apple은 iOS만, kakao, google) → 동의 시트(`join_step` step=agree) → 광고성 정보 시트(step=marketing, `join_marketing`) → `signup` 또는 `login`.

**메일 구독(`mail_subscribe`)이 나가는 곳 셋**: (1) Google 가입 뒤 /join/done/, (2) 카카오 가입 뒤 /join/email/ 주소 저장 성공, (3) 기존 회원이 /me/ 메일 칸을 켬(구독 카드 제출도 회원이면 /me/#mailcard로 보냄, `tools/publish.py` 124줄). props `state`: verified(확인됨), pending(직접 적은 주소라 확인 전, `mail_verified`=false), wait(자리가 다 차 대기 명단, `mail_wait`, `me.js` 132줄). 끔은 `mail_unsubscribe`.

**실패 코드**(`code`): `kakao_down`(카카오 서버 몰림, join-callback.js의 kakaoDown), `cancel`(사용자가 취소), `exchange`(토큰 교환 실패), `network`, `other`.

## 4. 기록 사전

모든 기록은 공통 칸 + `props`(jsonb, 2KB 이하)다. 이 표에 없는 이름과 props 칸은 Worker가 받지 않는다. **props 칸 이름은 사전 전체에서 뜻이 하나다.**

**공통 칸**: `id`(기기가 만든 uuid, 중복 막기), `at`(기기 시각), `recv_at`(서버 시각), `device`, `surface`(web, ios, android), `visit`, `user_id`(Worker가 토큰으로만 채움), `page`(경로, 쿼리 뺌), `name`, `lang`, `day`(지문 날짜, 지문 화면에서만), `app_ver`(앱만), `props`, `flags`(op, test, bot, queued). 릴리랑의 `episode` 자리에 `lang`, `day`를 둔다.

**env**(방문 첫 줄의 props.env): `kind`(phone, tablet, desktop), `vw`, `vh`, `dpr`, `browser`, `os`, `inapp`(kakaotalk, instagram, facebook, naver, line, none), `net`(effectiveType), `build`(사이트 배포 커밋 앞 7자, 앱은 `app_ver`).

### 4-1. props 칸 사전

| 칸 | 뜻 | 값 종류 | 예 |
|---|---|---|---|
| `el` | 누른 요소 이름(5절) | 문자 | `passage.play` |
| `kind` | 누른 요소 종류 | button, link, field, none | `button` |
| `x`, `y` | 화면 비율 좌표 | 0~1 소수 3자리 | `0.502` |
| `px`, `py` | 문서 좌표 | 정수 px | `1180` |
| `vw`, `vh`, `sy` | 화면 크기, 세로 스크롤 | 정수 px | `390` |
| `to_path`, `from_path` | 가는 경로, 앞 경로 | 경로 | `/join/` |
| `from` | 권유나 화면을 연 곳 | 3절 D 목록, 그 밖은 기록마다 정함 | `gate_pick` |
| `section` | 지문 페이지 구역 | passage, words, points, guide, subscribe | `words` |
| `level` | 읽기 수준 | a, b | `b` |
| `sent` | 문장 번호 | 정수 | `4` |
| `pos` | 듣기 위치 | 초, 소수 1자리 | `42.3` |
| `seek_from`, `seek_to` | 탐색 전후 | 초 | `40.0` |
| `speed` | 듣기 빠르기 | 1.0, 0.9, 0.8, 0.7, 0.6 | `0.8` |
| `what` | 보기 전환 종류 | ko_all(해석 한 번에), ko_sent(문장 해석), chunk(끊어 읽기), furi(후리가나) | `chunk` |
| `on` | 켬, 끔 | true, false | `true` |
| `word` | 단어(그 지문 단어 목록에 있는 것만) | 문자 40자 | `heat` |
| `mode` | 단어 학습 방식(`tools/drill.py` 590줄) | card, quiz, write, cloze | `cloze` |
| `scope` | 학습 범위 | today, review, week | `review` |
| `right`, `total` | 맞힌 수, 문제 수(다시 쓰기에서는 아는 문장 수, 다시 쓴 문장 수) | 정수 | `7` |
| `len` | 쓴 글자 수 | 정수 | `42` |
| `visible_ms` | 보인 시간 | 정수 ms | `211000` |
| `scroll_max`, `pct` | 스크롤 깊이 | 0, 25, 50, 75, 100 | `75` |
| `ui` | 창 이름 | tour, gnb_menu, notes, openchat, sheet_login, sheet_remind, welcome, calendar | `tour` |
| `close_by` | 닫은 방법 | button, outside, back, later | `later` |
| `field` | 칸 이름 | agree_age, agree_priv, agree_mail, agree_ad, email, mine | `agree_ad` |
| `state` | 칸 상태, 메일 구독 상태 | on, off, empty, filled, invalid / verified, pending, wait | `on` |
| `method` | 로그인 방법 | kakao, google, apple | `kakao` |
| `step` | 가입 뒤 화면 | agree, marketing, email, done | `marketing` |
| `consent` | 광고성 정보 | yes, no | `no` |
| `code` | 실패 코드 | 3절 D 목록, `media_fail`은 8절 목록 | `kakao_down` |
| `choice` | 앱 첫 화면 선택 | join, browse | `browse` |
| `src`, `utm`, `click_id`, `ref_host`, `land`, `first` | 유입(7절) | | `src: "mail"` |
| `msg`, `file`, `line`, `col`, `stack` | 오류 | 문자, 정수 | |
| `url`, `status`, `dur_ms` | 실패한 요청 | 경로, 정수 | `/api/events`, `503` |
| `media` | 못 받은 파일 경로 | 경로 | `/en/2026-12-23/audio/s4.mp3` |
| `lcp`, `fcp`, `inp`, `cls`, `audio_ready_ms` | 성능 | 숫자 | `1900` |
| `value` | 반응, 요청 값(지금 site_events 그대로) | 문자 20자 | `up` |

### 4-2. 기록 이름

| 이름 | 언제 | props |
|---|---|---|
| `visit` | 방문 시작 | `src, utm, click_id, ref_host, land, first, env` |
| `page_view` | 페이지 열림 | `from_path` |
| `page_leave` | 탭 숨김 또는 닫힘 | `visible_ms, scroll_max` |
| `scroll` | 25, 50, 75, 100% 처음 닿음 | `pct` |
| `click` | 모든 누름 | `el, kind, x, y, px, py, vw, vh, sy, to_path` |
| `dead_click`, `rage_click` | 5절 판정 | `click`과 같음, 연타는 `n` 더함 |
| `ui_open`, `ui_close` | 창, 메뉴, 시트 | `ui, from`, `ui, close_by` |
| `section_view` | 구역이 충분히 보임(지금 `track.py` 규칙) | `section` |
| `points_read` | 체크 포인트 8초 넘게 보임(지금 그대로) | |
| `passage_open` | 지문 페이지 열림 | `level` |
| `passage_done` | 2절 정의 | `level, visible_ms` |
| `level_change` | 기초, 중급 바꿈 | `level` |
| `play`, `pause` | 전체 듣기, 문장 듣기 | `pos, sent` |
| `seek` | 탐색 | `seek_from, seek_to` |
| `rate` | 빠르기 | `speed` |
| `listen_done` | 전체 듣기가 마지막 문장까지 끝남 | `speed` |
| `view_toggle` | 해석, 끊어 읽기, 후리가나 | `what, on` |
| `word_audio` | 단어 발음 단추 | `word` |
| `copy_passage` | 지문 복사 | |
| `drill_start`, `drill_done` | 단어 학습 | `mode, scope, right, total` |
| `retry_start`, `retry_done` | 내 해석 노트에서 별표(헷갈림) 문장 해석 다시 쓰기(`assets/notes.js` 104, 213~263줄) | `total`(지금 GA `n`), `right`(지금 GA `known`) |
| `note_compare` | 내 해석을 모범 해석과 맞춰 봄 | `sent` |
| `quiz_done` | 지문 문제 끝 | `right, total` |
| `note_write` | 문장마다 내 해석 칸을 떠날 때 글이 있으면(`assets/linewrite.js`) | `sent, len`(글은 모으지 않음) |
| `ask_copy` | AI에게 물어보기 복사 | `sent` |
| `answer_paste` | AI 답 붙여넣기 | `sent, len` |
| `notes_open`, `notes_export` | 내 해석 노트 | |
| `topic_vote`, `lang_request`, `feedback` | 지금 `site_events`와 같은 뜻 | `value` |
| `openchat_join`, `openchat_close` | 오픈채팅 안내 | |
| `join_prompt_shown` | 3절 D 노출 지점 | `from` |
| `join_view`, `field_change`, `join_method`, `join_step`, `join_marketing`, `join_fail` | 가입 안(3절 D) | `from`, `field, state`, `method`, `step`, `consent`, `code` |
| `signup`, `login` | 계정 만들어짐, 로그인 | `method` |
| `mail_subscribe`, `mail_unsubscribe` | 메일 구독 켬, 끔(3절 D 끝의 세 곳) | `level, state, from`(from: join_done, join_email, me) |
| `subscribe_submit` | 지문 페이지 구독 카드 제출 | `level` |
| `identify` | 가입, 로그인 뒤(Worker가 토큰으로만 채움, 7절) | |
| `app_first_open`, `app_open` | 앱 첫 실행, 앞으로 옴 | |
| `welcome_choice` | 앱 첫 화면 선택 | `choice` |
| `remind_on`, `remind_off` | 매일 알림 | |
| `offline_open` | 저장된 지문을 오프라인으로 엶 | |
| `app_badge_click` | 웹의 앱 받기 단추 | `el` |
| `js_error` | 화면 오류 | `msg, file, line, col, stack` |
| `req_fail` | 요청 실패, 4xx, 5xx | `url, status, dur_ms` |
| `media_fail` | 음성, 그림 실패(8절) | `media, code` |
| `perf` | 페이지마다 한 번 | `lcp, fcp, inp, cls, audio_ready_ms` |

### 4-3. 지금 이름 옮기기

GA4는 지금 이름 그대로 계속 보낸다(보고서와 비교가 끊기지 않게). 새 표에는 오른쪽 이름으로 넣는다.

| 지금(GA4, 어디) | 새 표 이름 |
|---|---|
| `audio_play`, `audio_seek`, `speed_change`(template.html) | `play`, `seek`, `rate` |
| `level_switch` | `level_change` |
| `ko_toggle`, `chunk_toggle`, `furigana_toggle` | `view_toggle`(what=ko_all 또는 ko_sent, chunk, furi) |
| `word_audio`, `copy_passage` | 같은 이름 |
| `howto_open` | `ui_open`(ui=tour) |
| `quiz_done`, `topic_vote`, `section_view`, `points_read`, `feedback` | 같은 이름 |
| `word_drill_start`, `word_drill_done`(drill.js) | `drill_start`, `drill_done`(scope=today) |
| `word_review_start`, `word_week_start` | `drill_start`(scope=review, week) |
| `word_gate_shown`, `word_gate_click` | `join_prompt_shown`(from=gate_*), `click`(el=gate.join) |
| `retry_start`, `retry_done`(notes.js, props `n`, `known`) | 같은 이름(props `total`, `right`) |
| `answer_paste`, `notes_open`, `notes_export` | 같은 이름 |
| `line_write`, `line_compare`(linewrite.js 76, 92줄) | `note_write`, `note_compare` |
| `subscribe`(publish.py 124줄, 구독 카드 제출) | `subscribe_submit` |
| `feedback_copy` | `ask_copy` |
| `login_view`, `login_start`(join.js) | `join_view`, `join_method` |
| `sign_up`, `login`(join-callback.js) | `signup`, `login` |
| `openchat_join`, `openchat_close` | 같은 이름 |
| `site_events` 3종 | 새 표에도 같은 이름. 기존 표는 반응 집계가 쓰므로 그대로 둠 |
| `events`의 `signup, login, logout, delete_account` | 그대로(계정 기록). 새 표에도 `signup`, `login` |
| `events`의 `gate_shown, gate_join_click` | 새 표 `join_prompt_shown`, `click`으로 옮기고 `events`에는 더 넣지 않음 |
| `app_days` | 그대로(앱 1.1, 1.2가 보냄) |

**새 기록 더하는 규칙**: 4-1, 4-2 표에 줄을 더하고, Worker 허용 목록(`worker/track.js`)과 시험(`worker/track.test.mjs`)을 같은 커밋에서 고친다. 개인정보가 들어갈 수 있는 칸은 사용자 승인을 받는다.

## 5. 누른 곳 전부

- **요소 이름 규칙**: 누를 수 있는 요소에 `data-track="이름"`(영어 소문자와 점, 예 `passage.play`, `drill.mode.cloze`, `gate.join`). 없으면 가장 가까운 조상 이름 + 태그 + 순번(`drill>button:2`). 화면 글자, 바뀌는 id는 쓰지 않는다.
- **어디서 다나**:
  - 지문 페이지와 사이트 화면: 생성기(`tools/template.html`, `tools/drill.py`, `tools/quiz.py`, `tools/vote.py` 등)와 정적 페이지(`join/`, `me/`) HTML에 단다. 생성된 `en/`, `ja/`, `de/`를 손으로 고치지 않는다.
  - 구역 이름(`passage`, `words` 등)은 지금 `track.py` 스크립트가 런타임에 단다. 새 수집 스크립트 `assets/track.js`가 이 일을 함께 맡고 `track.py`의 스크립트는 지운다(GA `section_view`, `points_read`도 `track.js`가 보냄).
  - **앱**: 앱 지문 화면은 사이트 스크립트를 모두 지우고 해시를 허락한 번들만 돈다(앱 `src/sitepage.ts` 93줄, `src/inline.ts` INLINE_FILES, `vite.config.ts` 11~13줄 CSP 해시). 사이트의 `assets/*.js` 파일은 앱 `tools/sync-site.sh`(10줄 파일 목록 `mine.js linewrite.js drill.js`, 3방향 병합)가 옮기므로 `track.js`를 그 목록에 더하고(이 스크립트는 기준판 `BASE`의 같은 파일과 3방향 병합하는데 `track.js`는 기준판에 없어 `set -eu`로 멈추므로, 처음 한 번은 그대로 복사하고 기준판을 새로 정한 뒤 병합 목록에 넣는다), INLINE_FILES와 CSP 해시를 갱신한다. `tools/sync-page.py`는 페이지 안 인라인 스크립트(퀴즈, 반응 등)만 옮기고 `src=` 스크립트는 건너뛰므로 여기서는 손대지 않는다(지금 `track-js`를 건너뛰는 것은 그대로 둠, 구역 이름은 번들 `track.js`가 단다). 생성기가 HTML에 박은 `data-track`은 앱에 그대로 실린다. 앱 껍데기(탭 바, 첫 화면, 나 화면, 시트)는 앱 저장소에서 단다.
- **좌표**: 비율(`x`, `y`), 문서(`px`, `py`), 화면 크기(`vw`, `vh`), 스크롤(`sy`). 열 지도는 페이지 종류(지문, 홈, 가입, 나)와 화면 크기 묶음(768 미만, 태블릿, 컴퓨터)마다.
- **헛누름** = `a[href], button, input, select, textarea, label, [role=button], [data-track]` 어느 것 안에도 들지 않은 곳을 누르고 1초 안에 이동이나 화면 변화가 없을 때. **연타** = 같은 곳(반지름 30px) 1초 안 3번.
- 누름은 모아서 5초마다 묶어 보낸다.
- **검사**: 브라우저 시험에서 오늘 지문 페이지와 /join/, /me/를 열고 스크립트가 돈 뒤 DOM에서 "누를 수 있는데 data-track이 없는 요소"가 0개인지 본다(런타임에 다는 이름까지 보려면 정적 검사가 아닌 브라우저 검사여야 한다).
- **Clarity와 나누기**: Clarity는 녹화와 그쪽 열 지도로 "왜"를 보는 데 계속 쓴다. 우리 A06은 퍼널, 유입, 회원과 잇는 숫자(순위, 헛누름 비율, 열 지도)를 맡는다. 여정(A09)에서 Clarity 녹화를 찾을 수 있게 `clarity("set", "device", <기기 번호>)`를 단다(14절 1번).

## 6. 행위 흐름

- 페이지 이동 순서(`page_view.from_path`), 머문 시간 = 탭이 보인 시간만(visibilitychange), 스크롤 깊이, 창 열고 닫기(`ui_open`, `ui_close`).
- 지문 안 행동 순서(펼침 → 듣기 → 해석 보기 → 단어 → 문제 → 내 해석): A09 여정에서 한 줄로 본다.
- 입력 칸: 내 해석 칸은 문장 번호와 글자 수만(`note_write`), 동의 칸은 켬과 끔, 이메일 칸은 상태(empty, filled, invalid)만. 글 내용은 어디서도 모으지 않는다(14절 3번).

## 7. 유입과 사람 잇기

- **기기 번호**: 웹은 지금 `dkh-vid`(localStorage, 32자리 16진수), 앱은 지금 `iid`(앱 `src/ios/stats.ts` 17줄). 앱 지문 화면 안의 `track.js`는 `dkh-vid`를 새로 만들지 않고, 앱이 넘긴 `window.DKH_DEVICE = { id: iid, surface: "ios" }`를 쓴다(없을 때만 `dkh-vid`). 기기 비밀값(지우기 요청용, 서버에는 해시만)은 처음 수집할 때 함께 만든다. 끈 기기는 만들지 않는다.
- **첫 유입**: 처음 들어올 때 `dkh-first`(localStorage)에 `src, utm, ref_host, land, 날짜`를 한 번만 적고 모든 `visit`에 `first`로 보낸다. **이번 방문 유입**: 방문마다 `visit.src, utm, ref_host`. `src` 값은 search, ad, mail, social, direct, app 중 하나로 Worker가 정한다(utm_source, ref_host로).
- 광고 클릭 ID(fbclid, gclid)는 있음 여부만, `land`와 `page`는 쿼리를 지우고 저장.
- **메일 링크**: 본문 링크는 `tools/build_email.py`(96, 127, 142, 160줄 근처)가 만든다.
  - 반응 단추에 이미 붙는 `from=email`은 반응 집계(`site_events.src`, `tools/vote.py`)가 쓰므로 그대로 둔다.
  - 매일 메일 본문 링크(지문 읽으러 가기, 반응)에 `utm_source=mail&utm_medium=email&utm_campaign=daily-<lang>-<level>-<날짜>`를 붙인다.
  - 주간 복습 메일 본문은 `tools/weekly.py`의 `build_email`(139~168줄)이 만들고, `send_email.py`의 `main_weekly(lang, end)`가 수준 없이 주 끝 날짜로 보낸다(400~409줄). 그래서 주간 링크는 `weekly.py`에서 `utm_campaign=weekly-<lang>-<주 끝 날짜>`로 붙인다(수준 없음).
  - 사이트는 `visit`에 적은 뒤 주소창에서 utm만 지운다(`history.replaceState`).
  - 시험은 메일 링크를 보는 지금 pytest(`tests/test_vote.py`, `tests/test_levels.py` 등)에 더한다.
- **잇기 표 `dkh_identity(device, surface, user_id, at)`**: 웹 콜백(`join-callback.js`)과 앱 로그인(앱 1.2의 Apple, 카카오, Google) 뒤 `identify`를 보내면 Worker가 요청의 Supabase 로그인 토큰을 검사해 **그 토큰의 사용자로만** 한 줄 넣는다. 기기가 보낸 `user_id`는 쓰지 않는다. 기록 줄은 고쳐 쓰지 않고 어드민 함수가 이 표로 묶어 센다. 그래서 가입 전 같은 기기 기록도 그 회원의 여정으로 소급된다. 첫 유입은 그 회원의 가장 이른 기기 것을 쓴다.
- **웹과 앱 잇기**: 같은 계정으로 웹과 앱 둘 다 로그인하면 한 사람이 된다. 로그인하지 않으면 다른 사람으로 센다(한계, 화면에 적음). 웹 → 앱 설치는 웹의 `app_badge_click`까지만 보고, 설치 수는 App Store Connect, Play Console 숫자를 A05에 손으로 적는다.

## 8. 문제 신호와 성능

- `js_error`: 메시지, 파일, 줄, 열, 스택 위 3줄, 사이트 판. 같은 메시지와 파일, 줄을 한 서명으로 센다. 처음 본 서명은 "새로 생김".
- `req_fail`: Worker(`/events`, `/track`, `/app/stats`, 카카오 토큰), Supabase 요청이 실패하거나 4xx, 5xx.
- `media_fail`(`code`):
  - `audio`: 문장 음성 `audio/sN.mp3` 못 받음이나 재생 실패
  - `image`: 지문 사진
  - `timing_bad`: 단어 시각 파일 `audio/sN.json`을 받았는데 읽지 못함
  - 시각 파일이 **없음(404)**은 실패가 아니다. 노래방 표시는 글자 수 비율로 넘어가는 정상 경로다(`tools/karaoke.py` 4줄). 세지 않는다.
  - `offline_miss`: 앱에서 오프라인으로 열었는데 저장된 지문이 없음
- `dead_click`, `rage_click`(5절).
- 느림: LCP 3초, 음성 준비(듣기 누름부터 소리 시작) 3초, INP 500ms 넘음.
- 빨리 떠남: 지문 페이지에서 `page_leave.visible_ms` 30초 미만이고 스크롤 25% 미만. A01 떠난 사람 목록과 A03에서 따로 센다(릴리랑의 `stuck`은 쓰지 않음).

## 9. 저장, 한도, 데이터 품질

- **표 `dkh_track`**: 4절 공통 칸, `id` 고유 키(같은 줄을 다시 보내도 한 번만).
- **받는 길** `POST /track`(Worker `worker/track.js`, 출처는 `https://dokhaehanip.com`, `capacitor://localhost`, `https://localhost` 셋, `events.js`의 `reply`, `sbHeaders` 재사용). 한 번에 50줄, 탭 숨김 때 `sendBeacon`, 실패분은 localStorage에 200줄까지 두었다가 다음 방문에 보낸다(`flags.queued`).
- **양 추정**: 지금 하루 방문 수는 이 문서에서 재지 않았다(미확인, 12절 1단계에서 GA4로 확인해 채움). 방문 1,000을 기준으로 방문당 60줄로 잡는다.
  - 퍼널과 문제 기록 17줄(90일): visit, page_view, passage_open, passage_done, section_view, points_read, drill_*, retry_*, quiz_done, note_write, note_compare, join_prompt_shown, join_view, field_change, join_method, join_step, join_marketing, join_fail, signup, login, identify, mail_subscribe, mail_unsubscribe, subscribe_submit, topic_vote, lang_request, feedback, app_first_open, app_open, welcome_choice, remind_on, remind_off, offline_open, app_badge_click, js_error, req_fail, media_fail
  - 자세한 기록 23줄(30일): play, pause, seek, rate, listen_done, view_toggle, word_audio, copy_passage, ask_copy, answer_paste, notes_*, openchat_*, ui_*, scroll, page_leave, perf
  - 누름 20줄: click, dead_click, rage_click
  - 하루 6만 줄. 가장 바쁜 1분은 평균(약 42줄)의 10배로 약 420줄. 메일이 나가는 아침 7~8시는 더 몰린다.
- **한도**(지금 `/events`의 `EVENTS_LIMIT` 120, `/app/stats`의 `APP_LIMIT` 10과 따로): IP마다 1분 60묶음, 전체 1분 3,000줄, 하루 30만 줄. 넘으면 누름, 스크롤, 자세한 기록부터 버리고, **퍼널 단계와 A02, A04가 쓰는 기록(visit, section_view, passage_open, passage_done, drill_done, quiz_done, note_write, join_prompt_shown, join_view, field_change, join_method, join_step, join_marketing, join_fail, signup, login, identify, mail_subscribe, app_first_open, app_open, welcome_choice, remind_on, js_error)은 끝까지 받는다.** 버린 수는 따로 센다.
- **보관과 저장량**(한 줄 300바이트, 방문 1,000이면 방문당 한 줄이 하루 0.3MB):
  - 퍼널과 문제 17줄 x 90일 = 1,530 → 약 459MB
  - 자세한 기록 23줄 x 30일 = 690 → 약 207MB
  - 누름 20줄 x 14일 = 280 → 약 84MB
  - 합계 약 0.75GB와 날마다 요약 표 `dkh_track_daily`(계속, 작음). 방문이 늘면 비례해 는다. 지금 Supabase 요금제 용량과 사용량에 드는지 12절 1단계에서 공식 요금 페이지와 대시보드로 확인한다(미확인).
- **빼는 기록**(어드민 숫자는 기본으로 뺌, 켜서 볼 수 있음):
  - 봇: `navigator.webdriver`가 참이거나 흔한 봇 UA. Playwright 시험과 headless 검사 도구도 webdriver가 참이라 함께 빠진다.
  - 예약 작업과 Actions: 발행 확인과 감시(`worker/watch.js`)는 `fetch`로 HTML만 받고 JS를 돌리지 않아 기록이 나가지 않는다. 브라우저를 쓰는 시험 도구는 `x-dkh-test` 머리와 `?test=1`을 붙인다(`flags.test`).
  - 로컬 주소(localhost, 127.0.0.1)에서는 보내지 않는다. 단 앱의 `capacitor://localhost`, `https://localhost`는 앱이므로 보낸다(`window.DKH_DEVICE`가 있을 때만).
  - 운영자: 어드민에 로그인한 기기에 `dkh-op=1`을 남겨 `flags.op`.
- **기기 시각**: `recv_at`으로 정렬한다. `at`이 `recv_at`보다 10분 넘게 미래면 `recv_at`을 쓴다. `at`이 10분 넘게 과거면 `flags.queued`(나중에 보낸 줄, 앱 오프라인 포함)일 때만 `at`을 믿고, 아니면 `recv_at`을 쓴다.
- **끊김 알아채기**: 11절 알림 (4).

## 10. 개인정보와 동의

- **모으지 않는 것**: 내 해석 글, AI 질문과 답 내용, 이메일 칸 값, 이름, 광고 클릭 ID 값, 주소 쿼리, IP(한도 계산에만, 저장 안 함), 메일 주소와 기기의 연결.
- **나이**: 가입은 이미 만 14세 이상 동의가 필수다(`join/agree/index.html` 349줄, `assets/join.js` 16줄, 앱 `src/main.ts` 988줄, 처리방침 4절 "만 14세 미만은 로그인할 수 없고"). 비회원 방문자는 나이를 알 수 없고 묻지 않는다. 비회원 기록은 기기 번호만 있는 가명 이용 기록이며, 지금 GA4와 Clarity와 같은 근거(서비스 개선, 처리방침 고지, 끌 수 있음)로 모은다.
- **알림**: 첫 방문 아래 띠에 "더 나은 독해한입을 위해 이용 기록을 모아요. 끄기"를 한 번. 처리방침(`privacy/`)의 "방문 통계" 항목에 새 기록(항목, 목적, 보관 기간 90/30/14일, 지우는 법, 회원과 이어짐)을 적는다. 앱 처리방침(`privacy/app/`)과 **앱 안 처리방침 화면**(앱 `src/main.ts` 1063~1083줄 "사용 통계")도 함께 고친다.
- **끄기**:
  - 웹: 첫 띠, 처리방침 페이지, /me/에 "이용 기록 끄기". 끄면 `dkh-track-off=1`을 남기고
    1. `track.js` 수집을 멈춘다
    2. `late-3p` 로더가 이 값을 보고 **GA4와 Clarity를 불러오지 않는다**. AdSense는 개인 맞춤 없는 광고로(`requestNonPersonalizedAds=1`). 지금 `late3p.apply()`는 `id="late-3p"`가 이미 있는 페이지를 건너뛰므로, (가) `apply()`가 기존 `late-3p` 스크립트를 id로 찾아 새 로더로 바꿔 끼우게 고치고, (나) 지난 지문 페이지와 지난 주간 복습 페이지(`<lang>/review/<날짜>/`, `tools/weekly.py` 135줄이 처음 만들 때 한 번만 로더를 넣고 다시 만들지 않음) 전체를 한 번 다시 패치하는 일회성 스크립트(`tools/repatch_late3p.py`, 생성기 규칙 안에서)를 돌리고, (다) 생성 경로별로 바꾼다. 손으로 고치는 곳은 `404.html` 하나뿐이다. 첫 화면 `index.html`은 랜딩 빌드 결과물이므로 직접 고치지 않고 `landing/src/app/layout.tsx` 97줄의 `late-3p`를 새 로더로 바꾼 뒤 랜딩을 다시 빌드한다(publish.py 1074줄 주석). `about/`, `contact/`, `privacy/`는 `rebuild_info_pages()`(publish.py 1338~1358줄), `join/` 아래 5개, `login/`, `me/`, `me/notes/`는 `rebuild_account_pages()`(1625~1641줄)가 발행마다(1117, 1118줄) `late3p.apply()`로 다시 만들고, 아카이브와 언어 첫 화면도 발행 때 다시 써지므로 (가)만으로 바뀐다. 생성된 페이지는 손으로 고치지 않는다
    3. 그 기기에서 이미 모인 `dkh_track` 줄을 지우는 요청을 보낸다
  - 앱: 나 화면의 지금 "사용 통계 보내기" 스위치 하나가 `app_days`와 새 수집을 함께 끈다(앱에는 GA4와 Clarity가 없다. 앱 번들은 사이트 스크립트를 지우므로).
  - 브라우저 GPC 신호가 있으면 처음부터 끈 상태.
- **Clarity 가리기**: 내 해석 칸(`#mine` 안 입력), 이메일 칸, AI 답 붙여넣기 칸에 `data-clarity-mask="true"`를 단다. Clarity 프로젝트의 가리기 설정이 무엇인지는 아직 확인하지 않았다(12절 1단계에서 Clarity 설정 화면으로 확인). 설정과 상관없이 칸에 직접 단다.
- **지우기**: 회원 탈퇴 함수(`0001_init.sql`의 계정 삭제 함수, `events` 지우는 줄 옆)가 잇기 표로 묶인 기기의 `dkh_track`, `dkh_identity` 줄을 함께 지운다. 비회원은 `POST /track/forget`에 기기 번호와 기기 비밀값을 보내 둘이 맞을 때만 지운다.
- **스토어 개인정보 표시**: 지금 App Store는 기기 ID와 제품 상호작용이 "분석, 사용자와 연결 안 됨"이다. 잇기 표로 회원과 이으면 "사용자와 연결됨"으로 바꾼다. Play 데이터 보안 양식도 같은 내용으로 처음부터 적는다. 앱 수집을 켜는 판(앱 1.3)을 제출할 때 함께 고친다.
- **순서**: 처리방침 문구, 첫 방문 띠, 끄기를 수집보다 먼저 배포한다.

## 11. 어드민 `/admin/`

- 배포: 사이트는 `tools/prepare_site.py` 26줄 `DIRS` 허용 목록에 있는 폴더만 Pages에 올라가므로 `admin`을 더하고 `tests/test_prepare_site.py`를 함께 고친다.
- 들어가기: 로그인 + **새로 만드는 `admins` 표**(운영자 `user_id`를 마이그레이션으로 넣음). 데이터는 `admins`에 있는 사용자만 부를 수 있는 Supabase 함수(security definer, 읽기 전용)로만 읽는다. 표 자체는 anon, authenticated에 권한 없음. `noindex`, robots 제외, 메뉴 링크 없음. GitHub Pages 정적 페이지와 Supabase 함수로 만든다.
- 공통: 기간, 유입, 캠페인, 화면(웹, iOS, 안드로이드), 언어, 수준 고르기. "기기 기준, 운영자와 시험과 봇 뺌" 표시. 표마다 CSV 받기. 추이 그래프에 바뀐 시점 세로선.
- 화면(보드 `design/admin`, 릴리랑 `design/site/admin` 틀을 옮겨 씀):
  - A01 웹 퍼널(3절 A): 7단계, 앞 단계 대비 비율, 떠난 수, 걸린 시간 중간값, 맨 위 가장 큰 이탈 한 줄, 유입, 캠페인, 언어, 수준, 기기별 표, 단계마다 "떠난 사람 보기" → 여정
  - A02 앱 퍼널(3절 B): 5단계, 첫 화면 선택별 두 줄 비교, 플랫폼과 버전별, 옆에 알림 켠 비율
  - A03 지문별: 날짜와 언어, 수준마다 펼침, 읽음 비율, 듣기 끝 비율, 빨리 떠남, 문제 정답률, 많이 누른 단어 발음, 주제 반응(up, down)
  - A04 가입 안(3절 D): 노출 지점별 권유 → 가입 시작 → 완료, 방법별, 실패 코드별, 동의 화면 단계, 광고성 정보 동의율, 가입자 중 메일 켬 비율
  - A05 날짜별 요약과 재방문: 핵심 숫자 추이, 코호트(웹 기기, 앱 설치 따로, D1, 7일, 30일, "아직" 표시), 앱 버전 분포, 스토어 설치 수(손 입력), 알림 켬과 안 켬의 재방문 비교
  - A06 누른 곳: 페이지 종류와 화면 크기별 열 지도, 누름 순위(`el`), 헛누름과 연타 순위, Clarity로 가는 링크
  - A07 메일(3절 C): 날짜, 언어, 수준별 발송, 열기, 누름, 사이트 들어옴, 읽음
  - A08 문제 있는 곳: 종류별 목록, 새 오류, 오류 직전 행동 5줄, 줄마다 여정으로
  - A09 한 사람의 여정: 기기 하나의 기록을 시간 순서로. 회원이면 "회원 묶음"으로 웹과 앱 기기의 기록을 한 줄로 합치고 줄마다 기기와 화면을 표시. 기기 번호로 Clarity 녹화 찾기 링크
  - A10 실시간: 최근 5분 기록이 있는 기기 수, 페이지별, 유입과 캠페인별, 최근 30분 분당 추이, 30초마다 새로고침
  - A11 알림과 바뀐 시점: 알림 규칙과 최근 알림, 바뀐 시점 목록과 시점 전후 7일 퍼널 비교
- **바뀐 시점 표 `dkh_note(at, kind, text)`**:
  - 코드 배포: main push 가운데 `tools/`, `assets/`, `worker/`, `join/`, `me/`, `privacy/` 경로가 바뀐 커밋만 넣는다. 매일 콘텐츠 cron push와 `publish.yml`의 자동 커밋(`content/`, 생성된 `en/`, `ja/`, `de/`만 바뀜)은 넣지 않는다. 새 워크플로 `note.yml`(push, paths 필터)이 서비스 키로 한 줄 넣는다.
  - Worker 배포(`npx wrangler deploy`, 손으로 함), 앱 출시, 광고와 SNS 홍보 켜고 끔은 A11에서 손으로 넣는다.
- **알림 길**: DB 트리거(`0004_signup_alert.sql` 방식)로는 "줄이 안 들어옴"과 시간 단위 비교를 못 하므로, 지금 감시 Worker의 cron에 매시 정각 판정(`"0 * * * *"`)을 더한다. `watch.js`의 `slack()`과 `ALERTS` KV(같은 알림 6시간에 한 번)를 그대로 쓰고, 숫자는 운영자용 Supabase 함수 하나로 받는다. 조건:
  1. 처음 본 오류 서명을 한 시간에 3명 이상 겪음
  2. 오류를 겪은 사람 비율이 지난주 같은 시간의 2배
  3. 웹이나 앱 퍼널 한 단계 비율이 7일 평균보다 30% 넘게 떨어짐(그날 방문 100 이상일 때)
  4. 8~23시에 한 시간 줄 수가 지난주 같은 시간의 70% 미만(0줄 포함). 메일이 나가는 7~8시는 지난주 같은 시간과만 비교하고, 발행이 늦은 날(watch.js 08:40 판정이 빠짐을 알린 날)은 그 시간을 건너뛴다

## 12. 순서

1. 이슈 열기, 기록 사전(4절) 확정. 확인할 것 넷: 지금 하루 방문 수(GA4), Supabase 요금제 용량, Buttondown 통계 API와 추적 설정, Clarity 가리기 설정
2. 처리방침(웹, 앱) 문구, 첫 방문 띠, 끄기 장치(`late3p.py` 포함), Clarity 가리기 표시를 사용자 승인 뒤 먼저 배포
3. 웹 수집: 마이그레이션(`dkh_track`, `dkh_identity`, `dkh_note`, `admins`, 함수), Worker `/track`, `/track/forget`, `assets/track.js`, 생성기 `data-track`, 메일 링크 utm(`build_email.py`, `weekly.py`), `note.yml`, 시험
4. 어드민 1차를 위해 `prepare_site.py` DIRS에 `admin` 추가
5. 어드민 1차: A01 웹 퍼널, A04 가입 안, A08 문제, A09 여정, A10 실시간, CSV
6. 앱 1.3: `track.js` 번들 넣기(앱 `tools/sync-site.sh` 목록, INLINE_FILES, CSP 해시), 앱 껍데기 기록, `DKH_DEVICE`, 로그인 뒤 `identify`, 스위치 합치기, 앱 안 처리방침, 스토어 개인정보 표시. 심사 제출은 사용자 승인. 1.2 심사와 섞지 않는다
7. 어드민 2차: A02 앱 퍼널, A03 지문별, A05 코호트, A06 누른 곳, A07 메일, A11 알림

**홍보 전 최소 범위**: 2~5단계. 앱은 심사가 끼어 느리므로 그동안 앱은 `app_days`로 잔존만 본다.

## 13. 시험

- Worker(`cd worker && npm test`, 지금 `*.test.mjs` 모두 유지): 새 `track.test.mjs`에 허용 이름과 props 칸, 출처 셋, 크기, 한도와 버리는 순서, 중복 id, 토큰 없거나 남의 토큰인 `identify` 거절, `forget`의 비밀값 불일치 거절.
- 끄기 시험은 오늘 지문 페이지뿐 아니라 첫 화면 `/`(랜딩 빌드 반영), 지난 날짜 지문 페이지 하나, 지난 주간 복습 페이지 하나, `/join/agree/`에서도 돌려 GA4, Clarity 요청이 0개인지 본다(10절 끄기 (가)~(다) 검증).
- 사이트(지금 `python -m pytest -q tests`, `check_content.py --all`, `--pool` 계속 통과): 메일 링크 utm 시험을 `tests/test_vote.py`, `tests/test_levels.py` 쪽에 더한다. 브라우저 시험(Playwright, `?test=1`)으로 오늘 지문 페이지에서 펼침, 끝까지 스크롤, 듣기, 단어 학습, 퀴즈를 하며 퍼널 기록이 순서대로 쌓이는지, 끄기 뒤 `track.js`, GA4, Clarity 요청이 하나도 안 나가는지, `data-track` 빠진 요소 0개.
- 앱(`npm test`, 시뮬레이터와 에뮬레이터): 첫 실행 → 둘러보기 → 지문 → 학습 기록, 기기 번호가 `iid`로 나가는지, 스위치를 끄면 안 나가는지, CSP 해시 시험 통과.
- 숫자 검증: 시험 자료(웹 기기 15, 앱 설치 5, 그중 회원 묶음 3, 순서를 건너뛴 기기와 날짜 넘어 재방문한 기기 포함)를 넣고 웹과 앱 퍼널, 가장 큰 이탈, 코호트(D1, 7일, 30일, "아직"), 합친 여정을 손계산 기대값과 맞춘다.
- 권한: 운영자가 아닌 계정과 비로그인이 어드민 함수를 부르면 거절, 표를 직접 읽으면 거절(보안 독립 리뷰 포함).

## 14. 정할 것

1. Clarity 유지(추천). 녹화와 열 지도는 Clarity에 맡기고 우리 표는 퍼널과 잇기를 맡는다. 기기 번호를 Clarity에 태그로 넘길지도 함께 정한다(추천: 넘김, 처리방침에 적음).
2. 어드민을 릴리랑과 같은 틀로 직접 만들기(추천). 두 서비스를 한 어드민에 합치지는 않는다(Supabase 프로젝트와 로그인이 다름).
3. 내 해석과 AI 답 글은 모으지 않고 글자 수만(추천).
4. GA4는 지금 이름 그대로 계속 보냄(추천).
5. 메일 링크 utm 붙이기(추천).
6. 앱 수집은 1.3으로 따로 냄(추천).
