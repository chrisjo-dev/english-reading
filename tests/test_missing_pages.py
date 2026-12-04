"""원본은 있는데 페이지가 없는 날을 다시 발행 대상으로 잡는지(tools/missing_pages.py)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import missing_pages as mp  # noqa: E402

D = "2026-12-04"


def test_only_content_without_page():
    have = {f"content/en/{D}.json", f"en/{D}/index.html", f"content/ja/{D}.json"}
    assert mp.plan(["de", "en", "ja"], D, have.__contains__) == [f"PUBLISH ja:{D}"]


def test_de_without_audio_goes_to_de_audio_with_audio_to_publish():
    assert mp.plan(["de"], D, {f"content/de/{D}.json"}.__contains__) == [f"DEAUDIO {D}"]
    have = {f"content/de/{D}.json", f"de/{D}/audio/s1.mp3"}
    assert mp.plan(["de"], D, have.__contains__) == [f"PUBLISH de:{D}"]


def test_nothing_when_all_published_or_no_content():
    have = {f"content/en/{D}.json", f"en/{D}/index.html"}
    assert mp.plan(["en", "ja"], D, have.__contains__) == []


def test_fallback_sends_one_publish_run_for_non_de_languages():
    import yaml
    wf = mp.ROOT / ".github/workflows"
    assert "pairs" in yaml.safe_load((wf / "publish.yml").read_text())[True]["workflow_dispatch"]["inputs"]
    steps = yaml.safe_load((wf / "fallback.yml").read_text())["jobs"]["fallback"]["steps"]
    trig = next(s["run"] for s in steps if s.get("name") == "Trigger publish")
    assert "gh workflow run publish.yml -f pairs=" in trig and "-f lang=" not in trig
    assert any(s.get("name") == "Re-publish missing pages" for s in steps)
