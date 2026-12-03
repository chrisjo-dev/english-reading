import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import openchat  # noqa: E402

PAGE = '<html><body><main id="passage"></main>\n</body></html>'


def test_passage_page_gets_script_once():
    once = openchat.apply(PAGE)
    assert once.count('id="openchat-js"') == 1
    assert openchat.apply(once) == once


def test_other_pages_untouched():
    page = "<html><body>목록</body></html>"
    assert openchat.apply(page) == page
