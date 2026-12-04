"""실패 알림을 언어별로 나누는지(tools/notify_split.py). 로그 줄은 2026-12-04 실제 실패 실행에서 가져왔다."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import notify_split as ns  # noqa: E402

CATCHUP = (
    "catchup\tUNKNOWN STEP\t2026-12-03T23:01:13.8176070Z catch-up failed: en:a en:b ja:a ja:b de:a de:b\n"
    "catchup\tUNKNOWN STEP\t2026-12-03T23:01:13.8191585Z ##[error]Process completed with exit code 1.\n"
    'catchup\tUNKNOWN STEP\t2026-12-03T23:00:01.0Z \x1b[36;1m[ -z "$failed" ] || { echo "catch-up failed:$failed"; exit 1; }\x1b[0m\n'
)
PUBLISH = (
    "publish\tUNKNOWN STEP\t2026-12-03T21:33:28.8554252Z ##[error]Fetching artifact metadata failed. Please re-run.\n"
    "publish\tUNKNOWN STEP\t2026-12-03T21:34:49.4249600Z ##[error]이메일 발송 실패:  b:en:2026-12-04 a:en:2026-12-04\n"
    "publish\tUNKNOWN STEP\t2026-12-03T21:34:49.4252686Z ##[error]Process completed with exit code 1.\n"
)


def texts(log):
    return [m["text"] for m in ns.messages(log, "catchup", "catchup", "https://x/run/1", "schedule")]


def test_catchup_splits_into_three_languages_in_user_order():
    t = texts(CATCHUP)
    assert len(t) == 3
    assert t[0].startswith("🔴 일본어 지문: catchup 실패(schedule)") and "catch-up failed: ja:a ja:b" in t[0]
    assert t[1].startswith("🔴 영어 지문:") and "en:a en:b" in t[1] and "ja:" not in t[1]
    assert t[2].startswith("🔴 독일어 지문:") and "de:a de:b" in t[2]
    assert all("<https://x/run/1|실행 기록 보기>" in x for x in t)


def test_language_lines_and_common_lines_are_separate():
    t = texts(PUBLISH)
    assert len(t) == 2
    assert t[0].startswith("🔴 영어 지문:") and "이메일 발송 실패: b:en:2026-12-04 a:en:2026-12-04" in t[0]
    assert t[1].startswith("🔴 공통:") and "Fetching artifact metadata failed" in t[1]


def test_no_language_keeps_old_single_message():
    t = ns.messages("x\ty\t2026-12-03T00:00:00Z ##[error]push 3회 모두 실패\n", "ci", "a <b> & c", "u", "push")
    assert len(t) == 1
    assert t[0]["text"].startswith("🔴 ci 실패(push): a &lt;b&gt; &amp; c") and "push 3회 모두 실패" in t[0]["text"]
    assert ns.messages("", "ci", "t", "u", "push")[0]["text"] == "🔴 ci 실패(push): t\n<u|실행 기록 보기>"


def test_de_audio_errors_go_to_german():
    t = ns.messages("x\ty\t2026-12-03T00:00:00Z ##[error]push 3회 모두 실패\n", "de-audio", "t", "u", "push")
    assert len(t) == 1 and t[0]["text"].startswith("🔴 독일어 지문: de-audio 실패(push)")


def test_words_ending_in_lang_code_are_not_languages():
    assert ns.lang_of("token:") == [] and ns.lang_of("Open:") == [] and ns.lang_of("https://dokhaehanip.com/ja/") == []
    assert ns.lang_of("b:de:2026-12-04") == ["de"] and ns.lang_of("ja:2026-12-04") == ["ja"]
