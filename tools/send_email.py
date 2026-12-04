"""배포된 날짜 페이지를 확인한 뒤 Buttondown 으로 구독자에게 메일을 보낸다.

사용: BUTTONDOWN_API_KEY=... python3 tools/send_email.py en 2026-10-12
      BUTTONDOWN_API_KEY=... python3 tools/send_email.py ja 2026-10-18 --weekly   (주간 단어 복습)
      BUTTONDOWN_API_KEY=... python3 tools/send_email.py en 2026-10-14 --catchup  (그날 메일을 못 받은 구독자에게만 다시 보냄)
      BUTTONDOWN_API_KEY=... python3 tools/send_email.py en 2026-10-14 --level b --resend <실행 id> [--note "안내"]  (운영자 재발송, 원래 제목 그대로)
- 페이지와 썸네일이 200 으로 열리고 페이지에 주제어가 보일 때만 보낸다(최대 10분 대기).
- 같은 언어와 날짜로 이미 만든 메일(metadata.lang, metadata.day)이 있으면 보내지 않는다. 다시 실행해도 중복 발송되지 않는다.
- 받는 사람은 구독자 metadata.lang 으로 거른다. 영어는 "ja 등 다른 언어가 아닌" 구독자 전부.
- Buttondown 필터는 lang 값이 없는 구독자를 not_equals 에서도 빼므로, 보내기 전에 lang 이 없는 구독자를 기본 언어(en)로 채운다.
"""
import datetime
import html
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_email  # noqa: E402
import langs  # noqa: E402

API = "https://api.buttondown.com/v1"
# 메일 HTML 은 build_email 이 다 그린다. naked(틀 없이 그대로)는 유료 기능이라 2026-12-02 무렵부터 무료 계정에서 거절돼
# 머리말을 붙이지 않는 classic 을 쓴다. 맨 아래에 Buttondown 꼬리말(구독, 수신거부, Powered by)이 붙는다.
TEMPLATE = "classic"


