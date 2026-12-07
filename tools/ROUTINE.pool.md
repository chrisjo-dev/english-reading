# 비축분(pool) 보충 절차

비상 발행 시스템이 pool 파일을 꺼내 쓴다. pool 이 소진되면 당일 발행이 중단된다.
매주 월요일 예약 루틴이 0절(주간 갱신)부터 이 절차를 따른다(2026-12-07 사용자 결정 "비축분을 일주일에 한번씩 업데이트"). 비상 발행 이슈가 올라온 뒤에도 같은 절차를 따른다.
언어는 영어(en), 일본어(ja), 독일어(de) 셋이다. 독일어 지문 규칙은 `tools/ROUTINE.de.md`를 따른다.

## 0. 주간 갱신

비축분은 오래 쌓여 있다가 꺼내진다. 그사이 매일 지문이 같은 소재를 다뤘거나 계절이 지났으면, 꺼낼 때 건너뛰게 되고(fallback.py) 결국 쓸 수 있는 비축분이 줄어든다. 그래서 매주 아래를 한다.

1. `python3 tools/fallback.py --audit` 으로 언어별 비축분 수(`POOL`)와 앞으로 7일 안에 건너뛸 비축분(`SKIP`, 이유 포함)을 본다.
2. `SKIP`(같은 topic, 소재 낱말 둘 이상 겹침, 다른 언어 같은 소식, 계절 밖)은 `git rm` 으로 뺀다. 계절 글이라 지금만 안 맞는 것(`계절(months) 밖`)은 지우지 말고 그대로 둔다. 아직 `months` 가 없는 계절 글(벚꽃, 여름 축제, 눈)은 `months`(내보낼 달 목록, 예: `[3, 4]`)를 넣는다.
   `REVIEW`(낱말 하나만 겹침)는 꺼낼 때 뒤로 밀릴 뿐이다. 이유에 적힌 최근 지문과 같은 소재나 장면이면(예: '문어의 몸'과 '문어의 뇌') 빼고, 낱말만 겹치면(예: '여행 선물'과 '야간버스 여행') 그대로 둔다.
3. 언어마다 14개가 되도록 새로 쓴다. 이 주간 갱신에서는 한 언어에 최대 5개까지 쓴다(1절의 3개 제한은 주간 갱신에는 적용하지 않는다). 새 글은 아래 1~5절을 따른다.
4. 다시 `--audit` 을 돌려 새로 쓴 글이 `SKIP` 에 없는지 확인한다.
5. 6절대로 pool 파일만 커밋하고 push 한다. 바꿀 것이 없으면 커밋하지 않는다.
6. 예약 루틴은 사용자에게 묻지 않는다. 마지막 답변에는 언어별 뺀 것, 새로 쓴 것, 남은 수만 짧게 적는다.

작업 디렉터리는 `chrisjo-dev/english-reading` 저장소(main 브랜치)의 clone 이다.

---

## 1. 현재 pool 상태 확인

```bash
ls pool/en/ | grep -v .gitkeep | wc -l   # 영어 비축 파일 수
ls pool/ja/ | grep -v .gitkeep | wc -l   # 일본어 비축 파일 수
```

각 언어 목표는 **14개**다. 14개 미만이면 부족한 만큼 생성하되, 한 번에 최대 3개씩 만든다(주간 갱신은 0절대로 최대 5개).

---

## 2. 기존 pool 과 recent content 주제 파악

중복 방지를 위해 아래 두 곳의 주제(`topic` 필드)를 확인한다.

```bash
python3 -c "
import json, sys
from pathlib import Path

root = Path('.')
for p in sorted(root.glob('pool/*/*.json')):
    c = json.loads(p.read_text())
    print(f'pool  {p.parent.name}  {p.name}  {c.get(\"topic\",\"?\")}')
"
```

```bash
python3 -c "
import json, datetime
from pathlib import Path

cutoff = datetime.date.today() - datetime.timedelta(days=90)
for p in sorted(Path('content').glob('*/*.json')):
    try:
        d = datetime.date.fromisoformat(p.stem)
    except ValueError:
        continue
    if d >= cutoff:
        c = json.loads(p.read_text())
        print(f'content {p.parent.name} {p.stem} {c.get(\"topic\",\"?\")}')
" | sort
```

---

## 3. 지문 생성 규칙

ROUTINE.md(영어) 와 ROUTINE.ja.md(일본어)의 **난이도, 형식, 후리가나 규칙**을 그대로 따른다.
단, 다음 항목은 pool 지문에 **적용하지 않는다**:

- 오늘의 날짜, 요일, 뉴스 검색
- `date` 필드는 반드시 `""` (빈 문자열)로 둔다
- 주요 단어 `words`는 매일 지문의 10~12개가 아니라 **5~7개**로 둔다(형광펜과 1:1). 비축분으로 바꿔 발행한 날은 `fallback.py`가 `from_pool`을 적어 10~12개 검사에서 뺀다

