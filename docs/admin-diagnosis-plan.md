# 독해한입 운영 화면 "진단" 지표 정의서 1판 (2026-12-23)

사용자 원문: "그리고 리텐션 수치도 중요하고 마케팅 요소로 그로스마케팅을 봐야해. 그리고 내가 이걸 가지고 어디가 문제구나, 어디서 리텐션이 떨어지는구나 어디에서 고쳐야하는구나를 파악할 수 있어야해", "그리고 어떤 언어가 유입이 많은지, (학습할 언어) 들어오는 어떤유저인지 등등"

목적: 운영 화면(`/admin/`)에 "진단"을 더하기 전에 숫자의 뜻을 하나로 정한다. 이 문서가 다음 단계(목업, DB 함수, 화면)의 기준이다. 코드는 이 문서에서 고치지 않는다.

이어 쓰는 약속(`docs/funnel-analytics-plan.md` 2절, 7절, 9절 그대로):
- **사람 = 기기.** 웹 `dkh-vid`, 앱 `iid`. 회원은 잇기 표(`dkh_identity`)로 묶인 기기들을 한 사람으로 센다(`dkh_ev.person`).
- **날짜는 한국 시간.** `(at at time zone 'Asia/Seoul')::date`.
- **운영자, 시험, 봇은 뺀다.** `dkh_ev` 보기(`flags` 에 op, test, bot 이 없는 줄)만 읽는다.
- 화면 위에 "기기 기준, 운영자와 시험과 봇 뺌"을 적는다(11절 공통).

## 1. 지금 있는 것과 빠진 것

| 무엇 | 지금 있는 곳 | 진단에 모자란 점 |
|---|---|---|
| 재방문 표 | `admin_cohort(p_app, p_weeks)`(`0013_funnel_track.sql` 370줄), 화면 A05 | 첫 방문 주마다 D1, 7일 안, 30일 안 세 숫자뿐. 웹과 앱만 나누고 유입, 언어, 수준 같은 고르기를 받지 않는다. 곡선(3일, 14일)이 없다 |
| 재방문의 "아직" | `admin_cohort` 의 `max(d0) + N < today` | 주 묶음에만 맞다. 유입이나 언어로 나눈 묶음에는 쓸 규칙이 없다 |
| 새 사람 판정 | `admin_cohort` 는 보관된 기록 중 가장 이른 날을 0일로 둔다 | `visit` 은 90일만 남는다(계획 9절). 90일 넘게 다닌 사람이 새 사람으로 다시 잡힌다. 앱은 수집 전에 깐 기기도 첫 `app_open` 날이 0일이 된다 |
| 사람마다의 속성 | `dkh_people(p_from, p_to, p_kind)` 105줄: 유입(`src`), 캠페인, 기기 종류, 앱 안 브라우저, 첫 지문 수준, 언어, 화면, 앱 버전 | 들어온 사이트(`ref_host`)와 첫 페이지(`land`)가 없다. 기간 안 첫 방문 기준이라 0일 기준과 다를 수 있다 |
| 고르기 | `dkh_pick(p_from, p_to, p_f)` 129줄: surface, lang, level, src, campaign | 재방문 함수가 이것을 쓰지 않는다 |
| 나눠 보기 | `admin_funnel_by(p_kind, p_dim, ...)` 201줄: 들어옴, 읽음, 마지막 단계 | 재방문 칸이 없다. 사람 수가 적은 묶음을 걸러 내지 않는다 |
| 첫날 행동과 재방문 | `admin_app_extra` 236줄: 앱 알림 켬과 안 켬의 D1, 7일 | 앱 알림 하나뿐. 웹의 지문 읽음, 학습, 가입과 재방문의 관계를 못 본다. 0일이 아니라 첫 실행 시각부터 24시간 단위라 `admin_cohort` 와 날짜 기준이 다르다 |
| 유입 재료 | `assets/track.js` 84~120줄. `visit` 에 `utm`(source, medium, campaign, content, term), `ref_host`, `land`, `first`(`ref_host`, `land`, `d`, `utm_source`, `utm_campaign`) | 재료는 있다. `src` 는 Worker `srcOf`(`worker/track.js` 63~73줄)가 정한다. `first.d` 는 `toISOString()` 이라 UTC 날짜다 |
| 광고비 | 없음 | 캠페인별 비용을 넣을 곳이 없어 한 명당 비용을 못 낸다 |
| 화면 고르기 | `admin/admin.js` 15줄 `S`(days, surface, src, lang, level), 22줄 `filt()` | A05 는 `admin_cohort` 를 부를 때 `filt()` 를 넘기지 않는다(157줄) |
| 고칠 곳 | 없음 | 어느 묶음이 얼마나 손해인지 한 숫자로 줄 세우는 규칙이 없다 |

정리: 유입과 언어 재료, 사람 묶기, 빼는 규칙은 다 있다. 빠진 것은 (1) 0일 기준으로 나눠 본 재방문, (2) 첫날 행동과 재방문의 비교, (3) 광고비, (4) 고칠 곳을 고르는 규칙이다.