def call(method, path, body=None):
    req = urllib.request.Request(
        API + path,
        method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Authorization": f"Token {os.environ['BUTTONDOWN_API_KEY']}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        raise SystemExit(f"Buttondown {method} {path} -> {e.code}: {e.read().decode()[:300]}")


def wait_live(url, text, extra=None, timeout_min=15):
    """url 이 200 으로 열리고 text 가 보이며, extra(썸네일 등)도 200 일 때까지 최대 timeout_min 분 기다린다.

    extra(썸네일 URL 등)도 캐시 버스팅(?v=타임스탬프)을 붙여 최신 여부를 확인한다.
    """
    n = timeout_min * 4  # 15초 간격으로 timeout_min 분
    for _ in range(n):
        try:
            with urllib.request.urlopen(url + f"?v={time.time():.0f}", timeout=15) as r:
                page = r.read().decode("utf-8")
            extra_ok = True
            if extra:
                # 썸네일도 캐시 버스팅: Pages max-age 안에서 낡은 응답을 받지 않는다
                extra_v = extra + f"?v={time.time():.0f}"
                with urllib.request.urlopen(extra_v, timeout=15) as r:
                    extra_ok = r.status == 200
            if text in page and extra_ok:
                return
        except urllib.error.URLError:
            pass
        time.sleep(15)
    raise SystemExit(f"페이지가 열리지 않아 메일을 보내지 않음: {url}")


def audience(lang, level="b"):
    """구독자 언어+수준 필터.
    기본 언어(영어)는 다른 언어로 표시된 구독자만 빼고, 수준 필터를 추가한다.
    level="a": level=="a" 구독자만.
    level="b"(기본): level!="a" 구독자. fill_missing_level() 호출 후에 사용해야 한다.
    level=None: 수준 필터 없음 (단계적 배포 초기 등 level 기능 이전 호환).
    """
    if lang == langs.DEFAULT:
        rules = [{"field": "subscriber.metadata.lang", "operator": "not_equals", "value": other} for other in langs.LANGS if other != lang]
    else:
        rules = [{"field": "subscriber.metadata.lang", "operator": "equals", "value": lang}]
    if level == "a":
        rules.append({"field": "subscriber.metadata.level", "operator": "equals", "value": "a"})
    elif level == "b":
        rules.append({"field": "subscriber.metadata.level", "operator": "not_equals", "value": "a"})
    # level=None: 수준 필터 추가 안 함
    return {"predicate": "and", "groups": [], "filters": rules}


def subscribers():
    path = "/subscribers?page_size=100"
    while path:
        data = call("GET", path)
        yield from data["results"]
        nxt = data.get("next")
        path = nxt.split("/v1", 1)[1] if nxt else None


def fill_missing_lang():
    """구독 폼을 거치지 않은 구독자(기본 구독 페이지, 예전 폼)는 lang 이 없어 필터에서 빠진다. 기본 언어로 채운다."""
    for sub in subscribers():
        meta = sub.get("metadata") or {}
        if sub.get("type") in ("regular", "unactivated") and not meta.get("lang"):
            call("PATCH", f"/subscribers/{sub['id']}", {"metadata": {**meta, "lang": langs.DEFAULT}})
            print(f"lang 채움: {sub['id']} -> {langs.DEFAULT}")


def default_level(lang):
    """수준을 고르지 않은 구독자의 기본 수준. 언어별 default_level 플래그(일본어는 a), 없으면 중급(b)."""
    return langs.LANGS.get(lang or langs.DEFAULT, {}).get("default_level", "b")


def fill_missing_level():
    """level 키가 없는 구독자는 not_equals 필터에서 빠진다. 그 구독자 언어의 기본 수준(default_level)으로 채운다.
    일본어는 원래 수준 입력이 없던 양식이라 빈 구독자를 기초(a)로 채운다. 이미 값이 있는 구독자는 건드리지 않는다.
    fill_missing_lang() 다음에 불러야 lang 이 비어 있지 않다.
    """
    for sub in subscribers():
        meta = sub.get("metadata") or {}
        if sub.get("type") in ("regular", "unactivated") and not meta.get("level"):
            lv = default_level(meta.get("lang"))
            call("PATCH", f"/subscribers/{sub['id']}", {"metadata": {**meta, "level": lv}})
            print(f"level 채움: {sub['id']} -> {lv}")


def recent_emails(pages=5):
    path = "/emails?ordering=-creation_date"
    for _ in range(pages):
        data = call("GET", path)
        yield from data["results"]
        nxt = data.get("next")
        if not nxt:
            return
        path = nxt.split("/v1", 1)[1]


# 수준 필터 없이(기초 구독자 포함) 보낸 메일은 metadata.level 에 이 값을 적는다. Buttondown 이 null 값을 지울 수 있어 문자열로 남긴다.
LEVEL_ALL = "all"


def meta_level(level):
    return LEVEL_ALL if level is None else level


def same_issue(meta, lang, key, value, level="b"):
    """예전(언어 구분 전) 메일은 metadata.lang 이 없고 모두 영어였다. level 키 없는 기존 메일은 중급(b)으로 취급."""
    return (meta.get(key) == value
            and meta.get("lang", langs.DEFAULT) == lang
            and (meta.get("level") or "b") == meta_level(level))


def send(mail, lang, key, value, level="b", extra_meta=None):
    """같은 언어+수준, 같은 key 값의 메일이 이미 있으면 보내지 않는다. 다시 실행해도 중복 발송되지 않는다."""
    draft = None
    for e in recent_emails():
        if not same_issue(e.get("metadata") or {}, lang, key, value, level):
            continue
        if e["status"] == "draft":
            # 지난 실행이 초안만 만들고 실패한 경우: 그 초안을 최신 내용으로 고쳐 다시 보낸다.
            draft = call("PATCH", f"/emails/{e['id']}", {**mail, "template": TEMPLATE, "filters": audience(lang, level)})
            break
        if e["status"] in ("errored", "throttled"):
            # 일부 구독자에게 나갔을 수 있으므로 자동으로 다시 보내지 않고 실패로 드러낸다.
            raise SystemExit(f"Buttondown 발송 오류 상태라 확인 필요: {e['id']} ({e['status']})")
        print(f"이미 처리한 메일이 있어 건너뜀: {e['id']} ({e['status']})")
        return
    fill_missing_lang()
    if level is not None:
        fill_missing_level()
    metadata = {"lang": lang, key: value, "level": meta_level(level)}
    if extra_meta:
        metadata.update(extra_meta)
    if draft is None:
        draft = call("POST", "/emails", {**mail, "status": "draft", "template": TEMPLATE,
                                          "filters": audience(lang, level), "metadata": metadata})
    release(draft["id"], mail["body"])
    wait_sent(draft["id"])


# Buttondown 은 발송 패턴이 이상하면 계정을 사람 검토로 멈춘다(2026-11-18 13:09 KST 일시 정지: 5시간 늦은
# 예약 보충이 소량 발송을 몇 번 더 하고 같은 메일을 다시 보내려다 email_duplicate 로 거절당한 직후).
# 그래서 모든 발송(send, catchup, announce)은 release() 한 곳을 지나고, 아래에 걸리면 보내지 않고 실패로 드러낸다.
DAILY_SEND_LIMIT = 20  # 평소 하루 최대는 본 메일 6 + 보충 6 + 주간 3 + 안내 1 = 16


def release(email_id, body, now=None):
    """초안 email_id 를 발송한다. 24시간 안에 보낸 메일이 상한을 넘었거나, 같은 본문을 이미 보냈으면 막는다."""
    now = now or datetime.datetime.now(datetime.timezone.utc)
    recent = []
    for e in recent_emails():
        if e.get("id") == email_id or e.get("status") == "draft":
            continue
        try:
            at = datetime.datetime.fromisoformat((e.get("publish_date") or e.get("creation_date") or "").replace("Z", "+00:00"))
        except ValueError:
            continue
        if (now - at).total_seconds() < 86400:
            recent.append(e)
    if len(recent) >= DAILY_SEND_LIMIT:
        raise SystemExit(f"24시간 발송 상한({DAILY_SEND_LIMIT}통)에 걸려 보내지 않음: {email_id}. 이상 발송인지 확인하세요.")
    # 목록 응답에 본문이 빠져 있으면(API 문서에 명시가 없다) 한 통씩 받아 비교한다. 24시간 안 메일은 상한 20통 미만이다.
    same = next((e for e in recent if body and
                 (e["body"] if "body" in e else call("GET", f"/emails/{e['id']}").get("body")) == body), None)
    if same:
        raise SystemExit(f"같은 본문을 24시간 안에 이미 보냄({same['id']}). Buttondown 이 중복으로 막으므로 보내지 않음: {email_id}")
    call("PATCH", f"/emails/{email_id}", {"status": "about_to_send"})


def wait_sent(email_id):
    """about_to_send 로 바꾼 메일이 sent 가 될 때까지 기다린다(send, tools/announce.py)."""
    status = None
    for _ in range(30):
        status = call("GET", f"/emails/{email_id}")["status"]
        if status == "sent":
            print(f"sent {email_id}")
            return
        time.sleep(10)
    # in_flight 는 Buttondown 큐에 대기 중인 상태로, 곧 발송될 가능성이 높다. 경고만 남기고 계속 진행한다.
    # 그 외 상태(errored, throttled 등)는 실제 실패이므로 종료한다.
    if status == "in_flight":
        print(f"::warning::발송 대기 중(in_flight): {email_id} — Buttondown 큐에 있어 정상 발송될 가능성이 높습니다. 수동 확인을 권장합니다.")
        return
    raise SystemExit(f"발송 상태 확인 실패: {email_id} ({status})")


def wants(sub, lang, level="b"):
    """audience() 와 같은 기준으로, 이 구독자가 lang+level 메일을 받아야 하는지."""
    if sub.get("type") != "regular":
        return False
    sub_lang = (sub.get("metadata") or {}).get("lang") or langs.DEFAULT
    sub_level = (sub.get("metadata") or {}).get("level") or default_level(sub_lang)
    # 언어 필터
    if lang == langs.DEFAULT:
        if sub_lang in set(langs.LANGS) - {lang}:
            return False
    elif sub_lang != lang:
        return False
    # 수준 필터
    if level == "a":
        return sub_level == "a"
    elif level is None:
        return True  # 수준 필터 없음: 해당 언어 구독자 전체
    else:
        return sub_level != "a"


def reached(email_id):
    """이 메일에 대해 Buttondown 이벤트(전달, 반송 등)가 하나라도 남은 구독자. 반송된 주소도 다시 보내지 않는다."""
    path = f"/events?email_id={email_id}"
    seen = set()
    while path:
        data = call("GET", path)
        seen.update(e["subscriber_id"] for e in data["results"] if e.get("subscriber_id"))
        nxt = data.get("next")
        path = nxt.split("/v1", 1)[1] if nxt else None
    return seen


def recently_sent(sent_at: str, now: datetime.datetime) -> bool:
    """본 메일 발송 시각이 now 기준 30분 이내이면 True 를 반환한다(테스트 가능한 순수 함수).

    sent_at 은 Buttondown API 의 publish_date 또는 creation_date 문자열(ISO 8601).
    """
    try:
        sent = datetime.datetime.fromisoformat(sent_at.replace("Z", "+00:00"))
        if sent.tzinfo is None:
            sent = sent.replace(tzinfo=datetime.timezone.utc)
        now_utc = now.astimezone(datetime.timezone.utc) if now.tzinfo else now.replace(tzinfo=datetime.timezone.utc)
        return (now_utc - sent).total_seconds() < 1800
    except (ValueError, TypeError, AttributeError):
        return False


def catchup(lang, day, level="b"):
    """그날 본 메일과 이전 보충 메일을 받지 못한 구독자에게만 같은 지문을 보낸다.

    본 메일 발송 직후에는 전달 이벤트가 늦게 쌓일 수 있으므로, 발송 뒤 충분히 지나서 수동으로 실행한다.
    기초 지문이 없어 본 메일을 level=None(전체 대상)으로 보낸 경우도 같이 인식한다.
    """
    L = langs.LANGS.get(lang, {})
    if not L.get("email", True):
        print(f"이 언어는 아직 메일을 보내지 않습니다 (email=False, {lang}). 종료합니다.")
        return
    catchup_tag_prefix = f"{lang}:{day}:{level}"

    def _is_main(meta):
        return (same_issue(meta, lang, "day", day, level) or
                same_issue(meta, lang, "day", day, None))

    issues = [e for e in recent_emails(pages=10)
              if e["status"] == "sent" and (
                  _is_main(e.get("metadata") or {})
                  or (e.get("metadata") or {}).get("catchup_of") == catchup_tag_prefix)]
    if not any(_is_main(e.get("metadata") or {}) for e in issues):
        # 본 발송이 페이지 배포 지연(wait_live 시간 초과)으로 빠진 날은 보충 대신 본 메일을 보낸다(2026-11-10 ja).
        # 지난 날짜는 늦은 본 메일이 되므로 자동으로 보내지 않는다. send() 가 같은 메일의 중복 발송을 막는다.
        today = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).date().isoformat()
        if day != today:
            raise SystemExit(f"{lang} {day} level={level} 본 메일이 없어 보충 발송하지 않음. 본 발송부터 하세요.")
        print(f"{lang} {day} level={level} 본 메일이 없어 본 메일을 보냅니다")
        main(lang, day, level)
        return

    # 보충은 하루 한 번만 보낸다. 두 번째 보충은 첫 보충과 본문이 같아 Buttondown 이 중복 메일(email_duplicate)로 막는다.
    # (2026-11-18 몇 시간 늦게 돈 예약 실행 두 번이 이 때문에 실패했다)
    if any((e.get("metadata") or {}).get("catchup_of") == catchup_tag_prefix for e in issues):
        print(f"오늘 보충은 이미 보냄 ({lang} {day} level={level})")
        return

    # 본 메일이 30분 이내에 발송됐으면 전달 이벤트가 아직 쌓이는 중일 수 있다. 건너뜀.
    main_emails = [e for e in issues if _is_main(e.get("metadata") or {})]
    # 실제 발송된 level 확인: level=None 이면 기초 지문 없어 전체 대상으로 보낸 경우
    effective_level = (main_emails[0].get("metadata") or {}).get("level", level) if main_emails else level
    if effective_level == LEVEL_ALL:
        effective_level = None
    now_utc = datetime.datetime.now(datetime.timezone.utc)
    for mi in main_emails:
        sent_at = mi.get("publish_date") or mi.get("creation_date") or ""
        if recently_sent(sent_at, now_utc):
            print("본 메일 발송 30분 이내라 이번 보충은 건너뜀")
            return
    fill_missing_lang()
    got = set().union(*(reached(e["id"]) for e in issues))
    targets = [sub for sub in subscribers() if wants(sub, lang, effective_level) and sub["id"] not in got]
    if not targets:
        print(f"보충 대상 없음 ({lang} {day} level={level})")
        return
    tag = f"{lang}:{day}:{level}:{len(issues)}"
    for sub in targets:
        call("PATCH", f"/subscribers/{sub['id']}", {"metadata": {**(sub.get("metadata") or {}), "catchup": tag}})
    try:
        mail = build_email.build(lang, day, level)
        if mail is None:
            print(f"기초 콘텐츠 없음, 보충 건너뜀 ({lang} {day} level={level})")
            return
        note = ('<p style="max-width:560px;margin:0 auto 8px;font-size:13px;color:#6b7684;text-align:center;">'
                '아침에 받지 못하신 분께 다시 보내 드려요.</p>\n')
        mail["body"] = mail["body"].replace('<table role="presentation"', note + '<table role="presentation"', 1)
        draft = call("POST", "/emails", {**mail, "status": "draft", "template": TEMPLATE,
                                          "filters": {"predicate": "and", "groups": [], "filters": [
                                              {"field": "subscriber.metadata.catchup", "operator": "equals", "value": tag}]},
                                          "metadata": {"lang": lang, "level": meta_level(effective_level), "catchup_of": catchup_tag_prefix}})
        release(draft["id"], mail["body"])
        for _ in range(30):
            status = call("GET", f"/emails/{draft['id']}")["status"]
            if status == "sent":
                print(f"catch-up sent {draft['id']} to {len(targets)}")
                break
            time.sleep(10)
        else:
            # in_flight 는 큐 대기 상태, 경고만 남긴다. 다른 상태는 실패로 처리한다.
            if status == "in_flight":
                print(f"::warning::보충 발송 대기 중(in_flight): {draft['id']} — Buttondown 큐에 있습니다.")
            else:
                raise SystemExit(f"보충 발송 상태 확인 실패: {draft['id']} ({status})")
    finally:
        # 발송 대상 표시는 남겨 두지 않는다. 다음 보충은 이벤트 기록으로 다시 계산한다.
        for sub in targets:
            meta = {k: v for k, v in (sub.get("metadata") or {}).items() if k != "catchup"}
            try:
                call("PATCH", f"/subscribers/{sub['id']}", {"metadata": meta})
            except SystemExit as exc:
                print(f"표시 정리 실패, 다음 구독자로 계속: {sub['id']} {exc}")


