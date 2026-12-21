# tests/fixtures

테스트가 읽는 고정 자료 모음이다. 파일마다 무엇인지, 어느 테스트가 쓰는지, 언제 왜 들어왔는지 적는다.
들어온 커밋은 `git log --format='%h %ad %s' --date=short --diff-filter=A -- <파일>`로 다시 확인할 수 있다.

| 파일 | 무엇인가 | 쓰는 테스트 | 들어온 때와 이유 |
| --- | --- | --- | --- |
| `email_b_en_2026-10-22.json` | 2026-10-22 영어 메일 한 통의 스냅샷(`subject`, `body`). 제목 "오늘은 하늘에서 떨어지는 택배 이야기예요", 본문은 B1~B2 지문과 단어 표 HTML. | `test_brand_badge.py`(`_load_fixture`), `test_levels.py`(`FIXTURES`) | `7c40b710` 2026-10-22, 수준별 구독 Phase 2 구현 |
| `email_b_ja_2026-10-22.json` | 2026-10-22 일본어 메일 한 통의 스냅샷(`subject`, `body`). 제목 "오늘은 문화제를 준비하는 우리 반 이야기예요", 본문은 N5 위주 지문(후리가나 ruby)과 단어 표 HTML. | `test_brand_badge.py`(`_load_fixture`), `test_levels.py`(`FIXTURES`) | `7c40b710` 2026-10-22, 수준별 구독 Phase 2 구현 |
| `old_gnb_en_2026-10-29.html` | 위 메뉴(GNB)를 시안 A로 바꾸기 전의 영어 2026-10-29 지문 페이지(옛 모양). 옛 모양에서 새 모양으로 고치는 시험의 입력이다. | `test_feedback.py`, `test_findability.py`, `test_gnb.py`(모두 `OLD_PAGE`) | `e1ab9173` 2026-11-03, 위 메뉴를 시안 A로 바꿈 |
| `en/level-a-test.json` | 날짜 2099-01-01, 영어 "드론 배송" 지문 한 편. 기초(`levels.a`) 문장과 해석을 함께 담은 수준별 지문 예시. 이름으로 읽는 테스트 없음. | 이름으로 읽는 테스트 없음 | `b2df9160` 2026-10-22, 수준별 구독 Phase 2 구현 |

fixture 를 더하거나 지우면 이 README 도 고친다.
`tests/test_fixtures_readme.py`가 파일 목록과 테스트 이름이 맞는지 확인한다.
