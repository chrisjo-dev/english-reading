# Worker API

독해한입 API Worker(`worker/`, `https://api.dokhaehanip.com`)의 경로를 한 곳에 정리한 문서. 사이트 자체는 GitHub Pages 가 낸다. 화면은 이 문서의 범위 밖이다.

> Worker 배포(`npx wrangler deploy`)와 비밀값 등록은 공장이 하지 않는다. 사용자가 직접 한다. 이 문서에는 비밀값의 이름만 적고 값은 적지 않는다.

## 한눈에 보기

| 경로 | 메서드 | 허용 출처 | 하는 일 | 코드 |
| --- | --- | --- | --- | --- |
| `/kakao/token` | `POST`, `OPTIONS` | 사이트 `https://dokhaehanip.com` | 사이트 카카오 로그인 코드를 `id_token` 으로 바꿔 준다 | `worker/kakao.js` |
| `/kakao/app` | `GET` | 출처 검사 없음(시스템 로그인 창이 이동해 옴) | iOS 앱 카카오 로그인 코드를 `id_token` 으로 바꿔 앱 주소로 돌려보낸다 | `worker/kakao.js` |
| `/events` | `POST` | 사이트 | 주제 반응, 언어 추가 요청, 건의와 버그 제보 누름을 저장한다 | `worker/events.js` |
| `/app/stats` | `POST` | 앱 `capacitor://localhost` | iOS 앱 익명 하루 통계를 저장한다 | `worker/appstats.js` |
| `/apple/revoke` | `POST` | 앱 `capacitor://localhost` | 계정 삭제 때 Sign in with Apple 토큰을 철회한다 | `worker/apple.js` |
| `/mascot` | `GET`, `PUT`, `OPTIONS` | 사이트와 앱 | 마스코트 설정 읽기와 저장 | `worker/mascot.js` |
| `/track` | `POST`, `OPTIONS` | 사이트와 앱 | 퍼널 행동 기록을 `dkh_track` 에 넣는다 | `worker/track.js` |
| `/track/forget` | `POST`, `OPTIONS` | 사이트와 앱 | 기기 비밀값이 맞으면 그 기기의 기록을 지운다 | `worker/track.js` |
| 그 밖 | 모두 | 없음 | 404 | `worker/index.js` |

사이트 출처는 `SITE_ORIGIN` 환경 변수로 바꿀 수 있고, 없으면 `https://dokhaehanip.com` 이다.

## `/kakao/token`

사이트 카카오 로그인. 카카오 Client Secret 이 필요한 단계라 브라우저 대신 Worker 가 한다. 돌려주는 것은 `id_token` 하나뿐이고 세션은 브라우저가 만든다.

- 메서드: `POST`, `OPTIONS`
- 허용 출처: 사이트. `Origin` 이 다르면 403.

### 요청

- 머리말: `Origin`(사이트와 같아야 함), `Content-Type: application/json`
- 본문: `{"code": "<카카오 인가 코드>"}`
- `code`: 문자열, `/^[A-Za-z0-9_-]{1,512}$/`
- 본문 길이 한도: 2048자
- `redirect_uri` 는 `<사이트 출처>/join/callback/` 로 카카오에 보낸다.

`OPTIONS` 는 허용 출처에 204 와 CORS 머리말(`Allow-Methods: POST, OPTIONS`, `Allow-Headers: Content-Type`, `Max-Age: 600`)을 준다.

### 응답

```
200 {"id_token": "<id_token>"}
```

모든 답에 `Cache-Control: no-store`. 오류 본문은 `{"error": "<이름>"}`.

### 오류 코드

| 코드 | 조건 |
| --- | --- |
| 400 `bad_request` | 본문이 2048자 초과, JSON 이 아님, `code` 가 없거나 형식이 틀림 |
| 400 `exchange_failed` | 카카오가 코드 교환을 거절했거나 `id_token` 이 없음 |
| 403 `forbidden` | `Origin` 이 허용 출처가 아님 |
| 405 `method_not_allowed` | `POST`, `OPTIONS` 가 아님 |
| 500 `not_configured` | 카카오 비밀값이 없음 |