def with_note(mail, note):
    """운영자가 다시 보낼 때 적은 안내 한 줄을 본문 맨 위에 넣는다. 비우면 원래 메일 그대로다."""
    if not note:
        return mail
    p = ('<p style="max-width:560px;margin:0 auto 8px;font-size:13px;color:#6b7684;text-align:center;">'
         f'{html.escape(note)}</p>\n')
    return {**mail, "body": mail["body"].replace('<table role="presentation"', p + '<table role="presentation"', 1)}


def main(lang, day, level="b", resend=None, note=""):
    """resend 는 운영자가 그날 메일을 다시 보낼 때 주는 실행 표시(resend 워크플로의 run id)다.
    metadata 키가 'resend' 라 본 메일 중복 막기와 보충 발송에 섞이지 않는다.
    같은 실행을 재시도하면 건너뛰고, 새로 실행하면 또 보낸다."""
    key, value = ("resend", f"{day}:{resend}") if resend else ("day", day)
    fix = lambda m: with_note(m, note)
    L = langs.LANGS.get(lang, {})
    if not L.get("email", True):
        print(f"이 언어는 아직 메일을 보내지 않습니다 (email=False, {lang}). 종료합니다.")
        return
    url_base = f"{build_email.SITE}/{lang}/{day}/"
    wait_live(url_base, build_email.parse(lang, day)["topic"], url_base + "thumb.png")
    if level == "a":
        mail = build_email.build(lang, day, "a")
        if mail is None:
            print(f"기초 지문 없음, 중급 메일에 포함됨 ({lang} {day})")
            return  # exit 0: 중급(b) 발송 시 이미 a-구독자 포함
        send(fix(mail), lang, key, value, level="a")
        return
    # level == "b": 기초 지문이 없으면 a-구독자도 중급 메일에 포함한다(수준 필터 없음)
    mail = build_email.build(lang, day, "b")
    has_level_a = build_email.build(lang, day, "a") is not None
    effective_level = "b" if has_level_a else None
    send(fix(mail), lang, key, value, level=effective_level)


