"""pool/<언어>/*.json 에서 오늘 지문이 없을 때 비축분을 꺼내 content 에 복사한다.

사용: python3 tools/fallback.py [--lang en|ja] [--day YYYY-MM-DD] [--dry-run]
- --lang 없으면 langs.LANGS 의 모든 언어를 처리한다.
- --day 없으면 오늘(Asia/Seoul 기준).
- --dry-run: 파일을 쓰거나 지우지 않고 어떤 결과가 될지만 보여 준다.

출력 요약 (한 줄/언어):
  EXISTS <lang>               — content/<lang>/<day>.json 이 이미 있음
  USED <lang> <day> <pool-file> <remaining>  — 비축분을 사용함
  EMPTY <lang>                — 사용 가능한 비축분이 없음
"""
import argparse
import datetime
import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_content  # noqa: E402
import langs          # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
POOL_DIR = ROOT / "pool"
CONTENT_DIR = ROOT / "content"

# 같은 주제를 반복하지 않도록 제한하는 기간(일)
TOPIC_EXCLUDE_DAYS = 60
# 비축분은 이 시간(KST) 안에 돈 실행만 꺼낸다. GitHub 예약 실행이 몇 시간씩 늦게 돌아, 루틴이 쓰기 전(02:25, 06:30)에
# 비축분을 올린 일이 있었다(2026-12-03, 12-04). 루틴은 05:51~06:51 에 돈다
WINDOW_KST = (7, 12)  # 07:00 이상 12:00 미만. 예약 실행에만 건다(사람이 직접 돌리는 실행은 언제든)


def kst_today():
    """Asia/Seoul 기준 오늘 날짜 문자열 YYYY-MM-DD."""
    # KST = UTC+9
    return (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=9)).strftime("%Y-%m-%d")


def recent_topics(lang: str, day: str, days: int = TOPIC_EXCLUDE_DAYS) -> set:
    """content/<lang>/ 에서 최근 days일 이내에 쓰인 topic 집합을 반환한다."""
    cutoff = datetime.date.fromisoformat(day) - datetime.timedelta(days=days)
    topics = set()
    for path in (CONTENT_DIR / lang).glob("*.json"):
        stem = path.stem
        try:
            d = datetime.date.fromisoformat(stem)
        except ValueError:
            continue
        if d >= cutoff:
            try:
                c = json.loads(path.read_text(encoding="utf-8"))
                t = c.get("topic")
                if t:
                    topics.add(t)
            except (json.JSONDecodeError, OSError):
                pass
    return topics


def kst_hour():
    return (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=9)).hour


def fits(lang: str, day: str, c: dict) -> bool:
    """꺼내도 되는 비축분인지: 최근 90일 같은 언어 지문과 소재가 겹치지 않고, 다른 언어 최근 14일과 같은 소식이 아니며,
    months(계절 글이면 내보낼 달 목록)가 있으면 그 달이어야 한다(2026-12-03 일본어 비축분 '벚꽃 구경'이 12월에 나감)."""
    months = c.get("months")
    if months and int(day[5:7]) not in months:
        return False
    return not check_content.topic_repeats(lang, day, c) and not check_content.cross_repeats(lang, day, c)


def strong_overlap(lang: str, day: str, c: dict):
    """확실히 빼야 할 이유: 계절(months) 밖, 같은 언어 최근 지문과 같은 topic 이거나 소재 낱말 둘 이상, 다른 언어 같은 소식.
    낱말 하나만 겹치면(우주, 여행) 없음을 돌려준다(꺼낼 때는 뒤로 미루지만 지울 만큼은 아니다)."""
    months = c.get("months")
    if months and int(day[5:7]) not in months:
        return "계절(months) 밖"
    mine = check_content._topic_terms(c)
    for d, old in check_content.topic_list(lang, day):
        same = mine & check_content._topic_terms(old)
        roots = {t for t in same if not any(o != t and t.startswith(o) for o in same)}  # '문어'와 '문어의'는 한 낱말
        if old.get("topic") == c.get("topic") or len(roots) >= 2:
            return f"{d} '{old.get('topic')}' 와 소재 겹침({', '.join(sorted(roots))})"
    cross = check_content.cross_repeats(lang, day, c)
    return cross[0] if cross else None


