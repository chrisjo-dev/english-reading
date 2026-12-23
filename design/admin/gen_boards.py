"""독해한입 어드민 목업 보드 A01~A11을 만든다. 숫자는 모두 예시다.
계획: docs/funnel-analytics-plan.md 11절. 돌리기: python3 design/admin/gen_boards.py
"""
import pathlib

OUT = pathlib.Path(__file__).resolve().parent / "boards"

NAV = [
    ("A01-WebFunnel.html", "웹 퍼널"), ("A02-AppFunnel.html", "앱 퍼널"), ("A03-Passages.html", "지문별"),
    ("A04-Join.html", "가입 안"), ("A05-Daily.html", "날짜별과 재방문"), ("A06-Clicks.html", "누른 곳"),
    ("A07-Mail.html", "메일"), ("A08-Problems.html", "문제 있는 곳"), ("A09-Journey.html", "한 사람의 여정"),
    ("A10-Realtime.html", "실시간"), ("A11-Alerts.html", "알림과 바뀐 시점"),
]
GROUPS = {0: "흐름", 4: "추이", 7: "문제와 사람", 9: "운영"}


def page(file, title, body, picks=True, note="예시 숫자, 기기 기준, 운영자와 시험과 봇 뺌"):
    nav = []
    for i, (f, name) in enumerate(NAV):
        if i in GROUPS:
            nav.append(f'<div class="grp">{GROUPS[i]}</div>')
        nav.append(f'<a href="#" class="{"on" if f == file else ""}">{name}</a>')
    pk = ('<span class="pick">기간 <b>최근 7일</b></span><span class="pick">유입 <b>전체</b></span>'
          '<span class="pick">화면 <b>전체</b></span><span class="pick">언어 <b>전체</b></span>'
          '<span class="pick">수준 <b>전체</b></span>') if picks else ""
    html = f"""<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>독해한입 운영 {title}</title><link rel="stylesheet" href="../shared/tokens.css"><link rel="stylesheet" href="../shared/admin.css"></head>
<body><div class="app"><nav class="side"><div class="brand"><img src="../assets/duck.png" alt=""><div>독해한입<small>운영 화면</small></div></div>{"".join(nav)}
<div class="who">운영자<br>카카오 로그인</div></nav>
<main class="main"><div class="top"><h1>{title}</h1><span class="note">{note}</span>{pk}</div>
{body}
</main></div></body></html>
"""
    (OUT / file).write_text(html, encoding="utf-8")


def funnel_svg(steps, worst, w=1080):
    """steps: [(이름, 수, 걸린 시간 또는 None)]. worst: 가장 큰 이탈 단계 번호."""
    top = steps[0][1]
    rows, y = [], 4
    for i, (name, n, t) in enumerate(steps):
        bw = max(6, round(600 * n / top))
        color = "var(--coral)" if i == worst else "var(--blue)"
        rows.append(f'<text x="0" y="{y + 20}" font-size="14" fill="var(--ink)" font-weight="600">{i + 1}. {name}</text>'
                    f'<rect x="200" y="{y}" width="600" height="30" rx="6" fill="var(--line-soft)"/>'
                    f'<rect x="200" y="{y}" width="{bw}" height="30" rx="6" fill="{color}"/>'
                    f'<text x="{210 + bw}" y="{y + 20}" font-size="14" font-weight="800" fill="var(--ink)">{n:,}</text>')
        if i:
            prev = steps[i - 1][1]
            pct = round(100 * n / prev)
            cl = "var(--coral)" if i == worst else "var(--sub)"
            rows.append(f'<text x="840" y="{y + 20}" font-size="12" font-weight="600" fill="var(--blue)">떠난 사람 보기</text>'
                        f'<text x="{w}" y="{y + 13}" font-size="13" text-anchor="end" fill="{cl}" font-weight="{700 if i == worst else 500}">{pct}% 남음, {prev - n:,}명 떠남</text>'
                        f'<text x="{w}" y="{y + 29}" font-size="12" text-anchor="end" fill="var(--muted)">앞 단계에서 {t}</text>')
        y += 52
    return f'<svg viewBox="0 0 {w} {y}" width="100%" role="img" aria-label="퍼널 단계별 남은 사람">{"".join(rows)}</svg>'


