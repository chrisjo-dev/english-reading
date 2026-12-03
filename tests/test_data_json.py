"""다른 앱(토스 미니앱)이 읽는 지문 데이터(tools/publish.py write_data, write_days)."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import langs  # noqa: E402
import publish  # noqa: E402


class TestDataJson(unittest.TestCase):
    def test_days_list_and_data(self):
        for lang in langs.LANGS:
            with self.subTest(lang):
                rows = json.loads((ROOT / lang / "days.json").read_text(encoding="utf-8"))
                self.assertEqual([r["day"] for r in rows], publish.days_of(lang))  # 새 날부터, 목록 페이지와 같은 날들
                for r in rows:
                    f = ROOT / lang / r["day"] / "data.json"
                    self.assertEqual(r["data"], f.exists(), r["day"])
                    if f.exists():
                        c = json.loads(f.read_text(encoding="utf-8"))
                        src = json.loads((ROOT / "content" / lang / f"{r['day']}.json").read_text(encoding="utf-8"))
                        self.assertEqual(c, {k: v for k, v in src.items() if k not in publish.DATA_DROP})
                        self.assertEqual(r["title"], src.get("title_ko", ""))


if __name__ == "__main__":
    unittest.main()
