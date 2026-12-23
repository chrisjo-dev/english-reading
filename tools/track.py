"""예전 지문 페이지 구역 측정 스크립트(이슈 #24, id="track-js")를 지운다.

구역 도달(section_view, points_read)은 이제 assets/track.js 가 GA 와 우리 기록(dkh_track)에 함께 보낸다
(계획 docs/funnel-analytics-plan.md 5절). 둘 다 남아 있으면 GA 에 두 번 가므로 생성기(publish.py)와
tools/repatch_late3p.py 가 이 apply() 로 예전 스크립트를 지운다. 여러 번 돌려도 같다.
"""
import re

_JS_RE = re.compile(r'<script id="track-js">.*?</script>\n', re.S)


def apply(page):
    """예전 측정 스크립트를 지운다. 없으면 그대로 돌려준다."""
    return _JS_RE.sub("", page)
