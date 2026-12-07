"""같은 소재 반복 막기(2026-12-07 사용자 지적 '물곰, 문어'): 다른 언어 소식 겹침, 비축분 겹침과 계절, 늦은 비상 발행."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import check_content as cc  # noqa: E402
import fallback  # noqa: E402


def _w(root, lang, day, topic, keywords):
    p = root / "content" / lang / f"{day}.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"topic": topic, "keywords": keywords}, ensure_ascii=False), encoding="utf-8")


def test_cross_language_same_news_warns_but_one_shared_word_does_not(tmp_path):
    _w(tmp_path, "de", "2026-12-04", "곰벌레 화성 실험", ["곰벌레", "화성", "방사선", "과학 소식"])
    _w(tmp_path, "ja", "2026-12-05", "겨울 여행", ["여행", "온천", "가족 나들이"])
    mulgom = {"topic": "물곰", "keywords": ["물곰", "화성", "방사선", "연구 소식"]}
    out = cc.cross_repeats("en", "2026-12-07", mulgom, root=tmp_path)
    assert len(out) == 1 and "de 2026-12-04" in out[0]
    trip = {"topic": "주말 여행", "keywords": ["여행", "기차", "첫 경험"]}  # 여행 하나만 겹침
    assert cc.cross_repeats("en", "2026-12-07", trip, root=tmp_path) == []
    # 14일보다 오래된 다른 언어 지문은 보지 않는다
    assert cc.cross_repeats("en", "2026-12-30", mulgom, root=tmp_path) == []


def test_pool_pick_skips_overlap_and_off_season(tmp_path, monkeypatch):
    monkeypatch.setattr(cc, "ROOT", tmp_path)
    _w(tmp_path, "en", "2026-10-16", "문어의 뇌", ["문어", "뇌", "과학 소식"])
    assert not fallback.fits("en", "2026-12-04", {"topic": "문어의 몸"})
    assert fallback.fits("en", "2026-12-04", {"topic": "자전거 수리"})
    assert not fallback.fits("ja", "2026-12-03", {"topic": "벚꽃 구경", "months": [3, 4]})
    # 지울 만큼 겹치는지(audit SKIP): 같은 topic 이거나 낱말 둘 이상. 낱말 하나(문어)는 뒤로 미루기만 한다(REVIEW)
    assert fallback.strong_overlap("en", "2026-12-04", {"topic": "문어의 몸"}) is None
    assert fallback.strong_overlap("en", "2026-12-04", {"topic": "문어의 뇌"})
    assert fallback.strong_overlap("ja", "2026-12-03", {"topic": "벚꽃 구경", "months": [3, 4]}) == "계절(months) 밖"
    assert fallback.fits("ja", "2026-04-03", {"topic": "벚꽃 구경", "months": [3, 4]})


def test_late_scheduled_run_does_not_use_pool(tmp_path, monkeypatch):
    monkeypatch.setattr(fallback, "CONTENT_DIR", tmp_path / "content")
    monkeypatch.setattr(fallback, "kst_hour", lambda: 2)  # 02시(늦게 돈 예약 실행)
    assert fallback.process_lang("en", "2026-12-03", dry_run=True, window=True) == "LATE en"
    monkeypatch.setattr(fallback, "kst_hour", lambda: 11)
    assert fallback.process_lang("en", "2026-12-03", dry_run=True, window=True).startswith(("USED en", "EMPTY en"))


def test_workflow_passes_window_only_without_day():
    wf = (ROOT / ".github/workflows/fallback.yml").read_text(encoding="utf-8")
    assert '[ "$EVENT_NAME" = schedule ] && [ -z "$FALLBACK_DAY" ] && args="$args --window"' in wf
    assert "EVENT_NAME: ${{ github.event_name }}" in wf