def funnel_small(steps, worst):
    """좁은 칸용: 이름과 숫자를 위 줄, 막대를 아래 줄에 둔다."""
    top = steps[0][1]
    rows, y = [], 0
    for i, (name, n, t) in enumerate(steps):
        bw = max(6, round(560 * n / top))
        color = "var(--coral)" if i == worst else "var(--blue)"
        right = ""
        if i:
            prev = steps[i - 1][1]
            cl = "var(--coral)" if i == worst else "var(--sub)"
            right = (f'<text x="560" y="{y + 16}" font-size="14" text-anchor="end" fill="{cl}" font-weight="{800 if i == worst else 500}">'
                     f'{round(100 * n / prev)}% 남음, {prev - n:,}명 떠남, {t}</text>')
        rows.append(f'<text x="0" y="{y + 16}" font-size="15" font-weight="700" fill="var(--ink)">{i + 1}. {name} <tspan font-weight="800">{n:,}</tspan></text>{right}'
                    f'<rect x="0" y="{y + 26}" width="560" height="16" rx="5" fill="var(--line-soft)"/>'
                    f'<rect x="0" y="{y + 26}" width="{bw}" height="16" rx="5" fill="{color}"/>')
        y += 62
    return f'<svg viewBox="0 0 560 {y}" width="100%" role="img" aria-label="단계별 남은 수">{"".join(rows)}</svg>'


def table(head, rows, num_from=1, sel=None):
    th = "".join(f'<th class="{"n" if i >= num_from else ""}">{h}</th>' for i, h in enumerate(head))
    trs = []
    for r, row in enumerate(rows):
        tds = "".join(f'<td class="{"n" if i >= num_from else ""}">{c}</td>' for i, c in enumerate(row))
        trs.append(f'<tr class="{"sel" if sel == r else ""}">{tds}</tr>')
    return f'<table><thead><tr>{th}</tr></thead><tbody>{"".join(trs)}</tbody></table>'


def panel(title, sub, inner, csv=True):
    return (f'<div class="panel"><h2>{title}{"<span class=csv>CSV 받기</span>" if csv else ""}</h2>'
            f'{f"<p class=sub>{sub}</p>" if sub else ""}{inner}</div>')


def kpis(items):
    out = []
    for label, num, diff, good in items:
        cl = "good" if good else ("bad" if good is False else "note")
        out.append(f'<div class="panel kpi"><div class="label">{label}</div><div class="num">{num}</div><div class="diff {cl}">{diff}</div></div>')
    return f'<div class="grid4">{"".join(out)}</div>'


# A01 웹 퍼널 --------------------------------------------------------------
web = [("들어옴", 2400, None), ("지문 펼침", 1780, "9초"), ("지문 읽음", 980, "2분 40초"),
       ("학습함", 540, "1분 10초"), ("가입 권유 봄", 410, "40초"), ("가입 시작", 128, "6초"), ("가입 완료", 95, "38초")]
page("A01-WebFunnel.html", "웹 퍼널",
     '<div class="live"><span class="dot"></span><strong>지금 들어와 있는 사람 <b>12</b>명</strong>'
     '<span>웹 10, iOS 1, 안드로이드 1 (최근 5분, 30초마다 새로 고침)</span><a href="#A10">실시간 보기</a></div>'
     '<div class="lead"><strong>가장 많이 떠나는 곳: 가입 권유 봄 → 가입 시작</strong>'
     '<span>앞 단계 대비 31%만 남았어요(282명 떠남). 권유는 단어 잠금, 구독 카드, 내 정보에서 본 것만 셉니다(위 메뉴 로그인 단추는 뺌)</span></div>'
     + panel("단계별로 남은 사람", "같은 기기가 앞 단계를 한 뒤에 다음 단계를 해야 셉니다. 오른쪽 아래는 앞 단계에서 걸린 시간 중간값. 떠난 사람 보기는 그 단계에서 멈춘 기기 목록과 여정으로 갑니다", funnel_svg(web, 5))
     + '<div class="grid3">'
     + panel("유입과 캠페인별", "들어온 기기 중 지문 읽음, 가입 완료 비율",
             table(["유입", "캠페인", "들어옴", "읽음", "가입"],
                   [["검색", '<span class="note">없음</span>', "1,120", "44%", "3.9%"],
                    ["메일", '<span class="note">daily-en-b-12-22</span>', "520", "71%", "<span class=good>6.2%</span>"],
                    ["SNS", '<span class="note">threads-dec</span>', "310", "22%", "<span class=bad>1.6%</span>"],
                    ["직접", '<span class="note">없음</span>', "450", "35%", "4.0%"]], num_from=2))
     + panel("언어와 수준별", "같은 비율을 언어와 수준으로",
             table(["언어", "수준", "들어옴", "읽음", "가입"],
                   [["영어", "중급", "1,060", "43%", "4.2%"], ["영어", "기초", "520", "38%", "3.3%"],
                    ["일본어", "N3", "430", "41%", "4.4%"], ["독일어", "중급", "390", "37%", "3.6%"]], num_from=2))
     + panel("기기별", "앱 안 브라우저는 따로",
             table(["기기", "브라우저", "들어옴", "가입"],
                   [["휴대폰", "전체", "1,640", "3.6%"], ["휴대폰", "카카오톡 안", "380", "<span class=bad>1.8%</span>"],
                    ["컴퓨터", "전체", "620", "5.0%"], ["태블릿", "전체", "140", "3.6%"]], num_from=2))
     + '</div>')