def audit(day: str):
    """주간 갱신(ROUTINE.pool.md 0절)용: 언어별 비축분 수, day 부터 7일 안에 꺼낼 때 걸리는 비축분.
    SKIP: 확실히 겹치거나 계절 밖이라 빼거나 months 를 단다. REVIEW: 낱말 하나만 겹쳐 뒤로 밀리지만 같은 소재가 아니면 둔다."""
    days = [(datetime.date.fromisoformat(day) + datetime.timedelta(days=i)).isoformat() for i in range(7)]
    for lang in langs.LANGS:
        ps = pool_candidates(lang)
        print(f"POOL {lang} {len(ps)}")
        for p in ps:
            c = json.loads(p.read_text(encoding="utf-8"))
            bad = [d for d in days if not fits(lang, d, c)]
            if not bad:
                continue
            why = strong_overlap(lang, bad[0], c)
            if why:
                print(f"SKIP {lang} {p.name} {c.get('topic')} | {why}")
            else:
                rep = check_content.topic_repeats(lang, bad[0], c)
                print(f"REVIEW {lang} {p.name} {c.get('topic')} | {rep[0] if rep else ''}")


def pool_candidates(lang: str) -> list:
    """pool/<lang>/*.json 파일을 파일명 순으로 반환한다."""
    pool_lang = POOL_DIR / lang
    if not pool_lang.is_dir():
        return []
    return sorted(pool_lang.glob("*.json"))


