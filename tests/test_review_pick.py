"""복습을 문제로도 풀기(이슈 #77): 지문 페이지와 주간 복습 페이지의 복습 방식 고르기, 기록에 빈칸 예문 저장."""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import drill  # noqa: E402

DRILL_JS = (ROOT / "assets" / "drill.js").read_text(encoding="utf-8")


def test_pick_html_has_four_modes_and_lock_on_quiz_only():
    h = drill.pick_html("due")
    assert re.findall(r'data-pick-mode="(\w+)"', h) == ["card", "quiz", "write", "cloze"]
    assert h.count("dr-lk") == 3 and 'data-for="due"' in h and " hidden>" in h
    assert 'data-for="week"' in drill.pick_html("week") and " hidden>" not in drill.pick_html("week")


def test_day_and_week_pages_have_picker():
    day = sorted((ROOT / "en").glob("20??-??-??/index.html"))[-1].read_text(encoding="utf-8")
    assert 'id="dr-pick" data-for="due"' in day and f'drill.js?v={drill.VERSION}' in day
    wk = sorted((ROOT / "en" / "review").glob("20??-??-??/index.html"))[-1].read_text(encoding="utf-8")
    assert 'id="dr-pick" data-for="week"' in wk and f'drill.js?v={drill.VERSION}' in wk
    cards = json.loads(re.search(r'id="drill-data">(.*?)</script>', wk, re.S).group(1).replace("<\\/", "</"))
    assert cards and all(re.fullmatch(r"\d{4}-\d\d-\d\d", c["d"]) for c in cards)


def test_drill_js_keeps_card_day_and_saves_cloze_fields():
    assert "c.d = c.d || DAY" in DRILL_JS
    assert "'cz', 'ca', 'ar'" in DRILL_JS
    assert "data-pick-mode" in DRILL_JS and "locked()" in DRILL_JS