### 횟수 제한

없음.

### 비밀값

`KAKAO_REST_API_KEY`, `KAKAO_CLIENT_SECRET`

## `/kakao/app`

iOS 앱 카카오 로그인. 앱의 시스템 로그인 창이 카카오 인가 뒤 여기로 오면 코드를 `id_token` 으로 바꿔 앱 주소 `dokhaehanip://auth` 로 302 로 돌려보낸다. 카카오 개발자 콘솔의 Redirect URI 에 `https://api.dokhaehanip.com/kakao/app` 이 등록돼 있어야 한다.

- 메서드: `GET`
- 허용 출처: 검사하지 않는다(브라우저 이동이라 `Origin` 이 없다).

### 요청

주소의 질의 값:

| 칸 | 규칙 |
| --- | --- |
| `state` | 필수. `/^[a-f0-9]{32}$/` |
| `code` | 카카오 인가 코드. `/^[A-Za-z0-9_-]{1,512}$/` |
| `error` | `access_denied` 이면 사용자가 취소한 것 |

### 응답

항상 `302`, `Cache-Control: no-store`, `Location: dokhaehanip://auth?<질의>`:

- 성공: `id_token=<id_token>&state=<state>`
- 사용자가 취소: `error=canceled&state=<state>`
- 코드 형식 오류, 비밀값 없음, 교환 실패: `error=failed&state=<state>`

### 오류 코드

본문 없이 상태 코드만 돌려준다.

| 코드 | 조건 |
| --- | --- |
| 400 | `state` 가 없거나 형식이 틀림 |
| 405 | `GET` 이 아님 |

### 횟수 제한

없음.

### 비밀값

`KAKAO_REST_API_KEY`, `KAKAO_CLIENT_SECRET`. 없으면 500 이 아니라 `error=failed` 로 돌려보낸다.

## `/events`

사이트 반응을 Supabase `site_events` 표에 쌓는다. 같은 방문자가 같은 지문에 다시 누르면 값과 시각을 고친다. 브라우저는 `navigator.sendBeacon`(`text/plain`)으로 보낸다.

- 메서드: `POST`
- 허용 출처: 사이트. 그 밖은 403.

### 요청

- 머리말: `Origin`(사이트와 같아야 함). 본문은 `Content-Type` 과 상관없이 글로 읽어 JSON 으로 푼다.
- 본문 길이 한도: 1024자
- 본문 칸:

| 칸 | 규칙 |
| --- | --- |
| `kind` | 필수. `topic_vote`, `lang_request`, `feedback` 중 하나 |
| `vid` | 필수. 방문자 번호 `/^[a-f0-9]{32}$/` |
| `value` | 필수 문자열(앞뒤 공백은 지운다). `topic_vote` 는 `up` 또는 `down`, `feedback` 은 `idea` 또는 `bug`, `lang_request` 는 1~20자이고 제어 문자와 `<` `>` 가 없어야 함 |
| `lang` | `kind` 가 `topic_vote` 일 때 필수. `en`, `ja`, `de` 중 하나 |
| `day` | `topic_vote` 일 때 필수. `YYYY-MM-DD`(20xx년) |
| `level` | `topic_vote` 일 때만 쓴다. `a` 또는 `b`, 다른 값이면 비운다 |
| `src` | 선택. `/^[a-z]{1,12}$/`, 틀리면 비운다 |

### 응답

```
204 (본문 없음)
```

모든 답에 `Cache-Control: no-store`. 허용 출처에서 온 요청(403 제외)에는 `Access-Control-Allow-Origin` 과 `Vary: Origin` 이 붙는다.

### 오류 코드

| 코드 | 조건 |
| --- | --- |
| 400 | 본문이 1024자 초과, JSON 이 아님, 위 값 규칙에 어긋남 |
| 403 | `Origin` 이 허용 출처가 아님 |
| 405 | `POST` 가 아님 |
| 429 | IP 마다 횟수 제한을 넘음 |
| 500 | `SUPABASE_SERVICE_ROLE_KEY` 가 없음 |
| 502 | Supabase 에 닿지 못했거나 Supabase 가 오류로 답함 |