def process_lang(lang: str, day: str, dry_run: bool, window: bool = False) -> str:
    """한 언어를 처리하고 요약 줄을 반환한다."""
    dest = CONTENT_DIR / lang / f"{day}.json"

    # 이미 있으면 건너뜀
    if dest.exists():
        return f"EXISTS {lang}"

    # 예약 실행이 늦게 돌면 아직 루틴이 쓰기 전일 수 있다. 시간 밖이면 비축분을 꺼내지 않는다
    if window and not WINDOW_KST[0] <= kst_hour() < WINDOW_KST[1]:
        print(f"::warning::{lang} {day} 지문이 아직 없지만 {kst_hour()}시(KST)라 비축분을 꺼내지 않았어요. "
              f"루틴이 실패했다면 fallback 을 day={day} 로 직접 돌리세요.")
        return f"LATE {lang}"

    used_topics = recent_topics(lang, day)
    candidates = pool_candidates(lang)

    # 사용 가능한 파일: 최근 60일 주제와 겹치지 않는 것
    available = []
    for p in candidates:
        try:
            c = json.loads(p.read_text(encoding="utf-8"))
            if c.get("topic") not in used_topics:
                available.append(p)
        except (json.JSONDecodeError, OSError):
            pass

    if not available:
        return f"EMPTY {lang}"

    # 최근 지문과 소재가 겹치는 비축분은 뒤로 미룬다(2026-12-04 영어 '문어의 몸'이 10-16 '문어의 뇌' 뒤에 나감).
    # 모두 겹치면 발행이 멈추지 않게 예전 기준(같은 topic 만 뺌)으로 고른다
    good = [p for p in available if fits(lang, day, json.loads(p.read_text(encoding="utf-8")))]
    if not good:
        print(f"[fallback] {lang}: 최근 지문과 겹치지 않는 비축분이 없어 겹치는 것 중 가장 오래된 것을 씀", file=sys.stderr)
    available = good or available

    # 가장 오래된 파일부터 시도
    for pool_file in available:
        if dry_run:
            # dry-run: 실제 파일 변경 없이 결과만 보여 준다
            remaining_after = len(candidates) - 1
            return f"USED {lang} {day} {pool_file.name} {remaining_after} (dry-run)"

        # content 디렉터리가 없을 수 있으므로 생성
        dest.parent.mkdir(parents=True, exist_ok=True)

        # 파일 내용에 date 를 설정해 content 에 씀
        try:
            c = json.loads(pool_file.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as e:
            print(f"[fallback] {pool_file.name} 읽기 오류, 다음 후보 시도: {e}", file=sys.stderr)
            continue

        c["date"] = day
        c["from_pool"] = pool_file.name  # 비축분은 주요 단어가 5~7개라 check_content 의 10~12개 검사에서 뺀다
        dest.write_text(json.dumps(c, ensure_ascii=False, indent=2), encoding="utf-8")

        # check_content 검증
        errors, warnings = check_content.check(dest)
        for w in warnings:
            print(f"[fallback] 경고({pool_file.name}): {w}", file=sys.stderr)
        if errors:
            for e in errors:
                print(f"[fallback] 오류({pool_file.name}): {e}", file=sys.stderr)
            # 오류: dest 파일 제거하고 다음 후보로
            dest.unlink(missing_ok=True)
            continue

        # 성공: pool 사진(jpg)이 있으면 content 에 photo.jpg 로 복사하고 pool jpg 도 git rm
        pool_jpg = pool_file.with_suffix(".jpg")
        if pool_jpg.exists():
            photo_dest = dest.with_name(f"{day}.photo.jpg")
            shutil.copy2(pool_jpg, photo_dest)
            result_jpg = subprocess.run(
                ["git", "rm", str(pool_jpg.relative_to(ROOT))],
                cwd=ROOT, capture_output=True, text=True,
            )
            if result_jpg.returncode != 0:
                print(f"[fallback] jpg git rm 실패, 직접 삭제: {result_jpg.stderr.strip()}", file=sys.stderr)
            pool_jpg.unlink(missing_ok=True)

        # pool JSON 파일을 git rm (스테이징 + 삭제)
        result = subprocess.run(
            ["git", "rm", str(pool_file.relative_to(ROOT))],
            cwd=ROOT, capture_output=True, text=True,
        )
        if result.returncode != 0:
            print(f"[fallback] git rm 실패, 직접 삭제: {result.stderr.strip()}", file=sys.stderr)
        # git rm 이 파일을 이미 지웠더라도 missing_ok=True 로 안전하게 처리한다
        pool_file.unlink(missing_ok=True)

        # 사용 후 남은 개수 (현재 pool 재계산)
        remaining = len([p for p in pool_candidates(lang)])
        return f"USED {lang} {day} {pool_file.name} {remaining}"

    # 후보가 있었으나 모두 check 실패
    return f"EMPTY {lang}"


def main():
    parser = argparse.ArgumentParser(description="비축분(pool)에서 오늘 지문을 꺼낸다")
    parser.add_argument("--lang", help="언어 코드 (en, ja). 없으면 모든 언어")
    parser.add_argument("--day", help="날짜 YYYY-MM-DD. 없으면 오늘(KST)")
    parser.add_argument("--dry-run", action="store_true", help="파일을 변경하지 않고 결과만 출력")
    parser.add_argument("--audit", action="store_true", help="오늘부터 7일 동안 꺼낼 때 건너뛸 비축분(겹침, 계절)을 보여 줌(주간 갱신용)")
    parser.add_argument("--window", action="store_true", help=f"KST {WINDOW_KST[0]}~{WINDOW_KST[1]}시 밖이면 비축분을 꺼내지 않음(자동 실행용)")
    args = parser.parse_args()

    day = args.day or kst_today()
    if args.audit:
        audit(day)
        return
    lang_codes = [args.lang] if args.lang else list(langs.LANGS.keys())

    # 알 수 없는 언어 코드 조기 검증
    for code in lang_codes:
        langs.get(code)

    if args.dry_run:
        print(f"[fallback] dry-run 모드: 파일을 변경하지 않습니다 (day={day})")

    any_empty = False
    for code in lang_codes:
        summary = process_lang(code, day, dry_run=args.dry_run, window=args.window and not args.day)
        print(summary)
        if summary.startswith("EMPTY"):
            any_empty = True

    if any_empty:
        sys.exit(1)


if __name__ == "__main__":
    main()