# A02 앱 퍼널 ---------------------------------------------------------------
app = [("첫 실행", 420, None), ("첫 화면에서 고름", 388, "11초"), ("첫 지문 열기", 301, "24초"),
       ("첫 지문 읽음", 168, "3분 5초"), ("학습함", 101, "1분 30초")]
two = table(["단계", "가입하고 시작(152)", "일단 둘러볼래요(236)"],
            [["첫 지문 열기", "88%(134)", "71%(167)"], ["첫 지문 읽음", "64%(86)", "49%(82)"],
             ["학습함", "70%(60)", "<span class=bad>50%(41)</span>"], ["다음 날 다시 옴", "46%", "29%"]], num_from=1)
page("A02-AppFunnel.html", "앱 퍼널",
     '<div class="lead"><strong>가장 많이 떠나는 곳: 첫 지문 열기 → 첫 지문 읽음</strong>'
     '<span>앞 단계 대비 56%만 남았어요(133명 떠남). 알림 켬은 처음 홈에서 묻기 때문에 단계에서 빼고 옆에 따로 셉니다</span></div>'
     + '<div class="grid2">'
     + panel("단계별로 남은 설치", "설치 번호 기준. 다음 날 다시 옴은 날짜별과 재방문 화면에서 봅니다", funnel_small(app, 3) + '<p class="sub" style="margin-top:8px">단계 숫자를 누르면 그 단계에서 멈춘 설치 목록과 여정으로 갑니다</p>')
     + '<div style="display:flex;flex-direction:column;gap:16px">'
     + kpis([("알림 켠 비율", "47%", "첫 실행 기기 중 한 번이라도 켬", None)]).replace('grid4', 'grid1x')
     + panel("첫 화면 선택별", "고른 쪽마다 다음 단계 비율(설치 수)", two)
     + '</div></div>'
     + '<div class="grid2e">'
     + panel("플랫폼과 버전별", "첫 실행 중 학습함까지 간 비율",
             table(["플랫폼", "버전", "첫 실행", "학습함"],
                   [['<span class="tag ios">iOS</span>', "1.2", "180", "29%"], ['<span class="tag ios">iOS</span>', "1.1", "120", "19%"],
                    ['<span class="tag and">안드로이드</span>', "1.2", "120", "22%"]], num_from=2))
     + panel("알림 켬과 재방문", "알림을 켠 설치와 안 켠 설치의 7일 안 재방문",
             table(["알림", "설치", "다음 날", "7일 안"],
                   [["켬", "197", "48%", "<span class=good>61%</span>"], ["안 켬", "223", "27%", "34%"]], num_from=1))
     + '</div>')

