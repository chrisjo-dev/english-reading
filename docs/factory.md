# 에이전트 공장이 고칠 수 있는 것

에이전트 공장이 고칠 수 있는 경로는 `.github/factory-paths.txt` 에 적혀 있다.
이 밖의 파일을 바꾸면 관문(gate.sh)과 병합 워크플로가 변경 전체를 거부한다.
두 곳은 main 에 있는 목록만 읽고, PR 이나 develop 에 있는 사본은 쓰지 않는다.

## 허용 경로

- `tests/**`
- `worker/**`
- `tools/cf/**`
- `tools/check_content.py`
- `tools/check_de_audio.py`
- `docs/**`

끝이 `/**` 이면 그 폴더 아래 전부이고, 아니면 그 파일 하나만 가리킨다.

## 경고가 붙는 파일

`tools/check_content.py` 는 고칠 수는 있지만 보고에 경고 줄이 꼭 붙는다.
아침 발행에 쓰이기 때문이다. `publish.yml` 의 지문 검사와 `--overlap`, `fallback.py` 의 import 가 이 파일에 기댄다.

## 올라가는 곳

공장은 develop 과 release 까지만 올린다. main 은 사람이 지시할 때만 간다.
