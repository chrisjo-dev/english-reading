#!/bin/bash
# 맥 미니에서 english-reading 워크플로를 시간에 맞춰 trigger 하는 스크립트.
# LaunchAgent 의 StartCalendarInterval 로 07:15, 07:45, (일요일 08:30) KST 에 실행된다. 08:00 슬롯은 할 일이 없다.
# 실행 시각을 읽어 어느 워크플로를 실행할지 판단한다.
#
# 사전 조건: gh auth login --scopes workflow (GitHub workflow 권한 포함)
# 로그: ~/Library/Logs/english-reading-mini-cron.log

PATH=/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin
REPO="chrisjo-dev/english-reading"
LOG="$HOME/Library/Logs/english-reading-mini-cron.log"

ts=$(date '+%Y-%m-%d %H:%M:%S')
hour=$(date +%H)
min=$(date +%M)
dow=$(date +%u)  # 1=월 ... 7=일

echo "$ts START hour=$hour min=$min dow=$dow" >> "$LOG"

run() {
  echo "$ts $*" >> "$LOG"
  gh workflow run "$@" -R "$REPO" >> "$LOG" 2>&1
  echo "$ts EXIT $?" >> "$LOG"
}

# 07:xx KST → fallback.yml (07:15 와 07:45 두 슬롯 모두 처리)
# GitHub 예약 작업이 늦어지거나 빠진 날 비축분에서 자동 발행한다.
# fallback.py 는 그날 content 가 이미 있으면 EXISTS 를 반환해 아무것도 하지 않으므로 중복 실행에 안전하다.
if [ "$hour" = "07" ]; then
  run fallback.yml

# 08:00 KST 보충 메일(catchup.yml)은 아침 메일을 끝내며 뺐다(2026-12)

# 08:30 KST 일요일 → weekly.yml
# 주간 단어 복습 페이지(메일 발송은 2026-12 에 뺐다).
# GitHub 크론(30 23 * * 6 UTC = 08:30 KST 일요일)이 백업으로 남아 있으므로,
# 미니 트리거가 먼저 실행돼도 GitHub 크론이 나중에 실행해도 중복 발송이 없다.
elif [ "$hour" = "08" ] && [ "${min#0}" -ge 30 ] && [ "$dow" = "7" ]; then
  run weekly.yml

else
  echo "$ts 해당 시각에 실행할 워크플로 없음 (hour=$hour min=$min dow=$dow)" >> "$LOG"
fi
