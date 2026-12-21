#!/bin/bash
# factory-merge.yml 이 부른다. main 에 있는 이 파일이 돈다(issue_comment 는 기본 브랜치의 워크플로로 돈다).
# PR 의 코드는 체크아웃하지도 실행하지도 않는다. 댓글 본문은 환경 변수로만 받는다.
# 응답은 PR 댓글과 실행 요약에 "factory-merge: <사유> <SHA> <설명>" 한 줄로 남긴다.
#   merged, promoted            성공
#   pending-ci                  CI가 아직 없거나 진행 중. 공장이 다음 주기에 다시 요청한다
#   ci-failed                   CI가 실패나 취소로 끝남
#   violation                   작성자, base, SHA, 허용 경로 가운데 하나를 어김
#   behind-main                 develop 이 main 끝을 품지 않아 release 로 올리지 않음
#   push-failed                 release push 가 거부됨(워크플로 파일 변경이 섞인 날)
#   disabled                    FACTORY_ENABLED 가 꺼져 있음
set -uo pipefail

SHA=""
reply() {
  local line="factory-merge: $1 ${SHA:-0000000000000000000000000000000000000000} $2"
  echo "$line" >> "$GITHUB_STEP_SUMMARY"
  gh pr comment "$PR" -R "$REPO" --body "$line" >/dev/null
  exit 0
}

# 댓글 전체가 정확히 이 모양일 때만 받는다.
if [[ "$BODY" =~ ^/factory\ (merge|promote)\ ([0-9a-f]{40})$ ]]; then
  CMD=${BASH_REMATCH[1]}; SHA=${BASH_REMATCH[2]}
else
  exit 0
fi

[ "${ENABLED:-}" = "true" ] || reply disabled "FACTORY_ENABLED 가 true 가 아닙니다"

PRJ=$(gh pr view "$PR" -R "$REPO" --json state,baseRefName,headRefOid,author) || reply violation "PR을 읽지 못했습니다"
STATE=$(jq -r .state <<< "$PRJ"); BASE=$(jq -r .baseRefName <<< "$PRJ")
HEAD=$(jq -r .headRefOid <<< "$PRJ"); AUTHOR=$(jq -r .author.login <<< "$PRJ")
[ "$AUTHOR" = "$FACTORY_LOGIN" ] || reply violation "공장 계정이 연 PR이 아닙니다"
[ "$BASE" = "develop" ] || reply violation "base 가 develop 이 아닙니다($BASE)"

if [ "$CMD" = merge ]; then
  [ "$STATE" = "OPEN" ] || reply violation "PR이 열려 있지 않습니다($STATE)"
  [ "$HEAD" = "$SHA" ] || reply violation "PR 끝 커밋이 댓글의 SHA와 다릅니다"

  # 허용 경로: main 의 목록으로 본다. 이름을 바꾼 파일은 옛 이름도 본다.
  ALLOW=$(awk '$1=="allow"{print $2}' .github/factory-paths.txt)
  FILES=$(gh api --paginate "repos/$REPO/pulls/$PR/files" --jq '.[] | .filename, (.previous_filename // empty)') \
    || reply violation "바뀐 파일 목록을 읽지 못했습니다"
  [ -n "$FILES" ] || reply violation "바뀐 파일이 없습니다"
  while IFS= read -r f; do
    ok=0
    while IFS= read -r p; do
      [ -n "$p" ] || continue
      if [[ "$p" == *'/**' ]]; then [[ "$f" == "${p%'**'}"* ]] && ok=1; else [ "$f" = "$p" ] && ok=1; fi
    done <<< "$ALLOW"
    [ $ok = 1 ] || reply violation "허용 경로 밖: $f"
    # 검수자나 git의 동작을 바꾸는 파일은 허용 경로 안에서도 받지 않는다.
    fl=$(printf '%s' "/$f" | tr '[:upper:]' '[:lower:]')   # 대소문자를 가리지 않는다
    [[ "$fl" =~ /(claude(\.local)?\.md|agents\.md|\.claude|\.mcp\.json|\.gitattributes|\.gitmodules|\.gitignore)(/|$) ]] && reply violation "받지 않는 파일: $f"
  done <<< "$FILES"

  # 그 SHA 의 ci / test 가 성공이어야 한다. 없거나 진행 중이면 거부한다.
  RUN=$(gh api "repos/$REPO/commits/$SHA/check-runs" \
    --jq '[.check_runs[] | select(.name=="test" and .app.slug=="github-actions")] | sort_by(.id) | last | "\(.status) \(.conclusion)"')
  case "$RUN" in
    "completed success") ;;
    completed*) reply ci-failed "ci / test 가 실패로 끝났습니다($RUN)" ;;
    *) reply pending-ci "ci / test 가 아직 없거나 진행 중입니다" ;;
  esac

  gh pr merge "$PR" -R "$REPO" --merge --match-head-commit "$SHA" >/dev/null \
    || reply violation "병합하지 못했습니다(충돌이거나 끝 커밋이 바뀌었습니다)"
  reply merged "develop 에 병합했습니다"
fi

# promote: develop 을 release 로 올린다. 방금 병합한 develop PR 에 단 댓글만 받는다.
[ "$STATE" = "MERGED" ] || reply violation "병합된 PR에 단 댓글이 아닙니다"
git fetch -q origin main develop release || reply violation "브랜치를 받아 오지 못했습니다"
[ "$(git rev-parse origin/develop)" = "$SHA" ] || reply violation "댓글의 SHA가 develop 끝이 아닙니다"
git merge-base --is-ancestor origin/main origin/develop || reply behind-main "develop 이 main 끝을 품지 않습니다. 받아오기가 먼저입니다"
git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git checkout -q -B release origin/release
git merge -q --no-ff origin/develop -m "release: develop 올리기 ($SHA)" || reply violation "release 병합이 충돌했습니다"
git push -q origin release || reply push-failed "release push 가 거부됐습니다"
reply promoted "release 로 올렸습니다"