## 2. 리텐션 정의

**방문으로 보는 기록**(`admin_cohort` 와 같다):
- 웹: `surface = 'web'` 이고 `name = 'visit'`.
- 앱: `surface <> 'web'` 이고 `name in ('app_first_open', 'app_open')`.
- 합쳐 보기(`all`): 위 둘을 모두. 회원은 웹과 앱 기기가 한 사람이므로 어느 쪽으로 와도 그 사람의 방문이다.

**0일** = 그 사람의 첫 방문(웹 `visit`, 앱 `app_first_open`) 기록의 한국 날짜. 회원은 묶인 기기 가운데 가장 이른 것.

**새 사람만 센다**(1절의 빈틈 메움):
- 웹: 0일의 `visit.props.first.d` 가 0일보다 이틀 넘게 앞서면 수집 기록이 지워진 옛 사람이므로 뺀다(`first.d` 는 UTC 날짜라 하루 차이는 봐준다).
- 앱: 가장 이른 앱 기록이 `app_first_open` 이 아니면(수집 전 설치) 뺀다.
- 오늘(한국 날짜) 처음 온 사람은 0일이 다 지나지 않았으므로 뺀다. 진단 화면의 기간 끝은 늘 어제까지로 자른다.

**N일째 다시 옴** = 0일 + N 날짜에 방문 기록이 하나라도 있음. 같은 방문이 자정을 넘겨 이어져도(30분 규칙으로 새 `visit` 이 안 생김) 다음 날 방문으로 세지 않는다.

두 가지 리텐션:

| 이름 | 뜻 | 화면 표기 | 쓰는 곳 |
|---|---|---|---|
| N일 리텐션 | **정확히 N일째** 다시 온 사람 / 창이 지난 사람 | "N일" | 곡선 |
| N일 안 리텐션 | **1일째부터 N일째 사이 한 번이라도** 다시 온 사람 / 창이 지난 사람 | "N일 안" | 성적표의 7일, 30일 칸 |

- 1일 리텐션과 1일 안 리텐션은 같다(지금 A05 의 "다음 날"). N일 안은 N일보다 늘 크거나 같다.
- 곡선 점: **0, 1, 3, 7, 14, 30일.** 0일은 정의상 100%이고 사람 수를 보이는 자리다. 곡선은 N일 리텐션 한 줄과 N일 안 리텐션 한 줄을 겹쳐 그린다.
- 성적표 칸의 "1일"은 1일 리텐션, "7일"은 7일 안 리텐션이다(`admin_cohort` 의 d1, d7 과 같은 뜻).

**"아직"**:
- 한 사람의 N일 창이 지났다 = `0일 + N < 오늘`(한국 날짜). `admin_cohort` 와 같은 부등호다.
- 분모는 **창이 지난 사람만** 센다. 창이 안 지난 사람은 분모와 분자에서 모두 뺀다.
- 창이 지난 사람이 0명이면 숫자 대신 "아직". 1명 이상이지만 3절의 최소 사람 수보다 적으면 숫자 옆에 "적음"을 달고 비교에서 뺀다.
- 주 묶음 표(A05 의 지금 표)는 지금처럼 `max(d0) + N < 오늘` 로 묶음 전체가 지나야 숫자를 낸다. 진단의 나눠 본 표는 위의 사람 단위 규칙을 쓴다. 두 규칙 모두 "창이 다 지난 사람만 센다"는 같은 뜻이다.

**기간 고르기**: 진단 화면의 기간은 "0일이 그 기간 안에 든 사람"을 고른다. 재방문은 기간 끝 뒤의 기록도 오늘까지 모두 본다(퍼널은 기간 안 기록만 보는 것과 다르다).

**비율 표기**: 정수 %로 반올림(Postgres `round`, 0.5는 올림). 고칠 곳 점수 계산에는 반올림 전 값을 쓴다.

## 3. 나눠 보는 기준

모든 기준은 **0일의 첫 방문 기록**(웹은 그 `visit`, 앱은 그 `app_first_open`)과 그 사람의 기록에서 정한다. 합쳐 보기(`all`)는 웹과 앱 가운데 이른 쪽 기록에서 정한다. 웹 표는 웹 기록만, 앱 표는 앱 기록만 본다.