# A03 지문별 ----------------------------------------------------------------
rows = [
    ["12/22", "영어", "중급", "How a Microwave Oven Heats Food", "612", "52%", "31%", "<span class=warn>18%</span>", "78%", "radiation, molecule", "41 / 6"],
    ["12/22", "일본어", "N3", "コンビニのおでん", "240", "47%", "38%", "22%", "71%", "具, 煮込む", "19 / 2"],
    ["12/22", "독일어", "중급", "Der Weihnachtsmarkt", "188", "44%", "26%", "24%", "69%", "Glühwein, Bude", "12 / 3"],
    ["12/21", "영어", "중급", "88년 만에 찾은 미국의 새 포유류", "702", "<span class=good>61%</span>", "35%", "14%", "81%", "species, survey", "58 / 4"],
    ["12/21", "영어", "기초", "A New Mammal After 88 Years", "300", "55%", "40%", "16%", "84%", "found, forest", "22 / 1"],
    ["12/20", "영어", "중급", "Why Ice Floats", "590", "<span class=bad>36%</span>", "22%", "<span class=bad>33%</span>", "64%", "density, lattice", "<span class=bad>18 / 14</span>"],
]
page("A03-Passages.html", "지문별",
     panel("지문마다", "펼친 기기 기준 비율. 빨리 떠남은 30초 안에 스크롤 25% 못 가고 떠남. 단어는 발음 단추를 많이 누른 것. 줄을 누르면 그 지문의 떠난 위치와 누른 곳으로 갑니다",
           table(["날짜", "언어", "수준", "제목", "펼침", "읽음", "듣기 끝", "빨리 떠남", "문제 정답률", "많이 누른 단어", "반응 좋음 / 아쉬움"], rows, num_from=4, sel=5))
     + '<div class="grid2e">'
     + panel("12/20 Why Ice Floats: 어디까지 읽었나", "문장마다 화면에 보인 기기 비율",
             '<svg viewBox="0 0 520 170" width="100%">' + "".join(
                 f'<rect x="{20 + i * 48}" y="{150 - h}" width="34" height="{h}" rx="4" fill="{"var(--coral)" if i == 3 else "var(--blue)"}"/>'
                 f'<text x="{37 + i * 48}" y="166" font-size="11" text-anchor="middle" fill="var(--muted)">{i + 1}</text>'
                 for i, h in enumerate([130, 118, 104, 66, 60, 55, 51, 48, 45, 44])) +
             '<text x="20" y="14" font-size="12" fill="var(--coral)" font-weight="700">4번 문장에서 38% 떠남: "The hydrogen bonds form a hexagonal lattice..."</text></svg>')
     + panel("수준별로 보면", "같은 날 기초와 중급의 읽음 비율",
             table(["날짜", "기초 읽음", "중급 읽음", "차이"],
                   [["12/22", "58%", "52%", "+6"], ["12/21", "55%", "61%", "-6"], ["12/20", "49%", "36%", "<span class=bad>+13</span>"]], num_from=1))
     + '</div>')

# A04 가입 안 ----------------------------------------------------------------
page("A04-Join.html", "가입 안",
     '<div class="lead"><strong>단어 잠금 "문제 고르기"에서 본 사람이 가장 많이 가입해요</strong><span>노출 대비 가입 시작 41%. 구독 카드는 9%로 가장 낮아요</span></div>'
     + '<div class="grid2">'
     + panel("권유를 본 곳별", "join_prompt_shown의 from. 위 메뉴 로그인은 단계 계산에서 빼고 여기만 보입니다",
             table(["본 곳", "본 기기", "가입 시작", "가입 완료"],
                   [["단어 잠금: 문제 고르기", "160", "<span class=good>41%</span>", "33%"], ["단어 잠금: 결과 화면", "110", "35%", "27%"],
                    ["단어 잠금: 들어갈 때", "40", "28%", "20%"], ["구독 카드", "70", "<span class=bad>9%</span>", "7%"],
                    ["내 정보(비로그인)", "30", "37%", "30%"], ["위 메뉴 로그인", "1,900", "4%", "3%"],
                    ["앱 첫 화면", "388", "39%", "35%"]], num_from=1))
     + panel("가입 안 단계", "웹 /join/ 기준. 동의 화면과 광고성 정보는 해당하는 계정만 거칩니다",
             funnel_small([("가입 화면 열림", 210, None), ("필수 동의 둘 체크", 176, "14초"), ("방법 누름", 158, "4초"), ("계정 만들어짐", 131, "21초")], 3))
     + '</div><div class="grid3">'
     + panel("방법별", "", table(["방법", "누름", "완료", "실패"],
                                [["카카오", "112", "91", "<span class=bad>11</span>"], ["Google", "46", "40", "2"], ['Apple <span class="note">iOS 앱</span>', "38", "36", "1"]], num_from=1))
     + panel("실패 코드", "join_fail code", table(["코드", "건", "최근"],
                                                 [["kakao_down", "<span class=bad>7</span>", "12/22 07:31"], ["cancel", "5", "12/22 21:10"], ["exchange", "1", "12/19"], ["network", "1", "12/21"]], num_from=1))
     + panel("동의와 메일", "", table(["항목", "비율"],
                                     [["광고성 정보 동의", "38%"], ["가입자 중 메일 켬", "57%"], ["메일 확인 전(카카오 직접 입력)", "14%"], ["메일 대기 명단", "0%"]], num_from=1))
     + '</div>')

