# 테스트 돌리는 법

단위 테스트 전부는 저장소 루트에서 한 줄이다.

```
bash tools/test.sh
```

## tools/test.sh 가 돌리는 것

스크립트는 저장소 루트로 옮겨 가 명령 두 줄을 돌린다.

```
python -m pytest -q tests
node --disable-warning=MODULE_TYPELESS_PACKAGE_JSON --test tests/*.test.mjs worker/*.test.mjs tools/cf/*.test.mjs
```

- 파이썬(`tests`): 파이썬 도구와 생성 페이지를 본다.
- `tests/*.test.mjs`: 브라우저 스크립트와 메뉴 계약을 본다.
- `worker/*.test.mjs`: API Worker 를 본다.
- `tools/cf/*.test.mjs`: 예전 주소 이동(read-redirect)을 본다.

## 필요한 버전

- Python `3.12` (CI 의 `ci.yml` 기준)
- Node `24` (CI 기준). node 가 `landing/src/lib/me.ts` 를 타입만 지워 바로 읽으므로 로컬에서도 23.6 이상이어야 한다.
- 파이썬 패키지: `pip install -q pytest pillow` (`pytest pillow`)

## 하나만 돌리기

저장소 루트에서 돌린다.

```
python -m pytest -q tests/test_levels.py
node --test worker/events.test.mjs
```

## push 전 점검 (.githooks/pre-push)

켜기는 저장소마다 한 번이다.

```
git config core.hooksPath .githooks
```

push 할 때 `tools/test.sh` 를 돌리고, 실패하면 push 를 멈춘다. 테스트가 작업 폴더를 보기 때문에 다음 두 경우에도 멈춘다.

1. 고친 채 커밋하지 않은 파일이 있을 때
2. 지금 체크아웃한 커밋이 아닌 커밋을 push 할 때

급하면 건너뛴다.

```
git push --no-verify
```

## CI (.github/workflows/ci.yml)

- 도는 때: main push 가운데 정해진 경로(`tools`, `tests`, `content`, `pool`, `assets`, `landing/src`, `worker`, `.githooks`, `.github/workflows`)를 고친 것, develop 과 release 를 대상으로 한 PR, 수동 실행.
- 돌리는 것: `bash tools/test.sh` 뒤에 지문 검사 두 가지.

```
python tools/check_content.py --all
python tools/check_content.py --pool
```

## 둘의 차이

| | push 전 점검 | CI |
|---|---|---|
| 도는 때 | `git push` 직전 | main push(정해진 경로), develop·release 대상 PR, 수동 |
| 도는 곳 | 내 컴퓨터 | GitHub Actions(ubuntu-latest) |
| 지문 검사(`check_content`) | 안 함 | 함 |
| 실패하면 | push 를 멈춤 | 빨간불로 알릴 뿐 발행을 막지 않음 |