| 기준(`p_dim`) | 화면 이름 | 값 정하는 법 | 값이 없을 때 |
|---|---|---|---|
| `src` | 유입 묶음 | 0일 `visit.props.src`(Worker `srcOf`: search, ad, mail, social, direct). 앱은 `app` | 웹 `direct` |
| `campaign` | utm 캠페인 | 0일 `visit.props.utm.campaign` | "(없음)" |
| `ref_host` | 들어온 사이트 | 0일 `visit.props.first.ref_host`(첫 방문의 ref_host), 비었으면 그 visit 의 `ref_host`. 앞의 `www.`, `m.` 을 떼고 소문자 | "(없음)" |
| `land` | 첫 페이지 | 0일 `visit.props.first.land`, 비었으면 `land`. 경로를 종류로 묶는다: `/` 첫 화면, `/<lang>/YYYY-MM-DD/` 지문, `/<lang>/archive/` 지난 지문, `/<lang>/review/` 주간 복습, `/join/`, `/login/` 가입, `/me/` 마이페이지, 그 밖 | "그 밖" |
| `surface` | 플랫폼 | 0일 기록의 `surface`: web, ios, android | 없음(늘 있음) |
| `lang` | 언어 | 그 사람의 첫 `passage_open` 의 `lang`(학습할 언어), 없으면 0일 기록의 `lang` | "(안 고름)" |
| `level` | 수준 | 그 사람의 첫 `passage_open` 의 `props.level`: a 기초, b 중급 | "(안 고름)" |
| `lang_level` | 언어와 수준 | `lang` 과 `level` 을 이어 붙임(en-a 등). 6절 아래 표에만 | "(안 고름)" |

- 언어와 수준은 0일 뒤의 첫 지문까지 본다(0일에 지문을 안 연 사람도 다음 날 고른 언어로 묶인다). 같은 사람이 언어를 바꿔도 처음 것 하나로 센다. `dkh_people` 의 `coalesce(l.lang, v.lang)` 과 같은 순서다.
- 회원 묶음은 가장 이른 기기의 0일 기록으로 정한다(계획 7절 "첫 유입은 가장 이른 기기 것").
- 고르기(`p_f`)는 지금 `dkh_pick` 의 다섯 칸(surface, lang, level, src, campaign)에 `ref_host`, `land` 를 더한 일곱 칸이다. 화면 위 고르기(`S`)를 그대로 넘긴다.

**작은 묶음 빼기**:
- 최소 사람 수 `p_min` 기본 **30명**. 칸마다 그 칸의 분모(창이 지난 사람)로 판정한다. 들어옴이 40명이라도 7일 창이 지난 사람이 25명이면 7일 칸만 "적음"이다.
- "적음" 칸은 숫자를 회색으로 보이되 평균 대비 색, 정렬 위쪽 자리, 7절 고칠 곳 후보에서 뺀다.
- 한 기준의 값이 50개를 넘으면 사람 수 순 위 49개만 두고 나머지는 "그 밖" 한 줄로 합친다(`ref_host`, `campaign` 대비).
- 시험에서는 `p_min` 을 낮춰 부른다(9절).

## 4. 첫날 행동별 리텐션

"첫날 무엇을 한 사람이 남는가"를 본다. 첫날 = 0일(한국 날짜) 하루. 화면 하나(웹, 앱, 합쳐 보기)를 고르면 그 화면의 기록만 본다.

| 행동(`act`) | 화면 이름 | 기록 이름(0일 안에 하나라도) | 쓰는 화면 |
|---|---|---|---|
| `read` | 지문 끝까지 읽음 | `passage_done`(계획 2절 정의: 마지막 문장 보임과 20초, 또는 `listen_done`) | 웹, 앱 |
| `study` | 학습 | `drill_done`, `quiz_done`, `note_write` 중 하나(계획 2절 "학습함") | 웹, 앱 |
| `remind` | 알림 켬 | `remind_on` | 앱만. 웹 표에는 이 줄이 없다 |
| `signup` | 가입 | `signup` | 웹, 앱 |

**비교 방법**:
- 행동마다 두 줄: 한 사람, 안 한 사람. 칸은 사람 수, 1일, 3일 안, 7일 안, 30일 안 리텐션(분모는 2절대로 창이 지난 사람).
- **차이(%p)** = 한 사람 리텐션 − 안 한 사람 리텐션. 7일 안 차이를 굵게 보인다. 이 값이 7절의 "행동 효과"다.
- 두 줄 중 하나라도 그 칸 분모가 최소 사람 수보다 적으면 차이를 비우고 "적음".
- 행동은 서로 겹친다(읽고 학습한 사람은 두 행동 모두 "한 사람"). 행동끼리 차이를 더하지 않는다.
- 화면 아래에 "함께 나타난 것이지 원인이라는 뜻은 아님"을 적는다. 원인을 확인하는 것은 고친 뒤 A11 바뀐 시점 전후 비교다.
- 지금 `admin_app_extra` 의 알림 켬 재방문(24시간 단위)은 A02 에 그대로 두고, 진단은 이 절의 날짜 기준을 쓴다. 둘이 다를 수 있음을 A02 아래에 적는다.

## 5. 유입 성적표

어디서 온 사람이 남는지, 돈 쓴 곳이 값을 하는지 본다. 기본 기준은 유입 묶음(`src`). 위 단추로 캠페인, 들어온 사이트, 첫 페이지, 플랫폼으로 바꾼다.

