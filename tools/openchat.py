"""지문 페이지에 오픈채팅 홍보 팝업 스크립트(assets/openchat.js, 시안 design/openchat-popup O01)를 넣는다.
publish.patch_page 가 한국어 페이지에만 돌린다. 여러 번 돌려도 같다. openchat.js 를 고치면 VERSION 을 올린다."""
import re

VERSION = "1"
TAG = f'<script id="openchat-js" src="/assets/openchat.js?v={VERSION}" defer></script>\n'
TAG_RE = re.compile(r'<script id="openchat-js"[^>]*></script>\n')


def apply(page):
    if 'id="passage"' not in page:
        return page
    page = TAG_RE.sub("", page, count=1)  # 지우고 맨 뒤에 다시 넣어 순서가 매번 같게
    return page.replace("</body>", TAG + "</body>", 1)
