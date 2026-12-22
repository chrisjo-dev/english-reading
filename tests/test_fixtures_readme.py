"""tests/fixtures/README.md 가 낡지 않았는지 본다.

- fixture 파일(README 제외, 하위 폴더 포함)의 상대 경로가 모두 README 에 있다
- README 가 가리키는 tests/test_*.py 가 실제로 있다
- 쓰는 테스트로 적은 짝이 맞다: 세 fixture 이름이 각각 어느 테스트 본문에 들어 있다
"""
import re
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
FIXTURES = TESTS / "fixtures"
README = FIXTURES / "README.md"

USED = {
    "email_b_en_2026-10-22.json": ["test_brand_badge.py", "test_levels.py"],
    "email_b_ja_2026-10-22.json": ["test_brand_badge.py", "test_levels.py"],
    "old_gnb_en_2026-10-29.html": ["test_feedback.py", "test_findability.py", "test_gnb.py"],
}


class TestFixturesReadme(unittest.TestCase):
    def setUp(self):
        self.text = README.read_text(encoding="utf-8")

    def test_every_fixture_is_listed(self):
        files = [p for p in FIXTURES.rglob("*") if p.is_file() and p != README]
        self.assertTrue(files)
        for p in files:
            rel = p.relative_to(FIXTURES).as_posix()
            self.assertIn(rel, self.text, f"README 에 {rel} 이 없다")

    def test_named_tests_exist(self):
        names = set(re.findall(r"test_[A-Za-z0-9_]+\.py", self.text))
        self.assertTrue(names)
        for name in names:
            self.assertTrue((TESTS / name).is_file(), f"{name} 이 tests/ 에 없다")

    def test_user_pairs_match(self):
        for fixture, tests in USED.items():
            self.assertIn(fixture, self.text)
            for t in tests:
                self.assertIn(t, self.text)
            readers = [
                p.name for p in TESTS.glob("test_*.py")
                if fixture in p.read_text(encoding="utf-8")
            ]
            self.assertTrue(readers, f"{fixture} 을 읽는 테스트가 없다")
            for t in tests:
                self.assertIn(t, readers, f"{t} 본문에 {fixture} 이 없다")


if __name__ == "__main__":
    unittest.main()