| 열 | 뜻 |
|---|---|
| 값 | 기준의 값(검색, 광고, 메일, SNS, 직접, 앱. `admin.js` 의 `SRC` 이름) |
| 들어옴 | 0일이 기간 안인 새 사람 수(2절) |
| 지문 읽음 | 0일에 `passage_done` 한 사람 수와 들어옴 대비 % |
| 가입 | 0일에 `signup` 한 사람 수와 % |
| 1일 | 1일 리텐션 %(분모 n 을 작게) |
| 7일 | 7일 안 리텐션 %(분모 n 을 작게) |
| 광고비 | 그 값에 손으로 넣은 광고비 합(원). 없으면 빈칸 |
| 한 명당 비용 | 광고비 / 들어옴(원). 옆에 가입 한 명당(광고비 / 가입) |

- 지문 읽음과 가입은 0일 하루만 본다. 창 길이가 모두 같아 최근 묶음과 오래된 묶음을 공정하게 견줄 수 있다. 0일 뒤의 가입은 A04 가입 안에서 본다.
- 맨 위에 **전체** 줄(고른 화면의 모든 새 사람). 다른 줄의 비율이 전체보다 5%p 넘게 낮으면 산호색, 높으면 파랑 글씨. "적음" 칸은 색을 칠하지 않는다.
- **광고비 손 입력**: 새 표 `dkh_spend(campaign, from_day, to_day, won)`. 캠페인 값(`utm_campaign`)과 쓴 기간, 금액을 넣는다. 기간이 고른 기간과 일부만 겹치면 날짜 수로 나눠 겹친 만큼만 더한다. 캠페인 기준에서는 그 캠페인 줄에, 유입 묶음 기준에서는 그 캠페인 사람이 가장 많이 든 `src` 줄에 더한다. 다른 기준(사이트, 첫 페이지, 플랫폼)에는 광고비 열을 보이지 않는다.
- **정렬**: 기본은 들어옴 많은 순. "적음"인 줄은 아래로 내린다. 열 머리를 누르면 그 열로 다시 줄 세운다. 같으면 값 이름 순.
- CSV 받기는 지금 `P()`, `T()` 틀 그대로.

## 6. 언어별 성적표

어떤 언어로 많이 들어오고 그 사람들이 어떤 사람인지 본다. 기본 화면은 합쳐 보기(`all`, 웹과 앱 모두)이고 웹, 앱으로 바꿀 수 있다.

| 열 | 뜻 |
|---|---|
| 언어 | en 영어, ja 일본어, de 독일어, (안 고름) |
| 들어옴, 지문 읽음, 가입, 1일, 7일 | 5절과 같은 정의 |
| 광고비, 한 명당 비용 | 그 언어 사람이 가장 많이 든 캠페인의 광고비를 5절 규칙으로 더한다. 캠페인 이름이 언어를 담지 않아도 사람 수로 나눈다(캠페인 광고비 x 그 언어 사람 / 그 캠페인 사람) |
| 주 유입 | 그 언어 사람 중 가장 많은 `src` 와 그 비율(예: "검색 62%") |
| 앱 비율 | 0일 기록이 ios, android 인 사람 / 들어옴(합쳐 보기에서만) |
| 기초 비율 | 수준 a 인 사람 / 수준을 고른 사람 |

- 아래에 언어와 수준 표(`lang_level`, en-a, en-b, ja-a, ja-b, de-a, de-b)를 같은 열로 하나 더 둔다.
- **정렬**: 들어옴 많은 순. 같으면 en, ja, de, (안 고름) 순. "적음"인 줄은 아래로.
- 언어마다 줄을 누르면 5절 유입 성적표가 그 언어로 고른 채 열린다(`p_f.lang`).

## 7. 고칠 곳 고르는 규칙

진단 화면 맨 위에 "고칠 곳 3개"를 숫자로 고른다. 점수의 단위는 모두 **"7일 안에 더 남았을 사람 수"** 다. 그래서 리텐션이 낮은 묶음과 첫날 행동이 모자란 묶음을 한 줄에 세울 수 있다.

**후보**: 3절 기준(유입 묶음, 캠페인, 들어온 사이트, 첫 페이지, 플랫폼, 언어, 수준)의 값 하나하나. 다음은 후보가 아니다.
- "(없음)", "(안 고름)", "그 밖" 값(가리킬 곳이 없다)
- 값이 하나뿐인 기준(그 값이 곧 전체)
- 그 칸 분모가 최소 사람 수보다 적은 칸

**점수**(묶음 g, 같은 화면의 전체 평균 avg, 반올림 전 비율):
1. 리텐션 칸: `점수 = (avg 7일 안 − g 7일 안) / 100 x g 의 7일 창이 지난 사람 수`
2. 첫날 행동 칸(지문 읽음, 학습, 앱이면 알림 켬, 가입): `점수 = (avg 행동 비율 − g 행동 비율) / 100 x g 의 들어옴 x 행동 효과 / 100`. 행동 효과 = 4절의 그 행동 7일 안 차이(%p, 전체 기준). 차이가 0 이하이거나 "적음"이면 그 행동 칸은 후보가 아니다.
- g 가 평균보다 낮을 때만 센다. 차이가 **3%p 미만**이면 우연으로 보고 뺀다.
- 한 묶음 값에서는 점수가 가장 큰 칸 하나만 남긴다.