### 횟수 제한

`EVENTS_LIMIT`: IP(`CF-Connecting-IP`)마다 60초에 120번(`worker/wrangler.jsonc`). 지역마다 따로 세는 대략의 제한이다.

### 비밀값

`SUPABASE_SERVICE_ROLE_KEY`

## `/app/stats`

iOS 앱의 익명 사용 통계를 Supabase `app_days` 표에 쌓는다. 앱이 하루 한 줄(설치 번호, 날짜)을 보내면 같은 줄을 덮어쓴다. 이름, 이메일, IP 는 남기지 않고, 받은 시각은 시 단위까지만 저장한다.

- 메서드: `POST`
- 허용 출처: 앱 `capacitor://localhost`. 그 밖은 403.

### 요청

- 머리말: `Origin: capacitor://localhost`
- 본문 길이 한도: 1024자
- 본문 칸:

| 칸 | 규칙 |
| --- | --- |
| `iid` | 필수. 설치 번호 `/^[a-f0-9]{32}$/` |
| `day` | 필수. `YYYY-MM-DD`. 서버 날짜와 2일을 넘게 다르면 버린다 |
| `ver` | 필수. 앱 버전 `/^\d{1,3}(\.\d{1,3}){1,2}$/` |
| `lang` | 선택. `en`, `ja`, `de` |
| `read_ids` | 선택. 최대 10개. 각 값은 `<언어>/20YY-MM-DD` 모양(예: `en/2026-12-01`). 중복은 합친다 |
| `drilled`, `remind` | 필수. 참/거짓 |
| `reviewed` | 필수. 0 이상 5000 이하 정수 |
| `words`, `reads` | 필수. 0 이상 100000 이하 정수 |
| `streak` | 필수. 0 이상 10000 이하 정수 |

### 응답

```
204 (본문 없음)
```

`Cache-Control: no-store` 와 `Access-Control-Allow-Origin: capacitor://localhost`.

### 오류 코드

| 코드 | 조건 |
| --- | --- |
| 400 | 본문이 1024자 초과, JSON 이 아님, 위 값 규칙에 어긋남 |
| 403 | `Origin` 이 `capacitor://localhost` 가 아님 |
| 405 | `POST` 가 아님 |
| 429 | IP 마다 횟수 제한을 넘음 |
| 500 | `SUPABASE_SERVICE_ROLE_KEY` 가 없음 |
| 502 | Supabase 에 닿지 못했거나 Supabase 가 오류로 답함 |

### 횟수 제한

`APP_LIMIT`: IP 마다 60초에 10번(`worker/wrangler.jsonc`). 앱은 하루 몇 번만 보내고 출처 머리말은 꾸밀 수 있어 낮게 둔다.

### 비밀값

`SUPABASE_SERVICE_ROLE_KEY`

## `/apple/revoke`

iOS 앱 계정 삭제 때 Sign in with Apple 토큰을 철회한다. 앱이 Apple 확인 창에서 새로 받은 인가 코드를 보내면, Worker 가 `client_secret`(ES256 JWT)으로 refresh token 을 받아 바로 철회한다.

- 메서드: `POST`
- 허용 출처: 앱 `capacitor://localhost`. 그 밖은 403.

### 요청

- 머리말: `Origin: capacitor://localhost`
- 본문: `{"code": "<Apple 인가 코드>"}`
- `code`: 문자열, `/^[A-Za-z0-9._-]{1,1024}$/`
- 본문 길이 한도: 2048자

### 응답

```
204 (본문 없음)
```

`Cache-Control: no-store` 와 `Access-Control-Allow-Origin: capacitor://localhost`.

### 오류 코드

| 코드 | 조건 |
| --- | --- |
| 400 | 본문이 2048자 초과, JSON 이 아님, `code` 가 없거나 형식이 틀림 |
| 403 | `Origin` 이 `capacitor://localhost` 가 아님 |
| 405 | `POST` 가 아님 |
| 429 | IP 마다 횟수 제한을 넘음 |
| 500 | Apple 비밀값 셋 중 하나라도 없음 |
| 502 | Apple 토큰 교환이나 철회가 실패했거나, 서명 만들기 등 중간에 예외가 남 |

