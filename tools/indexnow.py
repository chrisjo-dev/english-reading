"""배포 뒤 바뀐 주소를 IndexNow(Bing, Naver, Yandex 등이 함께 쓰는 알림)로 알린다. Bing 색인은 Copilot, ChatGPT 검색이 쓴다.

사이트맵에서 lastmod 가 가장 새 날짜인 주소(그날 지문, 언어 모음, 분야 페이지)만 보낸다. 실패해도 배포는 이미 끝났으니 경고만 남긴다.
키 파일은 사이트 루트의 <KEY>.txt 다(공개되는 확인용 값이라 비밀이 아니다).
"""
import json
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KEY = "7d00e0cf6893f209edb88bc03667a2a8"
HOST = "dokhaehanip.com"


def fresh_urls(sitemap):
    rows = re.findall(r"<loc>([^<]+)</loc><lastmod>([^<]+)</lastmod>", sitemap)
    newest = max(lm for _, lm in rows)
    return [u for u, lm in rows if lm == newest]


def main():
    urls = fresh_urls((ROOT / "sitemap.xml").read_text(encoding="utf-8"))[:10000]
    body = json.dumps({"host": HOST, "key": KEY, "keyLocation": f"https://{HOST}/{KEY}.txt", "urlList": urls}).encode()
    req = urllib.request.Request("https://api.indexnow.org/indexnow", data=body, headers={"Content-Type": "application/json; charset=utf-8"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            print(f"IndexNow {r.status}: {len(urls)}개 주소")
    except Exception as e:  # noqa: BLE001
        print(f"::warning::IndexNow 알림 실패: {e}", file=sys.stderr)


if __name__ == "__main__":
    main()
