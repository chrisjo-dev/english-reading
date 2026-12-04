"""실패한 워크플로 로그를 언어별 Slack 글로 나눈다(.github/workflows/notify.yml 이 부른다).

입력: stdin 에 `gh run view <id> --log-failed` 출력, 환경 변수 NAME, TITLE, RUN_URL, TRIGGER.
출력: Slack 웹훅에 보낼 JSON 을 한 줄에 하나씩. 오류 줄에 언어(en:, ja:, de:)가 있으면 언어마다 한 글,
언어 없는 오류만 있거나 오류 줄을 못 찾으면 예전처럼 글 하나.
"""
import json
import os
import re
import sys

LANGS = {"ja": "일본어", "en": "영어", "de": "독일어"}  # 사용자가 정한 순서
STAMP = re.compile(r"^\d{4}-\d{2}-\d{2}T[\d:.]+Z\s*")


def lang_of(token):
    return [l for l in LANGS if re.search(rf"(^|[^a-z]){l}:", token)]


def error_lines(log):
    """로그에서 사람에게 보일 실패 줄만(스크립트 원문 echo 와 'exit code' 줄은 뺀다)."""
    out = []
    for raw in log.splitlines():
        if "\x1b[36;1m" in raw or "[36;1m" in raw:
            continue
        text = STAMP.sub("", raw.split("\t")[-1]).strip()
        if text.startswith("##[error]"):
            text = text[len("##[error]"):].strip()
        elif "failed:" not in text:
            continue
        if text and not text.startswith("Process completed with exit code") and text not in out:
            out.append(text)
    return out


def split(lines):
    """{언어: [그 언어 몫만 남긴 줄]}, [언어 없는 줄]."""
    by, rest = {}, []
    for line in lines:
        toks = line.split()
        found = [l for l in LANGS if any(l in lang_of(t) for t in toks)]
        if not found:
            rest.append(line)
            continue
        first = next(i for i, t in enumerate(toks) if lang_of(t))
        head = toks[:first]
        for l in found:
            mine = [t for t in toks[first:] if l in lang_of(t) or not lang_of(t)]
            by.setdefault(l, []).append(" ".join(head + mine))
    return by, rest


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def messages(log, name, title, url, trigger):
    by, rest = split(error_lines(log))
    if not by and rest and name == "de-audio":  # 독일어 음성 워크플로는 오류 줄에 언어가 없다
        by, rest = {"de": rest}, []
    link = f"<{url}|실행 기록 보기>"
    if not by:
        body = "".join(f"\n• {esc(x)}" for x in rest[:5])
        return [{"text": f"🔴 {name} 실패({trigger}): {esc(title)}{body}\n{link}"}]
    out = []
    for l in LANGS:
        if l in by:
            body = "".join(f"\n• {esc(x)}" for x in by[l])
            out.append({"text": f"🔴 {LANGS[l]} 지문: {name} 실패({trigger}){body}\n{link}"})
    if rest:
        body = "".join(f"\n• {esc(x)}" for x in rest[:5])
        out.append({"text": f"🔴 공통: {name} 실패({trigger}){body}\n{link}"})
    return out


if __name__ == "__main__":
    e = os.environ
    for m in messages(sys.stdin.read(), e.get("NAME", ""), e.get("TITLE", ""), e.get("RUN_URL", ""), e.get("TRIGGER", "")):
        print(json.dumps(m, ensure_ascii=False))