# A05 날짜별과 재방문 --------------------------------------------------------
trend = [310, 290, 335, 360, 342, 401, 388, 420, 395, 450, 470, 430, 510, 498]
pts = " ".join(f"{30 + i * 70},{190 - v * 0.33:.0f}" for i, v in enumerate(trend))
chart = (f'<svg viewBox="0 0 980 220" width="100%"><polyline points="{pts}" fill="none" stroke="var(--blue)" stroke-width="3"/>'
         + "".join(f'<circle cx="{30 + i * 70}" cy="{190 - v * 0.33:.0f}" r="3.5" fill="var(--blue)"/>' for i, v in enumerate(trend))
         + '<line x1="380" y1="20" x2="380" y2="200" stroke="var(--amber)" stroke-dasharray="4 4"/><text x="386" y="30" font-size="12" fill="var(--amber)" font-weight="700">노래방 하이라이트 배포</text>'
         + '<line x1="730" y1="20" x2="730" y2="200" stroke="var(--amber)" stroke-dasharray="4 4"/><text x="736" y="30" font-size="12" fill="var(--amber)" font-weight="700">스레드 홍보 시작</text>'
         + "".join(f'<text x="{30 + i * 70}" y="215" font-size="11" text-anchor="middle" fill="var(--muted)">12/{9 + i}</text>' for i in range(14))
         + '</svg>')
coh = table(["첫 방문 주", "기기", "다음 날", "7일 안", "30일 안"],
            [["11/24~11/30", "1,820", "21%", "33%", "41%"], ["12/1~12/7", "2,040", "23%", "35%", '<span class="note">아직</span>'],
             ["12/8~12/14", "2,310", "26%", "38%", '<span class="note">아직</span>'], ["12/15~12/21", "2,480", "27%", '<span class="note">아직</span>', '<span class="note">아직</span>']], num_from=1)
cohapp = table(["설치 주", "설치", "다음 날", "7일 안", "30일 안"],
               [["11/24~11/30", "160", "38%", "52%", "44%"], ["12/1~12/7", "210", "41%", "55%", '<span class="note">아직</span>'],
                ["12/8~12/14", "260", "43%", "57%", '<span class="note">아직</span>'], ["12/15~12/21", "420", "39%", '<span class="note">아직</span>', '<span class="note">아직</span>']], num_from=1)
page("A05-Daily.html", "날짜별과 재방문",
     kpis([("하루 방문 기기", "498", "지난주보다 +18%", True), ("지문 읽음", "41%", "+3%p", True),
           ("가입", "14", "-2", False), ("앱 사용 설치", "312", "+24%", True)])
     + panel("하루 방문 기기", "점선은 바뀐 시점(배포, 홍보). 시점을 누르면 전후 7일 퍼널 비교가 열립니다", chart)
     + '<div class="grid3">'
     + panel("웹 재방문", "처음 온 날을 0일로, 창이 다 안 지난 묶음은 아직", coh)
     + panel("앱 재방문", "설치 번호 기준, app_days로 검산", cohapp)
     + panel("앱 버전과 스토어", "스토어 설치 수는 손으로 넣음",
             table(["항목", "값"], [["1.2 사용 설치", "58%"], ["1.1 사용 설치", "39%"], ["1.0 사용 설치", "3%"],
                                   ["App Store 설치(이번 주)", "240 <span class=note>손 입력</span>"], ["Play 설치(이번 주)", "<span class=note>출시 전</span>"]], num_from=1))
     + '</div>')

# A06 누른 곳 ----------------------------------------------------------------
dots = [(196, 168, 26, .9), (110, 232, 18, .6), (290, 232, 14, .45), (200, 420, 22, .7), (150, 520, 12, .4),
        (250, 520, 12, .4), (200, 640, 16, .55), (320, 720, 20, .8), (100, 820, 10, .35)]
phone = ('<svg viewBox="0 0 400 900" width="100%" style="max-width:300px;display:block;margin:auto">'
         '<rect x="10" y="10" width="380" height="880" rx="28" fill="#fff" stroke="var(--line)" stroke-width="2"/>'
         '<rect x="30" y="40" width="340" height="150" rx="12" fill="var(--line-soft)"/>'
         '<rect x="30" y="206" width="220" height="16" rx="4" fill="#d7dbe0"/><rect x="30" y="232" width="300" height="12" rx="4" fill="#e5e8eb"/>'
         + "".join(f'<rect x="30" y="{270 + i * 26}" width="{340 - (i % 3) * 30}" height="10" rx="4" fill="#e5e8eb"/>' for i in range(14))
         + '<rect x="30" y="680" width="340" height="80" rx="12" fill="var(--blue-soft)"/>'
         '<rect x="20" y="800" width="360" height="56" rx="28" fill="var(--ink)"/>'
         + "".join(f'<circle cx="{x}" cy="{y}" r="{r}" fill="var(--coral)" opacity="{o}"/>' for x, y, r, o in dots)
         + '<circle cx="100" cy="820" r="10" fill="none" stroke="var(--ink)" stroke-dasharray="3 3"/></svg>')