**고르기**:
1. 점수 큰 순으로 줄 세운다. 같으면 사람 수 많은 쪽, 그래도 같으면 3절 기준 순서(유입 묶음, 캠페인, 들어온 사이트, 첫 페이지, 플랫폼, 언어, 수준).
2. 위에서부터 고르되, 이미 고른 후보 하나와 사람이 **절반 넘게** 겹치면(겹친 사람 / 이 후보 사람 > 0.5) 건너뛴다. 같은 사람들이 "SNS", "그 캠페인", "일본어"로 세 번 나오는 것을 막는다.
3. 세 개를 채우거나 후보가 떨어지면 멈춘다. 후보가 없으면 "지금은 평균보다 뚜렷이 낮은 곳이 없어요".

**보이는 법**: 한 줄에 "어디(기준과 값), 무엇이(칸), 얼마나(묶음 값 대 평균), 점수(명)" 그리고 볼 화면 링크.

| 낮은 칸 | 볼 화면 |
|---|---|
| 지문 읽음 | A01 웹 퍼널(같은 고르기로 2단계와 3단계 사이), A03 지문별, 첫 페이지면 A06 누른 곳 |
| 학습 | A01 4단계, A03 문제 정답률 |
| 가입 | A04 가입 안 |
| 알림 켬 | A02 앱 퍼널 곁들이 |
| 7일 안 리텐션 | A09 그 묶음의 떠난 사람 여정, A07 메일(메일 유입이면) |

**예시 1(리텐션 칸)**: 웹, 전체 7일 안 리텐션 20%. 유입 묶음 SNS 는 7일 창이 지난 사람 400명, 7일 안 11%. 검색은 1,200명, 18%.
- SNS: (20 − 11) / 100 x 400 = **36명**
- 검색: (20 − 18) / 100 x 1,200 = 24명이지만 차이 2%p 가 3%p 미만이라 후보가 아니다.
- 뜻: SNS 로 온 사람이 평균만큼 남았다면 7일 안에 36명이 더 남았다.

**예시 2(첫날 행동 칸)**: 웹, 전체 0일 지문 읽음 35%. 4절에서 첫날 읽은 사람의 7일 안 30%, 안 읽은 사람 10%, 행동 효과 20%p. 첫 페이지 "첫 화면(`/`)" 묶음은 들어옴 1,000명, 0일 지문 읽음 15%, 7일 안 19%(창 지난 사람 800명, 전체 20%).
- 지문 읽음 칸: (35 − 15) / 100 x 1,000 x 20 / 100 = 0.2 x 1,000 x 0.2 = **40명**
- 리텐션 칸: (20 − 19) = 1%p 라 3%p 미만, 후보 아님
- 이 묶음의 점수는 40명(지문 읽음). 예시 1의 SNS 36명보다 위에 선다. 뜻: 첫 화면으로 들어온 사람을 지문까지 데려가는 것이 SNS 사람을 붙잡는 것보다 조금 더 크다. 둘이 사람을 절반 넘게 나누지 않으면 둘 다 고른다.

## 8. 필요한 DB 함수

모두 새 마이그레이션(0013 다음 번호)에 넣고, `language plpgsql stable security definer set search_path = ''` 이며, **모두 첫 줄에서 `perform public.dkh_need_admin();` 을 부른다.** 운영자가 아니면 `42501` 로 거절한다. `dkh_need_admin()` 은 `auth.uid()` 를 보므로 운영자 함수 안에서 도우미를 불러도 같은 운영자로 판정된다. 모두 `revoke all ... from public, anon` 하고, `admin_*` 만 `authenticated` 에 `grant execute` 한다(도우미 `dkh_*` 는 `authenticated` 에도 주지 않는다). 쓰기는 `admin_spend_add` 하나뿐이고 나머지는 읽기 전용이다.

`p_kind` 는 `dkh_people` 과 같은 'web', 'app', 'all'. `p_from`, `p_to` 는 0일의 한국 날짜(`date`, 둘 다 포함, `p_to` 는 어제를 넘으면 어제로 자른다). `p_f` 는 3절 일곱 칸. `p_min` 은 3절 최소 사람 수.

