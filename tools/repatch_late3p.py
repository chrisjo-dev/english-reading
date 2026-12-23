"""이미 만든 페이지 전체의 로더를 지금 late3p 로더(이용 기록 끄기, assets/track.js)로 바꾸고 예전 구역 측정 스크립트를 지운다.

지난 지문 페이지와 지난 주간 복습 페이지는 발행 때 다시 만들지 않으므로 한 번 돌린다(계획 docs/funnel-analytics-plan.md 10절 끄기 (나)).
첫 화면(index.html, _next/)은 랜딩 빌드 결과라 건너뛴다(landing/src/app/layout.tsx 를 고치고 다시 빌드한다).
사용: python3 tools/repatch_late3p.py [--check]   --check 는 바꿀 파일 수만 세고 쓰지 않는다(바꿀 것이 있으면 1로 끝난다)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import late3p  # noqa: E402
import track  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SKIP = {"_next", "landing", "node_modules", ".git", ".claude", "tests", "design", "docs", "tools", "worker", "supabase"}


def pages():
    for p in sorted(ROOT.rglob("*.html")):
        rel = p.relative_to(ROOT)
        if rel.parts[0] in SKIP or rel == Path("index.html"):
            continue
        yield p


def main(check=False):
    changed = 0
    for p in pages():
        page = p.read_text(encoding="utf-8")
        if 'id="late-3p"' not in page and 'id="track-js"' not in page:
            continue
        new = track.apply(late3p.apply(page))
        if new != page:
            changed += 1
            if not check:
                p.write_text(new, encoding="utf-8")
    print(("바꿀" if check else "바꾼") + f" 페이지 {changed}개")
    return changed


if __name__ == "__main__":
    check = "--check" in sys.argv
    n = main(check)
    sys.exit(1 if check and n else 0)