page("A06-Clicks.html", "누른 곳",
     '<div class="top" style="margin-top:-6px"><span class="pick">페이지 <b>지문 페이지</b></span><span class="pick">화면 크기 <b>휴대폰(768 미만)</b></span><span class="note">녹화를 보려면 Clarity로</span></div>'
     + '<div class="grid3">'
     + panel("열 지도", "누른 위치(화면 비율 좌표). 점선 원은 헛누름이 몰린 곳", phone, csv=False)
     + panel("많이 누른 요소", "data-track 이름 기준",
             table(["요소", "누름", "누른 기기"],
                   [["passage.play", "1,420", "38%"], ["passage.speed", "610", "16%"], ["view.ko_all", "580", "21%"],
                    ["words.audio", "540", "12%"], ["drill.mode.quiz", "320", "11%"], ["passage.level.a", "260", "9%"], ["gate.join", "128", "<span class=good>41%</span>"], ["subscribe.submit", "40", "2%"]], num_from=1))
     + panel("헛누름과 연타", "누를 수 없는 곳을 눌렀는데 1초 안에 아무 일도 없음",
             table(["어디", "종류", "건", "기기"],
                   [["지문 사진", "헛누름", "<span class=bad>310</span>", "190"], ["단어 카드 뜻(글자)", "헛누름", "220", "140"],
                    ["듣기 바 시간 글자", "연타", "64", "21"], ["체크 포인트 제목", "헛누름", "52", "40"]], num_from=2)
             + '<p class="sub" style="margin-top:10px">지문 사진을 누르는 사람이 많아요. 크게 보기를 바라는 신호일 수 있습니다</p>')
     + '</div>')

# A07 메일 ------------------------------------------------------------------
page("A07-Mail.html", "메일",
     panel("날짜별 매일 메일", "발송, 열기, 누름은 Buttondown 숫자(받을 수 있을 때만). 들어옴과 읽음은 utm_campaign으로 우리 기록에서 셉니다. 메일 주소와 기기는 잇지 않습니다",
           table(["날짜", "언어", "수준", "발송", "열기", "누름", "들어옴", "지문 읽음"],
                 [["12/22", "영어", "중급", "1,210", "52%", "18%", "201", "71%"], ["12/22", "영어", "기초", "640", "55%", "21%", "122", "74%"],
                  ["12/22", "일본어", "N3", "380", "49%", "16%", "55", "69%"], ["12/22", "독일어", "중급", "210", "47%", "14%", "27", "<span class=bad>59%</span>"],
                  ["12/21", "영어", "중급", "1,204", "50%", "19%", "214", "73%"], ["12/20", "영어", "중급", "1,198", "48%", "<span class=bad>12%</span>", "131", "66%"]], num_from=3))
     + '<div class="grid2e">'
     + panel("주간 복습 메일", "weekly-언어-주 끝 날짜, 수준 없음",
             table(["주 끝", "언어", "발송", "열기", "들어옴", "복습 시작"],
                   [["12/20", "영어", "1,850", "44%", "160", "48%"], ["12/20", "일본어", "380", "41%", "28", "43%"]], num_from=2))
     + panel("메일로 들어온 사람의 그 뒤", "메일 유입 기기 중",
             table(["항목", "비율"], [["그날 학습함", "38%"], ["가입 안 한 기기 중 가입", "6.2%"], ["다음 날 다시 옴", "64%"]], num_from=1))
     + '</div>')

