"""광고(AdSense), 방문 분석(GA), 화면 기록(Clarity) 스크립트를 페이지가 다 뜬 뒤에 불러온다.

느린 휴대폰 회선(지연 150ms, 1.6Mbps, CPU 4배)에서 이 셋과 글꼴이 처음 몇 초에 1MB 가까이 받아
첫 화면 사진(LCP)이 5.5~6.9초에 떴다. 하나만 막아서는 줄지 않고 셋 다 빼면 1.8~2.2초였다(2026-11-30 측정).
사용자 결정(2026-11-30): "광고랑 분석 스크립트도 늦게 불러오게 해".
load 이벤트(사진까지 받은 뒤)에 붙인다. gtag 설정 줄은 그대로 둬서 그 전에 쌓인 기록도 나중에 보낸다.
"""

import re

AD_SRC = "https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-2339195232447097"
GA_SRC = "https://www.googletagmanager.com/gtag/js?id=G-43L9WRDB2N"
AD_OLD = f'<script async src="{AD_SRC}"\n     crossorigin="anonymous"></script>\n'
GA_OLD = f'<script async src="{GA_SRC}"></script>\n'
CLARITY_OLD = ('<script>(function(c,l,a,r,i,t,y){c[a]=c[a]||function(){(c[a].q=c[a].q||[]).push(arguments)};'
               't=l.createElement(r);t.async=1;t.src="https://www.clarity.ms/tag/"+i;y=l.getElementsByTagName(r)[0];'
               'y.parentNode.insertBefore(t,y);})(window,document,"clarity","script","zxhcu7qwnv");</script>\n')


TRACK_SRC = "/assets/track.js"
# 이용 기록 끄기(계획 docs/funnel-analytics-plan.md 10절): dkh-track-off=1 이거나 처음부터 GPC 신호가 있으면 GA4 와 Clarity 를 부르지 않고
# 광고는 개인 맞춤 없이 부른다. 행동 기록 스크립트(assets/track.js)는 언제나 붙인다(끈 기기에서는 아무것도 모으지 않는다).
# 운영 화면(admin/)의 탭 세션(sessionStorage dkh-admin*)을 광고, 분석 스크립트보다 먼저 지운다. 같은 탭에서 사이트로 넘어와도 2단계 인증 토큰을 읽지 못하게
SCRUB_JS = "try{Object.keys(sessionStorage).forEach(function(k){if(k.indexOf('dkh-admin')===0)sessionStorage.removeItem(k)})}catch(e){}"
OFF_JS = (SCRUB_JS + "var o;try{var v=localStorage.getItem('dkh-track-off');o=v==='1'||(v===null&&navigator.globalPrivacyControl===true)}catch(e){}"
          "if(o)window['ga-disable-G-43L9WRDB2N']=true;"
          f"var t=document.createElement('script');t.src='{TRACK_SRC}';t.async=true;document.head.appendChild(t);")


def loader(ads, ga, clarity):
    calls = []
    if ga or clarity:
        inner = []
        if ga:
            inner.append(f"a('{GA_SRC}')")
        if clarity:
            inner.append(CLARITY_OLD[len("<script>"):-len(";</script>\n")])
        calls.append("if(!o){" + ";".join(inner) + "}")
    if ads:
        calls.append(f"if(o)(window.adsbygoogle=window.adsbygoogle||[]).requestNonPersonalizedAds=1;a('{AD_SRC}',1)")
    return ('<script id="late-3p">(function(){' + OFF_JS + "addEventListener('load',function(){setTimeout(function(){"
            "function a(s,x){var e=document.createElement('script');e.async=true;e.src=s;if(x)e.crossOrigin='anonymous';document.head.appendChild(e)}"
            + ";".join(calls) + "},0)})})();</script>\n")


_LATE_RE = re.compile(r'<script id="late-3p">.*?</script>\n?', re.S)


def apply(page):
    """옛 태그를 지우고 같은 스크립트를 늦게 부르는 한 줄을 </head> 앞에 넣는다. 이미 로더가 있으면 지금 로더로 바꿔 끼운다. 여러 번 돌려도 같다."""
    m = _LATE_RE.search(page)
    if m:
        old = m.group(0)
        new = loader(AD_SRC in old, GA_SRC in old, "clarity.ms/tag" in old)
        return page if old == new or old == new.rstrip("\n") else page[:m.start()] + new + page[m.end():]
    ads, ga, clarity = AD_OLD in page, GA_OLD in page, CLARITY_OLD in page
    if not (ads or ga or clarity):
        return page
    for old in (AD_OLD, GA_OLD, CLARITY_OLD):
        page = page.replace(old, "", 1)
    return page.replace("</head>", loader(ads, ga, clarity) + "</head>", 1)


if __name__ == "__main__":
    demo = "<head>\n" + AD_OLD + GA_OLD + "<script>gtag('config','x');</script>\n" + CLARITY_OLD + "</head>"
    out = apply(demo)
    assert AD_SRC in out and GA_SRC in out and "clarity.ms/tag" in out and "<script async" not in out
    assert apply(out) == out and out.count("late-3p") == 1
    assert "dkh-track-off" in out and TRACK_SRC in out and "if(!o){a('" in out
    old_loader = out.replace(loader(True, True, True), "<script id=\"late-3p\">addEventListener('load',function(){a('" + GA_SRC + "');a('" + AD_SRC + "',1);c('https://www.clarity.ms/tag/'+i)});</script>\n")
    assert apply(old_loader) == out, "예전 로더는 지금 로더로 바뀐다"
    assert apply("<head></head>") == "<head></head>"
    no_ads = apply("<head>\n" + GA_OLD + "</head>")
    assert AD_SRC not in no_ads and GA_SRC in no_ads and "clarity" not in no_ads
    print("ok")
