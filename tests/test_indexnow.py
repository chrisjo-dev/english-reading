import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import indexnow  # noqa: E402
import prepare_site  # noqa: E402


def test_only_newest_lastmod_urls_and_key_file_is_deployed():
    sm = ("<url><loc>https://dokhaehanip.com/en/</loc><lastmod>2026-12-26</lastmod></url>"
          "<url><loc>https://dokhaehanip.com/en/2026-12-25/</loc><lastmod>2026-12-25</lastmod></url>"
          "<url><loc>https://dokhaehanip.com/en/2026-12-26/</loc><lastmod>2026-12-26</lastmod></url>")
    assert indexnow.fresh_urls(sm) == ["https://dokhaehanip.com/en/", "https://dokhaehanip.com/en/2026-12-26/"]
    assert (ROOT / f"{indexnow.KEY}.txt").read_text() == indexnow.KEY
    assert f"{indexnow.KEY}.txt" in prepare_site.FILES