# A08 문제 있는 곳 ------------------------------------------------------------
page("A08-Problems.html", "문제 있는 곳",
     kpis([("오류를 겪은 기기", "1.8%", "지난주 1.1%", False), ("새 오류", "2", "오늘 처음 봄", False),
           ("음성 실패", "0.4%", "지난주와 같음", None), ("느린 첫 화면(LCP 3초 넘음)", "7%", "-2%p", True)])
     + panel("종류별 목록", "같은 메시지와 파일, 줄을 한 묶음으로. 줄을 누르면 직전 행동과 겪은 사람의 여정이 열립니다",
             table(["", "종류", "내용", "어디", "기기", "처음 봄", ""],
                   [['<span class="tag new">새로</span>', "JS 오류", "TypeError: Cannot read properties of null (reading 'dataset')", "drill.js:461", "<span class=bad>34</span>", "12/22 07:40", '<a class="link">여정</a>'],
                    ['<span class="tag new">새로</span>', "요청 실패", "/join/callback 카카오 토큰 503", "Worker kakao", "7", "12/22 07:31", '<a class="link">여정</a>'],
                    ["", "음성 실패", "audio/s4.mp3 받기 실패(code=audio)", "de/2026-12-22", "5", "12/22", '<a class="link">여정</a>'],
                    ["", "헛누름", "지문 사진", "지문 페이지", "190", "12/9", '<a class="link">누른 곳</a>'],
                    ["", "느림", "음성 준비 3초 넘음", "카카오톡 안 브라우저", "62", "12/1", '<a class="link">여정</a>'],
                    ["", "오프라인", "저장된 지문 없음(offline_miss)", "iOS 1.1", "9", "12/18", '<a class="link">여정</a>']], num_from=9))
     + panel("drill.js:461 오류 직전 행동", "34명 중 가장 흔한 순서",
             table(["순서", "기록", "내용"],
                   [["1", "passage_open", "en/2026-12-22, 중급"], ["2", "click", "drill.mode.quiz"], ["3", "join_prompt_shown", "from=gate_pick"],
                    ["4", "click", "gate.join 아님, 뒤로 가기"], ["5", "js_error", "결과 화면 다시 그릴 때"]], num_from=9))
     )

# A09 한 사람의 여정 -----------------------------------------------------------
ev = [
    ("12/18 21:04", "web", "visit", "유입 검색(naver), 첫 방문"),
    ("12/18 21:04", "web", "passage_open", "en/2026-12-18, 중급"),
    ("12/18 21:07", "web", "passage_done", "보인 시간 3분 10초"),
    ("12/18 21:08", "web", "join_prompt_shown", "from=gate_pick"),
    ("12/18 21:08", "web", "join_method", "kakao"),
    ("12/18 21:09", "web", "signup", "kakao, 동의 화면 거침"),
    ("12/18 21:09", "web", "join_marketing", "consent=no"),
    ("12/19 07:41", "web", "visit", "유입 메일(daily-en-b-12-19)"),
    ("12/19 07:46", "web", "drill_done", "quiz, 8/10"),
    ("12/20 08:02", "ios", "app_first_open", "1.2"),
    ("12/20 08:02", "ios", "welcome_choice", "join"),
    ("12/20 08:03", "ios", "login", "kakao, 회원 묶음으로 이어짐"),
    ("12/20 08:03", "ios", "remind_on", ""),
    ("12/21 07:32", "ios", "passage_done", "en/2026-12-21"),
    ("12/21 07:36", "ios", "js_error", "drill.js:461", ),
]
tag = {"web": '<span class="tag web">웹</span>', "ios": '<span class="tag ios">iOS</span>'}
rows = [[t, tag[s], f"<b>{n}</b>" if n in ("signup", "js_error") else n, d] for t, s, n, d in ev]
page("A09-Journey.html", "한 사람의 여정",
     '<div class="top" style="margin-top:-6px"><span class="pick">보기 <b>회원 묶음</b></span><span class="pick">기기 <b>2대(웹 1, iOS 1)</b></span><span class="note">회원 묶음은 잇기 표로 묶인 기기 기록을 한 줄로 합칩니다</span></div>'
     + '<div class="grid2">'
     + panel("시간 순서", "퍼널의 떠난 사람, 문제 목록, 누른 곳에서 눌러 들어옵니다. 내 해석 글과 이메일은 모으지 않아 보이지 않습니다",
             table(["시각", "화면", "기록", "내용"], rows, num_from=9, sel=14))
     + '<div style="display:flex;flex-direction:column;gap:16px">'
     + panel("이 사람", "", table(["항목", "값"],
                                [["첫 유입", "검색(naver), 12/18"], ["가입", "12/18, 카카오"], ["메일", "켬, 확인됨"],
                                 ["지문 읽음", "4번"], ["단어 학습", "3번"], ["앱", "iOS 1.2, 알림 켬"]], num_from=9), csv=False)
     + panel("녹화", "웹 기기 번호로 Clarity 녹화 찾기", '<a class="link">Clarity에서 이 기기 녹화 보기</a>', csv=False)
     + '</div></div>')

