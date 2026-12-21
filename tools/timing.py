"""문장 음성(audio/s{i}.mp3, a{i}.mp3)에서 단어마다 시작과 끝 시각을 뽑아 audio/s{i}.json 으로 저장한다.
지문 화면이 이 시각으로 지금 읽는 단어를 강조한다(노래방 강조, docs/KARAOKE_PLAN.md, 시안 design/karaoke H02).

사용: python tools/timing.py en 2026-12-21        그날 문장 음성 전부(수준 b, a)
      python tools/timing.py --all [en ja de]      시각 파일이 없는 날을 모두 채운다(지난 지문)
필요: pip install faster-whisper (모델은 처음 한 번 받는다)

방법: faster-whisper 가 들은 단어와 시각을 원문 글자에 맞춘다(글자 단위 순서 맞추기). 들은 글자가 원문과 다르면
앞뒤 맞은 글자 사이로 시각을 채운다. 단위는 영어, 독일어는 띄어쓰기 단어, 일본어는 whisper 가 끊은 낱말이다.
형식: {"v": 1, "w": [["단어", 시작초, 끝초], ...]}. 단어는 화면 글자(후리가나 뺀 본문)와 같은 순서, 같은 글자다.
이미 있고 문장 글이 같으면(해시) 다시 만들지 않는다.
"""
import difflib
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from audio import plain  # noqa: E402

MODEL = {"ja": "small", "de": "small"}  # 일본어는 base 가 낱말을 자주 틀려 small. 독일어는 de-audio.yml 이 이미 받아 둔 small 을 쓴다
_models = {}


def model(lang):
    size = MODEL.get(lang, "base")
    if size not in _models:
        from faster_whisper import WhisperModel
        _models[size] = WhisperModel(size, device="cpu", compute_type="int8")
    return _models[size]


def _norm(ch):
    return ch.lower() if ch.isalnum() else ""


def ruby_spans(raw):
    """후리가나 표기({漢字|かな})의 한자 부분이 plain() 글에서 차지하는 (시작, 끝) 위치."""
    raw = re.sub(r"\*\*(.+?)\*\*", r"\1", raw)
    out, pos, k = [], 0, 0
    for m in re.finditer(r"\{([^{}|]+)\|([^{}|]+)\}", raw):
        pos += m.start() - k
        out.append((pos, pos + len(m.group(1))))
        pos += len(m.group(1)); k = m.end()
    return out


OPEN = "「『（(“"


def units(text, lang, heard, ruby=()):
    """원문을 강조 단위로 나눈 (시작, 끝) 글자 위치 목록."""
    if lang != "ja":
        return [(m.start(), m.end()) for m in re.finditer(r"\S+", text)]
    # 일본어: 들은 낱말의 경계를 원문 위치로 옮겨 쓴다. 후리가나 묶음(気象庁) 안은 끊지 않고, 여는 괄호는 뒤 낱말에 붙인다
    cuts = set()
    for c in heard:
        while 0 < c < len(text) and text[c - 1] in OPEN:
            c -= 1
        if 0 < c < len(text) and not any(a < c < b for a, b in ruby):
            cuts.add(c)
    cuts = sorted(cuts)
    edges = [0] + cuts + [len(text)]
    out = [(a, b) for a, b in zip(edges, edges[1:]) if text[a:b].strip()]
    return out