| 함수 | 인자 | 돌려주는 열 | 쓰는 절 |
|---|---|---|---|
| `dkh_retain_base` | `p_kind text, p_from date, p_to date, p_f jsonb default '{}'` | `person text, d0 date, surface text, src text, campaign text, ref_host text, land text, lang text, level text, read boolean, study boolean, remind boolean, signup boolean, r1 boolean, r3 boolean, r7 boolean, r14 boolean, r30 boolean, w3 boolean, w7 boolean, w14 boolean, w30 boolean, open_days int` | 도우미. 사람마다 한 줄. `rN` 은 정확히 N일째, `wN` 은 N일 안, `open_days` = 오늘 − d0 − 1(창이 지난 가장 큰 N) |
| `admin_retention_curve` | `p_kind text, p_from date, p_to date, p_f jsonb default '{}', p_min int default 30` | `day int, n bigint, back bigint, pct numeric, within_back bigint, within_pct numeric, small boolean` | 2절. day 는 0, 1, 3, 7, 14, 30. `n` = 창이 지난 사람, n 이 0 이면 pct 는 null("아직") |
| `admin_retention_by` | `p_kind text, p_dim text, p_from date, p_to date, p_f jsonb default '{}', p_min int default 30` | `val text, entered bigint, read_n bigint, signup_n bigint, d1_n bigint, d1_pct numeric, d7_n bigint, d7_pct numeric, spend bigint, cost_per bigint, cost_per_signup bigint, small boolean` | 3, 5절. `p_dim` 은 3절 표의 여덟 값이 아니면 `22023` 으로 거절. `d1_n`, `d7_n` 은 분모. 첫 줄 `val = '(전체)'` |
| `admin_retention_first_day` | `p_kind text, p_from date, p_to date, p_f jsonb default '{}', p_min int default 30` | `act text, did boolean, n bigint, d1_pct numeric, w3_pct numeric, w7_pct numeric, w30_pct numeric, w7_n bigint, gap7 numeric, small boolean` | 4절. `act` 는 read, study, signup(앱과 합쳐 보기면 remind 도). `gap7` 은 did = true 줄에만 |
| `admin_lang_card` | `p_kind text, p_from date, p_to date, p_split_level boolean default false, p_min int default 30` | `lang text, level text, entered bigint, read_n bigint, signup_n bigint, d1_pct numeric, d7_pct numeric, spend bigint, cost_per bigint, top_src text, top_src_pct numeric, app_pct numeric, basic_pct numeric, small boolean` | 6절. `p_split_level` 이 참이면 언어와 수준 줄 |
| `admin_fix_top` | `p_kind text, p_from date, p_to date, p_min int default 30, p_n int default 3` | `rank int, dim text, val text, metric text, people bigint, g_pct numeric, avg_pct numeric, effect numeric, score numeric, skipped_by text` | 7절. 후보 전부를 점수 순으로 돌려주고 고른 것만 `rank` 1~3, 겹쳐서 건너뛴 것은 `skipped_by` 에 먼저 고른 후보 이름 |
| `admin_spend` | `p_from date, p_to date` | `id bigint, campaign text, from_day date, to_day date, won bigint, at timestamptz` | 5절 광고비 목록 |
| `admin_spend_add` | `p_campaign text, p_from date, p_to date, p_won bigint` | `bigint`(새 줄 id) | 5절 손 입력. `p_won` 0 이상, `p_from <= p_to`, 캠페인 60자 이하(`track.js` 의 utm 자르기와 같음) |

- 새 표 `dkh_spend(id bigserial, campaign text, from_day date, to_day date, won bigint, at timestamptz default now(), by uuid)`. `dkh_note` 처럼 anon, authenticated 에 표 권한을 주지 않는다.
- `dkh_retain_base` 는 다른 진단 함수 모두가 부르는 한 곳이다. 2절의 새 사람 판정과 3절의 값 정하는 법은 여기에만 둔다.
- `admin_cohort` 는 지금 화면(A05)이 쓰므로 고치지 않고 그대로 둔다. 9절 시험에서 같은 자료로 `admin_cohort` 의 d1 과 `admin_retention_curve` 의 1일이 같은 주 묶음에서 맞는지 본다(새 사람 판정으로 빠진 사람이 없을 때).
- Worker 와 cron 은 이 함수들을 부르지 않는다(알림은 계획 11절 그대로).

## 9. 시험 자료와 기대값

오늘(한국 날짜)을 T 로 둔다. 시험은 `p_kind`, `p_from = T−60`, `p_to = T−1`, **`p_min = 2`**(자료가 작아서)로 부른다. 별 말이 없으면 0일은 T−40, 모든 시각은 한국 시간 낮 12시다.

**웹 기기 13개**(센 사람 9, 뺄 것 4):

