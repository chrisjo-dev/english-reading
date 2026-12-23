"""운영 화면 목업 보드(design/admin) 테스트.

- D01 진단 보드의 다섯 칸 제목, 곡선 점, 나눠 보기, coral 곡선, 열
- 모든 보드 왼쪽 메뉴 맨 위가 진단
- 모든 SVG text 의 y 가 그 SVG viewBox 높이 안(이름표 잘림 방지)
- canvas.json 에 D01, 가운뎃점 없음

실행: python -m pytest -q tests/test_admin_boards.py
"""
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

ADMIN = Path(__file__).resolve().parent.parent / "design" / "admin"
BOARDS = ADMIN / "boards"


def setUpModule():
    subprocess.run([sys.executable, str(ADMIN / "gen_boards.py")], check=True, capture_output=True)


def read(name):
    return (BOARDS / name).read_text(encoding="utf-8")


class DiagnosisBoard(unittest.TestCase):
    def setUp(self):
        self.html = read("D01-Diagnosis.html")

    def test_five_panels(self):
        for t in ["고칠 곳 3개", "리텐션 곡선", "첫날 행동별 리텐션", "유입 성적표", "언어별 성적표"]:
            self.assertIn(f"{t}<", self.html)

    def test_curve_points_and_split(self):
        svg = re.search(r'<svg viewBox="0 0 720 290".*?</svg>', self.html, re.S).group(0)
        for d in [0, 1, 3, 7, 14, 30]:
            self.assertIn(f">{d}일<", svg)
        self.assertIn("나눠 보기", self.html)
        self.assertIn('stroke="var(--coral)"', svg)

    def test_fix_cards_have_all_parts(self):
        cards = [c.split("</a>")[0] for c in self.html.split('<div class="fix">')[1:]]
        self.assertEqual(len(cards), 3)
        for c in cards:
            for cls in ["q", "ev", "who", "score", "link"]:
                self.assertIn(f'class="{cls}"', c)

    def test_source_card_columns_and_spend_input(self):
        for t in ["광고비", "한 명당 비용", "+ 광고비 넣기"]:
            self.assertIn(t, self.html)

    def test_lang_and_first_day_columns(self):
        for t in ["주 유입", "앱 비율", "기초 비율", "3일 안", "30일 안", "7일 안 차이"]:
            self.assertIn(t, self.html)

    def test_no_middle_dot(self):
        self.assertNotIn(chr(183), self.html)


class AllBoards(unittest.TestCase):
    def test_menu_starts_with_diagnosis(self):
        for f in sorted(BOARDS.glob("*.html")):
            nav = re.search(r'<nav class="side">.*?</nav>', f.read_text(encoding="utf-8"), re.S).group(0)
            links = re.findall(r"<a [^>]*>(.*?)</a>", nav)
            self.assertEqual(links[0], "진단", f.name)

    def test_svg_text_inside_viewbox(self):
        for f in sorted(BOARDS.glob("*.html")):
            for m in re.finditer(r'<svg viewBox="0 0 (\d+) (\d+)"(.*?)</svg>', f.read_text(encoding="utf-8"), re.S):
                h = int(m.group(2))
                for y in re.findall(r'<text [^>]*?\by="(-?[\d.]+)"', m.group(3)):
                    self.assertTrue(0 <= float(y) <= h, f"{f.name}: text y={y} viewBox 높이 {h}")

    def test_canvas_has_diagnosis(self):
        boards = json.loads((ADMIN / "canvas.json").read_text(encoding="utf-8"))["boards"]
        self.assertIn("D01-Diagnosis.html", boards)


if __name__ == "__main__":
    unittest.main()