def align(text, words, lang, ruby=()):
    """words: [(단어, 시작, 끝)] (whisper). 원문 글자마다 시각을 매기고 단위마다 [글, 시작, 끝] 을 돌려준다."""
    hs, ht, hb = [], [], []  # 들은 글자, 그 글자의 시각, 낱말이 시작하는 글자인지
    for w, t0, t1 in words:
        cs = [c for c in w if _norm(c)]
        for k, c in enumerate(cs):
            hs.append(_norm(c)); hb.append(k == 0)
            ht.append(t0 + (t1 - t0) * k / max(1, len(cs)))
    ends = {}  # 들은 낱말 마지막 글자 위치 → 낱말 끝 시각
    i = 0
    for w, t0, t1 in words:
        n = sum(1 for c in w if _norm(c))
        if n:
            i += n; ends[i - 1] = t1
    os_ = [(k, _norm(c)) for k, c in enumerate(text) if _norm(c)]
    oseq = [c for _, c in os_]
    t = [None] * len(text)
    starts = []  # 들은 낱말이 시작하는 원문 글자 위치(일본어 단위 경계)
    tend = [None] * len(text)
    sm = difflib.SequenceMatcher(None, oseq, hs, autojunk=False)
    for a, b, n in sm.get_matching_blocks():
        for j in range(n):
            pos = os_[a + j][0]
            t[pos] = ht[b + j]
            if b + j in ends:
                tend[pos] = ends[b + j]
            if hb[b + j]:
                starts.append(pos)
    # 못 맞춘 글자는 앞뒤 맞은 글자 사이로 채운다
    known = [k for k in range(len(text)) if t[k] is not None]
    if not known:
        return None
    last = max(t1 for _, _, t1 in words)
    for k in range(len(text)):
        if t[k] is None:
            prev = max((p for p in known if p < k), default=None)
            nxt = min((p for p in known if p > k), default=None)
            if prev is None:
                t[k] = t[nxt]
            elif nxt is None:
                t[k] = t[prev]
            else:
                t[k] = t[prev] + (t[nxt] - t[prev]) * (k - prev) / (nxt - prev)
    out = []
    for a, b in units(text, lang, starts, ruby):
        seg = [k for k in range(a, b) if _norm(text[k])] or list(range(a, b))
        t0 = t[seg[0]]
        e = [tend[k] for k in seg if tend[k] is not None]
        t1 = max(e) if e else t[seg[-1]]
        out.append([text[a:b], round(t0, 2), round(max(t0, t1), 2)])
    # 끝 시각은 다음 단어 시작을 넘지 않게, 마지막 단어 끝은 들은 마지막 시각까지
    for k in range(len(out) - 1):
        out[k + 1][1] = max(out[k + 1][1], out[k][1])  # 시작은 앞 단어보다 늦게
        out[k][2] = min(out[k][2], out[k + 1][1])
    if out:
        out[-1][2] = round(max(out[-1][2], last), 2)
    return out


def heard(mp3, lang):
    segs, _ = model(lang).transcribe(str(mp3), language=lang, beam_size=1, word_timestamps=True, vad_filter=False)
    return [(w.word.strip(), w.start, w.end) for s in segs for w in (s.words or []) if w.word.strip()]


def _hash(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def day(lang, d, force=False):
    """그날 수준 b(s), a(a) 문장 음성의 시각 파일을 만든다. 만든 개수를 돌려준다."""
    cfile = ROOT / "content" / lang / f"{d}.json"
    out = ROOT / lang / d / "audio"
    if not cfile.exists() or not out.is_dir():
        return 0
    c = json.loads(cfile.read_text(encoding="utf-8"))
    sets = [("s", c.get("sentences") or [])]
    a = (c.get("levels") or {}).get("a")
    if a:
        sets.append(("a", a.get("sentences") or []))
    n = 0
    for key, sents in sets:
        for i, s in enumerate(sents, 1):
            mp3, js = out / f"{key}{i}.mp3", out / f"{key}{i}.json"
            if not mp3.exists():
                continue
            text = plain(s["en"]).strip()
            h, size = _hash(text), mp3.stat().st_size
            if js.exists() and not force:
                try:  # 글과 음성 파일 크기가 같으면 그대로 둔다(n 이 없는 첫 판 파일은 글만 본다)
                    old = json.loads(js.read_text(encoding="utf-8"))
                    if old.get("h") == h and old.get("n", size) == size:
                        continue
                except ValueError:
                    pass
            w = align(text, heard(mp3, lang), lang, ruby_spans(s["en"]) if lang == "ja" else ())
            if not w:
                print(f"  시각 못 뽑음: {lang} {d} {key}{i}")
                continue
            js.write_text(json.dumps({"v": 1, "h": h, "n": size, "w": w}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
            n += 1
    return n


def main(argv):
    if argv and argv[0] == "--all":
        for lang in argv[1:] or ["en", "ja", "de"]:
            for f in sorted((ROOT / "content" / lang).glob("*.json")):
                n = day(lang, f.stem)
                if n:
                    print(f"{lang} {f.stem}: {n}", flush=True)
        return
    lang, d = argv[0], argv[1]
    print(f"{lang} {d}: {day(lang, d, force='--force' in argv)}")


if __name__ == "__main__":
    main(sys.argv[1:])