**주제 선정 기준:**
- 위에서 확인한 pool 과 최근 content 의 주제와 겹치지 않는다
- 시사, 특정 날짜, 계절에 종속되지 않는 **에버그린(evergreen) 주제**로 쓴다
  - 계절이 드러나는 글(벚꽃, 여름 축제, 눈)은 되도록 쓰지 않는다. 쓴다면 `months` 에 내보낼 달을 적는다. `fallback.py` 가 다른 달에는 건너뛴다
  - `python3 tools/check_content.py --topics <언어> <오늘>` 로 같은 언어 90일, 다른 언어 14일 목록을 보고 겹치지 않게 고른다
  - 예: 수면, 식물, 도서관, 우편, 자전거, 화산, 산호초, 조수, 우주탐사 일반론
  - 피해야 할 것: "이번 주 발표된 연구", 특정 올림픽, 선거, 재난

**끊어 읽기(영어만):**
- 영어 비축분은 모든 문장에 `chunks`를 넣는다. 없으면 `check_content.py --pool`이 오류를 낸다. 일본어 비축분에는 넣지 않는다.
- 규칙은 ROUTINE.md 의 `sentences[].chunks` 설명과 같다: 보통 2~6단어씩 구와 절의 경계에서 끊고, `**단어**` 표시는 한 덩어리 안에 두며,
  덩어리를 공백 하나로 이으면 문장(`en`)과 정확히 같아야 한다. 뜻은 영어 순서대로 읽는 짧은 한국어(직독직해)로 쓴다.
- 예: `{"en": "Fireflies use their flashes mainly to find a **partner**.", "b2": false, "chunks": [["Fireflies use their flashes", "반딧불이는 깜박임을 쓴다"], ["mainly to find a **partner**.", "주로 짝을 찾으려고"]]}`

**기초 수준 병행 지문(영어만):**
- 영어 비축분은 `levels.a` 필드도 넣는다. 없으면 `check_content.py --pool`이 오류를 낸다. 일본어 비축분에는 넣지 않는다.
- 규칙은 ROUTINE.md 의 `levels` 필드 설명과 같다: main 과 동일한 수의 문장(1:1 대응), 각 문장 약 15단어 이하, A2~B1 수준, 능동태 위주, 사실/이름/수치 유지, main 의 `**형광펜**` 단어는 자연스러우면 유지. chunks 는 항상 필수.

**한 단계 위 어휘 예문 번역(영어, 일본어 모두):**
- `advanced` 항목마다 `example_ko` 필드를 넣는다. 없으면 `check_content.py --pool`이 오류를 낸다.
- `example` 문장의 자연스러운 한국어 번역. `**단어**` 표시는 제거한다.
- 예(영어): `"example_ko": "반딧불이는 짝을 유인하기 위해 빛을 깜박입니다."`
- 예(일본어): `"example_ko": "공원을 산책했습니다."`

**사실 확인:**
- 구체적 수치(숫자, 비율)를 넣으려면 검색으로 출처를 확인하고 `source` 에 넣는다
- 출처를 달기 어려운 지어낸 이야기라면 `"example": true` 를 넣는다

---

## 4. 파일 이름 규칙

```
pool/<언어>/<YYYY-MM-DD>.json      한 언어에 하루 하나
pool/<언어>/<YYYY-MM-DD>-b.json    같은 날 두 번째부터 -b, -c, -d, -e
```

파일 이름의 날짜 = **오늘 날짜(KST)**. `fallback.py` 가 파일명 순(오래된 것부터)으로 꺼내므로,
일찍 만들어 둔 파일이 먼저 사용된다.

---

## 5. 검증

파일을 만든 뒤 반드시 아래 두 검증을 통과해야 한다.

```bash
# 1. 마크다운 오류, 출처 누락 수치, 영어 끊어 읽기(chunks) 검사
python3 tools/check_content.py --pool

# 2. render.py 로 HTML 생성 검사 (날짜는 임시값 사용, 생성 파일 정리)
TMPDAY="2099-12-31"
cp pool/en/<파일명>.json content/en/$TMPDAY.json
python3 tools/render.py en $TMPDAY && echo "ok"
rm -f content/en/$TMPDAY.json en/$TMPDAY/index.html
rmdir en/$TMPDAY 2>/dev/null || true
```

일본어도 같은 방법으로 검증한다(경로를 `ja` 로 바꾼다).

---

## 6. 커밋 및 push

pool 파일만 커밋한다. content/ 나 렌더링 결과물은 넣지 않는다.

```bash
git add pool/
git commit --author="chrisjo <wonsang.dev@gmail.com>" \
  -m "Add pool passages: <언어> <주제1>, <주제2>"
git push origin main
```

커밋 메시지에 Claude, AI, Generated 같은 AI 표기를 넣지 않는다.

새 비축분에는 `keywords`(소재 한국어 명사 2~4개와 마지막에 장면 유형 1개, `ROUTINE.common.md` 1절 형식)를 꼭 넣는다. `fallback.py` 가 꺼낼 때 이 낱말로 최근 지문과 다른 언어 지문을 비교한다. 없으면 `topic` 낱말로만 비교해 겹침을 놓친다.
새 비축분에도 `title_ko`와 `headline`을 넣는다. 형식은 `tools/ROUTINE.md`(영어), `tools/ROUTINE.ja.md`(일본어)의 필드 설명과 같다. 없으면 짧은 주제어가 제목으로 대신 쓰인다.
