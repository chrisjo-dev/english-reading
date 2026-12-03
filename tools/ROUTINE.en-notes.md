# 영어판(English notes) 쓰기

일본어, 독일어 예약 작업이 지문(`content/<lang>/YYYY-MM-DD.json`)을 다 쓰고 검증한 뒤, push 전에 따른다. 영어권 사용자가 같은 지문을 영어 해설로 읽는 페이지(`/<lang>/YYYY-MM-DD/en/`)가 이 파일로 만들어진다(2026-11-29 사용자 결정: "매일 영어판도 자동으로 붙게 만들어").

## 순서
1. **밑그림**: `python3 tools/hls.py skeleton <lang> YYYY-MM-DD` → `i18n/en/<lang>/YYYY-MM-DD.json`에 원본의 해설 칸이 한국어 그대로 복사된다.
2. **영어로 바꾸기**: 그 파일의 한국어만 자연스러운 영어로 바꾼다. 아래 "바꾸는 곳"과 "그대로 두는 곳"을 지킨다.
3. **확인**: `python3 tools/hls.py check <lang> YYYY-MM-DD`가 `ok`일 때까지 고친다. 한글이 하나라도 남거나 원본과 모양이 다르면 오류다. `python3 tools/check_content.py <lang> YYYY-MM-DD`도 다시 돌려 "영어판" 줄이 없는지 본다.
4. **같은 커밋으로 push**: 지문 파일과 함께 `git add content/<lang>/YYYY-MM-DD.json i18n/en/<lang>/YYYY-MM-DD.json`.

영어판을 끝내 못 만들었으면 지문만 올린다(한국어 페이지는 그대로 나가고 그날 영어판만 없다). 마지막 답변에 이유를 한 줄 적는다.

## 빠진 날 채우기
비축분 발행(`tools/fallback.py`)은 지문만 올려서 그날 영어판이 빠진다. 예약 작업이 `python3 tools/hls.py missing <lang>`(최근 3개 지문 중 원본과 맞는 영어판이 없는 날)으로 그 날짜를 찾아 위 1~3을 그 날짜로 똑같이 한다. 그 날짜의 영어판 파일이 이미 있어도(발행 직전 원본이 비축분으로 바뀐 날) 밑그림부터 새로 쓴다. 원본 `content/` 파일은 고치지 않는다(바꾸면 발행이 다시 돌고 메일이 나간다).
- 오늘 지문과 같이 쓸 때: 오늘 push에 `i18n/en/<lang>/<빠진 날>.json`을 함께 `git add`한다. 발행이 그날 영어판 페이지와 한국어 페이지의 영어 해설 줄까지 만든다.
- 오늘 지문이 이미 있어 영어판만 쓸 때: `git add i18n/en/<lang>/<빠진 날>.json && git -c user.name="chrisjo" -c user.email="wonsang.dev@gmail.com" commit -m "영어판 채우기: <lang> <빠진 날>" && git push origin HEAD:main`. 페이지는 다음 발행 때 생긴다.

## 바꾸는 곳 (한국어 → 영어)
- `title_ko`, `summary_ko`, `topic`, `chips`, `keywords`: 제목, 요약, 칩(`"6 sentences"`, `"Mostly N3"`, `"1 B2 sentence"`, `"About 4 min"`처럼), 키워드.
- `words`의 뜻(둘째 칸). 독일어 성별과 복수는 `"Christmas market (masculine der, plural Weihnachtsmärkte)"`처럼 `masculine/feminine/neuter` + 관사, `plural` + 원문 복수형.
- `points`의 `title`, `body`, `answers`(모범 해석), `advanced`의 `meaning`, `confuse`(null 은 null 그대로), `example_ko`.
- `levels.a.answers`.
- 독일어처럼 끊어 읽기가 있는 지문: `sentences[i].chunks`와 `levels.a.sentences[i].chunks`의 둘째 칸(덩어리 뜻). 덩어리 순서대로 그 조각의 뜻만 짧게 쓴다(한국어 어순에 맞춘 조사를 옮기지 않는다).

## 그대로 두는 곳
- 원문 언어로 된 모든 것: `words`의 첫 칸, `advanced`의 `word`, `example`, `sentences`의 `en`, 끊어 읽기 덩어리의 첫 칸, `points` 안의 `` `…` `` 표현.
- 일본어 후리가나 표기 `{漢字|かな}`는 영어 설명 안에서도 그대로 둔다.
- 항목 수와 순서. 칸을 더하거나 빼지 않는다.

## 영어 문체
- 대상은 일본어 N3, 독일어 B1~B2를 공부하는 영어권 학습자다. 쉬운 영어로, 한국어 학습자 전용 설명(한국어 어순, 한국어 조사 비교)은 영어 학습자에게 맞게 바꾼다.
- 뜻이 틀리지 않게 원문(일본어, 독일어)을 보고 옮긴다. 한국어 해설을 거쳐 생긴 어색함을 그대로 옮기지 않는다.