### 횟수 제한

`APP_LIMIT` 를 `/app/stats` 와 함께 쓴다(`worker/wrangler.jsonc`, IP 마다 60초에 10번). 세는 열쇠는 `apple:<IP>` 라 `/app/stats` 와 횟수를 따로 센다.

### 비밀값

`APPLE_TEAM_ID`, `APPLE_KEY_ID`, `APPLE_PRIVATE_KEY`

## `/mascot`

회원별 마스코트 커스텀 설정을 읽고 저장하는 경로. 요청, 응답, 오류 코드는 [MASCOT_API.md](MASCOT_API.md) 를 본다.

## `/track`, `/track/forget`

퍼널 분석용 행동 기록(계획 `docs/funnel-analytics-plan.md`). 받는 기록 이름과 칸은 `worker/track.js` 의 허용 목록(NAMES, PROPS)뿐이고, 숫자 칸은 형을 검사한다. 출처는 사이트, iOS 앱, Android 앱 셋만 받는다. 횟수 제한은 IP 마다 분당 60번(`TRACK_LIMIT`)과 전체 분당 600번(`TRACK_ALL`)이고, 넘으면 가입과 학습 완료 같은 핵심 기록만 한 번에 5줄까지 남긴다. `identify` 줄은 로그인 토큰을 Supabase `/auth/v1/user` 로 확인한 뒤에만 계정과 잇는다. `/track/forget` 은 기기가 처음 보낸 비밀값 해시와 맞을 때만 지운다. 비밀값은 `SUPABASE_SERVICE_KEY`(Worker secret).

## 모르는 경로

위 표에 없는 경로는 메서드와 상관없이 404, 본문 `Not Found`, `Cache-Control: no-store`.

## 예약 실행(cron)

HTTP 경로가 아니다. `worker/wrangler.jsonc` 의 `triggers.crons` 세 개를 Cloudflare 가 부른다. 알림은 `SLACK_WEBHOOK_URL` 이 없으면 보내지 않고, 감시 상태는 KV `ALERTS` 에 둔다.

| cron | 시각 | 하는 일 |
| --- | --- | --- |
| `*/5 * * * *` | 5분마다 | `worker/watch.js` 의 점검. 첫 화면과 `latest.json` 이 열리는지 본다. 두 번 연속 실패하면 "안 열림"을, 다시 열리면 "복구"를 Slack 에 한 번씩 보낸다. |
| `40 23 * * *` | 매일 08:40 KST | `worker/watch.js` 의 발행 확인. 오늘 지문이 언어(`en`, `ja`, `de`)마다 `latest.json` 에 올라왔는지 보고 빠진 언어가 있으면 Slack 에 보낸다. 같은 때 `worker/appstats.js` 의 `prune` 이 보관 기간(730일, 2년)이 지난 `app_days` 줄을 지운다. 정리가 실패하면 로그에 남긴다. 같은 때 `dkh_track_prune` 이 어제 하루 요약을 남기고 보관 기간(누름 14일, 자세한 기록 30일, 나머지 90일)이 지난 행동 기록을 지운다. |
| `0 * * * *` | 매시 정각 | `worker/watch.js` 의 행동 기록 알림. 지난 한 시간의 새 오류, 오류 비율, 기록 끊김(메일 시간 7시는 9시에 함께 판정), 9시에는 어제 퍼널 단계 비율을 보고 Slack 과 `dkh_note` 에 남긴다. |

## 맺음

이 문서는 코드에서 옮겨 적은 것이다. 어긋나면 코드가 맞다. `tests/api_doc.test.mjs` 는 `worker/index.js` 의 경로가 모두 이 문서에 있는지, `MASCOT_API.md` 링크가 있는지, `worker/wrangler.jsonc` 의 cron 세 개가 그대로 적혀 있는지만 확인한다(문장 내용은 확인하지 않는다).