def main_weekly(lang, end):
    L = langs.LANGS.get(lang, {})
    if not L.get("email", True):
        print(f"이 언어는 아직 메일을 보내지 않습니다 (email=False, {lang}). 종료합니다.")
        return
    import weekly
    mail = weekly.build_email(lang, end)
    url = mail.pop("url")
    wait_live(url, weekly.span(end))
    send(mail, lang, "week", end)


if __name__ == "__main__":
    langs.get(sys.argv[1])
    # --level b 또는 --level a 파라미터 파싱 (그 외 값은 오류)
    level = "b"
    if "--level" in sys.argv:
        li = sys.argv.index("--level")
        if li + 1 < len(sys.argv):
            level = sys.argv[li + 1]
        if level not in ("a", "b"):
            raise SystemExit(f"--level 값이 올바르지 않습니다: {level!r}. 'a' 또는 'b' 만 허용합니다.")
    if "--weekly" in sys.argv:
        main_weekly(sys.argv[1], sys.argv[2])
    elif "--catchup" in sys.argv:
        catchup(sys.argv[1], sys.argv[2], level)
    else:
        arg = lambda flag: sys.argv[sys.argv.index(flag) + 1] if flag in sys.argv else None
        main(sys.argv[1], sys.argv[2], level, resend=arg("--resend"), note=arg("--note") or "")
