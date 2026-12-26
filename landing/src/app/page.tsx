import Footer from "@/components/Footer";
import Hero from "@/components/Hero";
import LoginSection from "@/components/LoginSection";
import Motion from "@/components/Motion";
import Nav from "@/components/Nav";
import OpenChat from "@/components/OpenChat";
import SubFormsList from "@/components/SubFormsList";
import Week, { WeekMeta } from "@/components/Week";
import { LatestProvider } from "@/components/ref/latest";
import { FAQ } from "@/lib/faq";
import { loadLatest } from "@/lib/reading";
import { SITE_HOST } from "@/lib/site";

const STEPS = [
  {
    time: "07:00",
    title: "새 지문이 올라와요",
    desc: "매일 아침 7시 전후, 오늘의 지문이 올라와요. 영어(B1~B2), 일본어(N3, 기초 N4~N5), 독일어(B1~B2) 중 하나를 골라 읽어요. 앱을 받으면 정한 시간에 알려 드려요.",
  },
  {
    time: "07:01",
    title: "듣고, 써 봐요",
    desc: "문장마다 합성 음성이 붙어 있어요. 내 해석을 먼저 써 보고 모범 해석과 핵심 단어로 맞춰 봐요.",
  },
  {
    time: "07:05",
    title: "AI에게 물어요",
    desc: "'AI 피드백 요청문 복사'를 누르면 지문과 내 해석이 함께 복사돼요. 평소 쓰는 AI 채팅에 붙여 넣으면 돼요.",
  },
];

// 검색과 AI 답변에 인용되도록, 무엇을 누구에게 얼마나 자주 어떤 수준으로 주는지 한 문단에 담는다.
const GLANCE =
  `독해한입(${SITE_HOST})은 매일 아침 CEFR B1~B2 영어 지문, JLPT N3(기초 N4~N5) 일본어 지문, CEFR B1~B2 독일어 지문을 올리는 무료 읽기 사이트예요. 지문은 5문장 안팎으로 약 3분이면 읽을 수 있어요. 문장별 음성, 주요 단어 풀이, 모범 해석, AI 피드백을 모두 무료로 이용할 수 있어요.`;

const delay = (i: number) => ({ transitionDelay: `${i * 60}ms` });

export default function Home() {
  const data = loadLatest();
  return (
    <LatestProvider initial={data}>
      <Nav />
      <main>
        <Hero />

        <section className="sec" id="how" data-reveal aria-labelledby="how-h">
          <div className="wrap">
            <div className="sec-head">
              <span className="mono">02 / 이용 방법</span>
              <h2 id="how-h">세 단계면 오늘 몫은 끝나요.</h2>
            </div>
            <ol className="steps">
              {STEPS.map((s, i) => (
                <li key={s.title} className="rv" style={delay(i)}>
                  <span className="mono st-t">{s.time}</span>
                  <h3>{s.title}</h3>
                  <p>{s.desc}</p>
                </li>
              ))}
            </ol>
            <p className="note mono rv" style={delay(3)}>
              일요일에는 그 주의 핵심 단어를 모은 주간 단어 복습이 따로 올라와요.
            </p>
          </div>
        </section>

        <LoginSection />

        <section className="sec" id="week" data-reveal aria-labelledby="week-h">
          <div className="wrap">
            <div className="sec-head">
              <span className="mono">04 / 이번 주 지문</span>
              <h2 id="week-h">이번 주에 나온 지문이에요.</h2>
              <span className="mono sec-meta">
                <WeekMeta />
              </span>
            </div>
            <Week />
            {/* 언어별 지난 지문 입구. 휴대폰은 상단 메뉴가 없어 여기가 목록으로 가는 길이다(이슈 #19) */}
            <nav className="week-all" id="past" aria-label="언어별 지난 지문">
              <a href="/en/archive/">영어 지난 지문 전체 보기<span aria-hidden="true">→</span></a>
              <a href="/ja/archive/">일본어 지난 지문 전체 보기<span aria-hidden="true">→</span></a>
              <a href="/de/archive/">독일어 지난 지문 전체 보기<span aria-hidden="true">→</span></a>
            </nav>
          </div>
        </section>

        <section className="sec" id="glance" data-reveal aria-labelledby="glance-h">
          <div className="wrap">
            <div className="sec-head">
              <h2 id="glance-h" className="mono">
                05 / 서비스 한눈에 보기
              </h2>
            </div>
            <p className="glance rv">{GLANCE}</p>
          </div>
        </section>

        <section className="sec" id="faq" data-reveal aria-labelledby="faq-h">
          <div className="wrap">
            <div className="sec-head">
              <span className="mono">06 / 자주 묻는 질문</span>
              <h2 id="faq-h">궁금한 점이 있나요?</h2>
              <span className="mono sec-meta">{FAQ.length}개 질문</span>
            </div>
            <div className="faq">
              {FAQ.map((f, i) => (
                <details key={f.q} className="rv" style={delay(i)}>
                  <summary>
                    <span className="mono q">Q{i + 1}</span>
                    <span className="qt">{f.q}</span>
                    <span className="plus" aria-hidden="true" />
                  </summary>
                  <p>{f.a}</p>
                </details>
              ))}
            </div>
          </div>
        </section>

        <section className="sec sub" id="subscribe" data-reveal aria-labelledby="sub-h">
          <div className="wrap">
            <div className="sec-head">
              <span className="mono">07 / 오늘 지문</span>
              <h2 id="sub-h">오늘 지문을 바로 읽어 보세요.</h2>
            </div>
            <div className="sub-forms">
              <SubFormsList />
            </div>
          </div>
        </section>
      </main>
      <Footer />
      <OpenChat />
      <Motion />
    </LatestProvider>
  );
}
