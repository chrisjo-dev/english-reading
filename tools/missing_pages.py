"""오늘 지문 원본은 있는데 페이지가 없는 언어를 찾는다(.github/workflows/fallback.yml 이 부른다).

publish 는 동시 실행 묶음(concurrency group)이 하나라, 실행이 몰리면 기다리던 실행이 뒤에 온 실행에 밀려
취소된다(2026-12-04 ja). 그렇게 빠진 날을 다음 예비 슬롯에서 다시 발행하려고 쓴다.

출력(origin/main 기준):
  PUBLISH <lang>:<day>   publish.yml 로 다시 만들 것
  DEAUDIO <day>          de 는 음성이 없으면 de-audio.yml 로(음성을 만든 뒤 publish 를 부른다)
"""
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def at_main(path):
    return subprocess.run(["git", "cat-file", "-e", f"origin/main:{path}"], cwd=ROOT,
                          capture_output=True).returncode == 0


def plan(langs, day, exists):
    out = []
    for lang in langs:
        if not exists(f"content/{lang}/{day}.json") or exists(f"{lang}/{day}/index.html"):
            continue
        if lang == "de" and not exists(f"de/{day}/audio/s1.mp3"):
            out.append(f"DEAUDIO {day}")
        else:
            out.append(f"PUBLISH {lang}:{day}")
    return out


if __name__ == "__main__":
    day = sys.argv[1] if len(sys.argv) > 1 else (datetime.now(timezone.utc) + timedelta(hours=9)).strftime("%Y-%m-%d")
    langs = sorted(p.name for p in (ROOT / "content").iterdir() if p.is_dir())
    print("\n".join(plan(langs, day, at_main)))
