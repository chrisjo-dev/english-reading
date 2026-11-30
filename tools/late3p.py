"""광고(AdSense), 방문 분석(GA), 화면 기록(Clarity) 스크립트를 페이지가 다 뜬 뒤에 불러온다.

느린 휴대폰 회선(지연 150ms, 1.6Mbps, CPU 4배)에서 이 셋과 글꼴이 처음 몇 초에 1MB 가까이 받아
첫 화면 사진(LCP)이 5.5~6.9초에 떴다. 하나만 막아서는 줄지 않고 셋 다 빼면 1.8~2.2초였다(2026-11-30 측정).
사용자 결정(2026-11-30): "광고랑 분석 스크립트도 늦게 불러오게 해".
load 이벤트(사진까지 받은 뒤)에 붙인다. gtag 설정 줄은 그대로 둬서 그 전에 쌓인 기록도 나중에 보낸다.
"""

AD_SRC = "https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-2339195232447097"
GA_SRC = "https://www.googletagmanager.com/gtag/js?id=G-43L9WRDB2N"
AD_OLD = f'<script async src="{AD_SRC}"\n     crossorigin="anonymous"></script>\n'
GA_OLD = f'<script async src="{GA_SRC}"></script>\n'
CLARITY_OLD = ('<script>(function(c,l,a,r,i,t,y){c[a]=c[a]||function(){(c[a].q=c[a].q||[]).push(arguments)};'
               't=l.createElement(r);t.async=1;t.src="https://www.clarity.ms/tag/"+i;y=l.getElementsByTagName(r)[0];'
               'y.parentNode.insertBefore(t,y);})(window,document,"clarity","script","yxuphaowch");</script>\n')


def loader(ads, ga, clarity):
    calls = []
    if ga:
        calls.append(f"a('{GA_SRC}')")
    if ads:
        calls.append(f"a('{AD_SRC}',1)")
    if clarity:
        calls.append(CLARITY_OLD[len("<script>"):-len(";</script>\n")])
    return ('<script id="late-3p">addEventListener(\'load\',function(){setTimeout(function(){'
            "function a(s,x){var e=document.createElement('script');e.async=true;e.src=s;if(x)e.crossOrigin='anonymous';document.head.appendChild(e)}"
            + ";".join(calls) + "},0)});</script>\n")


def apply(page):
    """옛 태그를 지우고 같은 스크립트를 늦게 부르는 한 줄을 </head> 앞에 넣는다. 여러 번 돌려도 같다."""
    if 'id="late-3p"' in page:
        return page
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
    assert apply("<head></head>") == "<head></head>"
    no_ads = apply("<head>\n" + GA_OLD + "</head>")
    assert AD_SRC not in no_ads and GA_SRC in no_ads and "clarity" not in no_ads
    print("ok")
