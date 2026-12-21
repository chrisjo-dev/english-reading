# 마스코트 설정 API

회원별 마스코트 커스텀 설정을 읽고 저장하는 API Worker 경로. 화면은 이 문서의 범위 밖이다.

> 표 만들기와 Worker 배포는 공장이 하지 않는다. 아래 SQL 은 사용자가 Supabase SQL Editor 에서 직접 실행하고, `npx wrangler deploy` 도 직접 한다.

## 경로

`https://api.dokhaehanip.com/mascot` (코드: `worker/mascot.js`)

- 허용 출처: 사이트(`https://dokhaehanip.com`, `SITE_ORIGIN` 으로 바꿀 수 있음)와 앱(`capacitor://localhost`). 그 밖의 `Origin` 은 403.
- 메서드: `GET`, `PUT`, `OPTIONS`. 그 밖은 405.
- 인증: `Authorization: Bearer <Supabase 로그인 토큰>`. Worker 가 Supabase Auth(`/auth/v1/user`)에 물어 회원 번호(`id`)를 얻는다. 요청 본문과 주소의 값은 회원 번호로 쓰지 않는다.
- IP 마다 횟수 제한(`EVENTS_LIMIT`), 넘으면 429.
- 모든 답에 `Cache-Control: no-store`.

## 요청과 응답

### GET

```
GET /mascot
Authorization: Bearer <토큰>
```

```
200 {"prefs": {"color": "blue", "hat": "cap"}}
```

저장한 줄이 없으면 `{"prefs": {}}`.

### PUT

```
PUT /mascot
Authorization: Bearer <토큰>
Content-Type: application/json

{"prefs": {"color": "blue", "hat": "cap"}}
```

```
204 (본문 없음)
```

규칙(하나라도 어긋나면 400):

- 본문은 1024자 이하의 JSON 객체이고 `prefs` 는 배열이 아닌 객체
- 칸은 최대 8개, 칸 이름은 `/^[a-z]{1,12}$/`
- 값은 문자열이고 `/^[a-z0-9_-]{1,24}$/`
- 빈 객체 `{"prefs": {}}` 는 받는다(초기화)

### OPTIONS

허용 출처에 204. `Access-Control-Allow-Origin`(요청 출처), `Access-Control-Allow-Methods: GET, PUT, OPTIONS`, `Access-Control-Allow-Headers: Authorization, Content-Type`.

## 오류 코드

| 코드 | 뜻 |
| --- | --- |
| 400 | PUT 본문이 규칙에 어긋남 |
| 401 | `Authorization` 없음, 토큰이 틀림, 확인 응답의 `id` 가 uuid 아님 |
| 403 | 허용하지 않은 `Origin` |
| 405 | `GET`, `PUT`, `OPTIONS` 가 아닌 메서드 |
| 429 | IP 횟수 초과 |
| 500 | Worker 에 `SUPABASE_SERVICE_ROLE_KEY` 없음 |
| 502 | Supabase 호출이 실패하거나 던짐 |

## 표 SQL (사용자가 직접 실행)

```sql
create table public.mascot_prefs (
  user_id uuid primary key,
  prefs jsonb not null default '{}',
  at timestamptz not null default now()
);

-- RLS 를 켜고 정책을 만들지 않는다. 브라우저 역할(anon, authenticated)에는 권한이 없고, Worker 의 서비스 키만 쓴다.
alter table public.mascot_prefs enable row level security;
revoke all on public.mascot_prefs from anon, authenticated;
```

비밀값은 `npx wrangler secret put SUPABASE_SERVICE_ROLE_KEY` (이미 events 가 쓰는 값과 같다).