| 기기 | 0일 | 0일 visit 유입 | src | 첫 페이지 | 첫 지문 | 0일 행동 | 다시 온 날(visit) |
|---|---|---|---|---|---|---|---|
| w1 | T−40 00:30 KST(UTC로는 전날) | ref `www.google.com` | search | 지문 | en a | passage_done, drill_done | 1, 3, 7 |
| w2 | T−40 | ref `google.com` | search | 지문 | en b | passage_done | 1, 14 |
| w3 | T−40 23:40 | ref `search.naver.com` | search | 첫 화면 | en a(열기만) | 없음. 다음 날 00:05 에 같은 방문의 page_view | 2 |
| w4 | T−40 | utm instagram, campaign winter, ref 없음 | social | 첫 화면 | ja a(열기만) | 없음 | 없음 |
| w5 | T−40 | utm instagram, winter | social | 지문 | ja a | passage_done | 30 |
| w6 | T−40 | utm instagram, winter | social | 첫 화면 | ja b(열기만) | signup(회원 U, 앱 i3 와 묶임) | 1, 7 |
| w7 | T−40 | 없음 | direct | 지문 | de a | passage_done, quiz_done | 1, 3, 7, 14, 30 |
| w8 | T−40 | 없음 | direct | 첫 화면 | 없음 | 없음 | 없음 |
| w9 | T−5 | ref `google.com` | search | 지문 | en a | passage_done | 1, 3 |
| w10 | T−40 | | | | | `flags` op(운영자) | 1 |
| w11 | T−40 | | | | | `flags` bot | 1 |
| w12 | T−40 이 보관된 첫 visit, `first.d` = T−120 | | | | | 옛 사람 | 1 |
| w13 | T | | | | | 오늘 처음 | |

**앱 설치 5개**(센 사람 4, 뺄 것 1):

| 기기 | 플랫폼 | 0일 | 첫 지문 | 0일 행동 | 다시 온 날(app_open) |
|---|---|---|---|---|---|
| i1 | ios | T−40 app_first_open | en a | passage_done, remind_on | 1, 7 |
| i2 | android | T−40 | ja b | 없음 | 3 |
| i3 | ios | T−40, 회원 U(w6 과 묶임) | de a | passage_done, drill_done, remind_on | 1, 3, 7, 14, 30 |
| i4 | android | T−3 | en b | 없음 | 1 |
| i5 | ios | 첫 기록이 T−40 app_open(app_first_open 없음) | | 수집 전 설치 | 1 |

광고비: `dkh_spend('winter', T−45, T−36, 90000)`. 고른 기간(T−60~T−1)에 다 들어 90,000원.

**기대값 1. 웹 곡선**(`admin_retention_curve('web', ...)`). w9 는 7일 창부터 안 지남(T−5+7 = T+2).

| day | n | back | pct | within_back | within_pct | 손계산 |
|---|---|---|---|---|---|---|
| 0 | 9 | 9 | 100 | 9 | 100 | w1~w9 |
| 1 | 9 | 5 | 56 | 5 | 56 | w1, w2, w6, w7, w9. w3 의 자정 넘은 page_view 는 안 셈 |
| 3 | 9 | 3 | 33 | 6 | 67 | 정확히 3일: w1, w7, w9. 3일 안: 더해 w2, w3, w6 |
| 7 | 8 | 3 | 38 | 5 | 63 | w1, w6, w7(3/8 = 37.5). 7일 안: w1, w2, w3, w6, w7(5/8 = 62.5) |
| 14 | 8 | 2 | 25 | 5 | 63 | w2, w7. 14일 안은 7일 안과 같은 다섯 |
| 30 | 8 | 2 | 25 | 6 | 75 | w5, w7. 30일 안: 더해 w5 |

w10(운영자), w11(봇), w12(옛 사람), w13(오늘) 이 하나라도 들어가면 day 0 의 n 이 9가 아니다.

**기대값 2. 웹 첫날 행동**(`admin_retention_first_day('web', ...)`)

| act | did | n | d1_pct | w7_n | w7_pct | gap7 |
|---|---|---|---|---|---|---|
| read | true | 5 | 80(w1, w2, w7, w9) | 4 | 75(w1, w2, w7) | 25 |
| read | false | 4 | 25(w6) | 4 | 50(w3, w6) | |
| study | true | 2 | 100 | 2 | 100 | 50 |
| study | false | 7 | 43(3/7) | 6 | 50(w2, w3, w6) | |
| signup | true | 1 | 100 | 1 | 100 | null, small |
| signup | false | 8 | 50(4/8) | 7 | 57(w1, w2, w3, w7) | |

웹 표에 remind 줄이 없어야 한다.

**기대값 3. 웹 유입 성적표**(`admin_retention_by('web', 'src', ...)`)

| val | entered | read_n | signup_n | d1_n | d1_pct | d7_n | d7_pct | spend | cost_per | cost_per_signup |
|---|---|---|---|---|---|---|---|---|---|---|
| (전체) | 9 | 5 | 1 | 9 | 56 | 8 | 63 | 90000 | 10000 | 90000 |
| search | 4 | 3 | 0 | 4 | 75 | 3 | 100 | | | |
| social | 3 | 1 | 1 | 3 | 33 | 3 | 33 | 90000 | 30000 | 90000 |
| direct | 2 | 1 | 0 | 2 | 50 | 2 | 50 | | | |