# A10 실시간 ----------------------------------------------------------------
mins = [3, 5, 4, 6, 8, 7, 9, 12, 15, 14, 18, 22, 25, 21, 24, 28, 26, 31, 35, 33, 30, 34, 38, 41, 37, 40, 44, 42, 46, 48]
bars = "".join(f'<rect x="{10 + i * 32}" y="{150 - v * 3}" width="22" height="{v * 3}" rx="3" fill="var(--blue)"/>' for i, v in enumerate(mins))
page("A10-Realtime.html", "실시간",
     '<div class="grid4">'
     '<div class="panel kpi"><div class="label">지금(최근 5분) 들어와 있는 기기</div><div class="num">48</div><div class="diff note">30초마다 새로 고침</div></div>'
     '<div class="panel kpi"><div class="label">웹</div><div class="num">31</div></div>'
     '<div class="panel kpi"><div class="label">iOS</div><div class="num">14</div></div>'
     '<div class="panel kpi"><div class="label">안드로이드</div><div class="num">3</div></div></div>'
     + panel("최근 30분 분당 기기", "메일이 나간 7시 30분 뒤로 늘었어요", f'<svg viewBox="0 0 980 160" width="100%">{bars}</svg>')
     + '<div class="grid2e">'
     + panel("페이지별", "", table(["페이지", "기기"], [["en/2026-12-23", "22"], ["ja/2026-12-23", "8"], ["/join/", "4"], ["/me/", "3"], ["앱 홈", "11"]], num_from=1))
     + panel("유입과 캠페인별", "", table(["유입", "캠페인", "기기"], [["메일", "daily-en-b-12-23", "19"], ["검색", "없음", "9"], ["SNS", "threads-dec", "6"], ["앱", "없음", "14"]], num_from=2))
     + '</div>', note="최근 5분, 운영자와 시험과 봇 뺌")

# A11 알림과 바뀐 시점 ----------------------------------------------------------
page("A11-Alerts.html", "알림과 바뀐 시점",
     '<div class="grid2e">'
     + panel("알림 규칙", "매시 정각 Worker가 판정해 Slack으로 보냅니다. 같은 알림은 6시간에 한 번",
             table(["규칙", "기준", "켬"],
                   [["새 오류", "처음 본 오류를 한 시간에 3명 이상", "<span class=good>켬</span>"],
                    ["오류 급증", "오류 겪은 비율이 지난주 같은 시간의 2배", "<span class=good>켬</span>"],
                    ["퍼널 급락", "한 단계 비율이 7일 평균보다 30% 넘게 떨어짐(그날 방문 100 이상)", "<span class=good>켬</span>"],
                    ["기록 끊김", "8~23시 한 시간 줄 수가 지난주 같은 시간의 70% 미만, 7~8시는 메일 시각 기준", "<span class=good>켬</span>"]], num_from=2), csv=False)
     + panel("최근 알림", "",
             table(["시각", "알림", "상태"],
                   [["12/22 08:00", "새 오류 drill.js:461(34명)", '<span class="tag new">열림</span>'],
                    ["12/22 08:00", "카카오 로그인 실패 급증", '<span class="tag warn">살펴봄</span>'],
                    ["12/19 14:00", "웹 퍼널 지문 읽음 34% 하락", "닫힘"]], num_from=9), csv=False)
     + '</div>'
     + panel("바뀐 시점", "코드 배포는 main push 중 tools/, assets/, worker/, join/, me/, privacy/가 바뀐 커밋만 자동으로 들어옵니다. 매일 콘텐츠 발행은 넣지 않습니다. 나머지는 손으로 넣어요",
             table(["시각", "종류", "내용", "넣은 곳", ""],
                   [["12/21 16:30", "앱 출시", "iOS 1.1 공개", "손으로", '<a class="link">전후 7일 비교</a>'],
                    ["12/20 22:10", "코드 배포", "538873da Worker 안드로이드 출처 허용", "손으로(wrangler)", '<a class="link">전후 7일 비교</a>'],
                    ["12/19 18:02", "코드 배포", "노래방 하이라이트(PR 85)", "자동(note.yml)", '<a class="link">전후 7일 비교</a>'],
                    ["12/18 10:00", "홍보", "스레드 홍보 시작", "손으로", '<a class="link">전후 7일 비교</a>']], num_from=9)
             + '<p class="sub" style="margin-top:10px"><span class="pick">+ 바뀐 시점 넣기</span></p>'))
print("done")