같은 자료의 다른 기준: `campaign` 은 winter 3명, (없음) 6명(d7 80%, w1, w2, w3, w7 / 5). `ref_host` 는 google.com 3명(w1 의 `www.` 을 뗌), search.naver.com 1명(small), (없음) 5명. `land` 는 지문 5명(read 100%), 첫 화면 4명(read 0%, d7 50%).

**기대값 4. 웹 언어 성적표**(`admin_lang_card('web', ...)`)

| lang | entered | read_n | signup_n | d1_pct | d7_pct | top_src | top_src_pct | basic_pct | small |
|---|---|---|---|---|---|---|---|---|---|
| en | 4 | 3 | 0 | 75 | 100 | search | 100 | 75(w1, w3, w9 / 4) | false |
| ja | 3 | 1 | 1 | 33 | 33 | social | 100 | 67(w4, w5 / 3) | false |
| de | 1 | 1 | 0 | 100 | 100 | direct | 100 | 100 | true |
| (안 고름) | 1 | 0 | 0 | 0 | 0 | direct | 100 | null | true |

**기대값 5. 웹 고칠 곳**(`admin_fix_top('web', ...)`). 평균: 7일 안 62.5%, 지문 읽음 5/9 = 55.6%, 학습 2/9 = 22.2%. 행동 효과: 읽음 25, 학습 50, 가입은 small 이라 후보 아님. 묶음마다 가장 큰 칸만:

| 후보 | 가장 큰 칸 | 계산 | 점수 | 결과 |
|---|---|---|---|---|
| 유입 묶음 social | 7일 안 | (62.5 − 33.3) / 100 x 3 | 0.875 | **1위** |
| 캠페인 winter | 7일 안 | 같음 | 0.875 | social 과 3/3 겹침, 건너뜀 |
| 언어 ja | 7일 안 | 같음 | 0.875 | social 과 3/3 겹침, 건너뜀 |
| 첫 페이지 첫 화면 | 지문 읽음 | (55.6 − 0) / 100 x 4 x 25 / 100 | 0.556 | **2위**(social 과 w4, w6 = 2/4, 절반 넘지 않음) |
| 유입 묶음 direct | 7일 안 | (62.5 − 50) / 100 x 2 | 0.25 | **3위**(첫 화면과 w8 = 1/2) |
| 수준 b | 학습 | (22.2 − 0) / 100 x 2 x 50 / 100 | 0.222 | 4위, 세 개가 차서 안 고름 |

후보가 아니어야 하는 것: 들어온 사이트 (없음) 5명(값이 "(없음)"), 수준 a(7일 안 60%, 차이 2.5%p 로 3%p 미만), search.naver.com 과 de(1명, small), 캠페인 (없음).

**기대값 6. 앱 곡선과 알림**(`'app'`). i4 는 3일 창부터 안 지남(T−3+3 = T).

| day | n | pct | within_pct |
|---|---|---|---|
| 0 | 4 | 100 | 100 |
| 1 | 4 | 75(i1, i3, i4) | 75 |
| 3 | 3 | 67(i2, i3) | 100(i1, i2, i3) |
| 7 | 3 | 67(i1, i3) | 100 |
| 14 | 3 | 33(i3) | 100 |
| 30 | 3 | 33(i3) | 100 |

첫날 행동 remind: 켬 2명(i1, i3) d1 100%, w7 100% / 안 켬 2명(i2, i4) d1 50%(i4), w7_n 1 이라 small, gap7 은 null. 플랫폼 기준: ios 2명 d1 100%, android 2명 d1 50%, android 의 d7 은 w7_n 1 이라 small. i5 가 들어가면 n 이 4가 아니다.

**기대값 7. 합쳐 보기**(`'all'`). w6 과 i3 은 회원 U 한 사람이다. 사람 9 + 4 − 1 = **12명**. U 의 다시 온 날은 w6(1, 7)과 i3(1, 3, 7, 14, 30)을 합쳐 1, 3, 7, 14, 30. 1일: w1, w2, U, w7, w9, i1, i4 = 7/12 = **58%**. U 의 0일 행동은 웹과 앱을 합쳐 read, study, signup, remind 모두 참.

**기대값 8. 권한**: 운영자가 아닌 로그인 계정과 비로그인이 8절 함수 여덟 개를 부르면 모두 `42501`. `dkh_retain_base` 는 운영자도 직접 부를 수 없다(권한 없음). `dkh_spend` 표를 직접 읽으면 거절.

**기대값 9. 지금 함수와 맞추기**: T−40 이 든 주 묶음에서 `admin_cohort(false, 8)` 은 w1~w8 과 w12 를 세어 d1 = 5/9 = 56%(w1, w2, w6, w7, w12)다. w10, w11 은 `dkh_ev` 가 이미 뺀다. 새 함수는 w12 를 옛 사람으로 빼므로 그 주를 `p_from`, `p_to` 로 준 `admin_retention_curve('web', ...)` 의 1일은 4/8 = 50%(w1, w2, w6, w7)다. 차이가 w12 하나뿐임을 확인한다.
