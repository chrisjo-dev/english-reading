"use client";
import { fireGtag } from "@/lib/gtag";
import { useLatest } from "./ref/latest";

// 고른 언어의 오늘 지문 날짜(빌드 때 값, 화면이 뜬 뒤 /latest.json 으로 갱신)
export function useToday(lang: string): string | undefined {
  return useLatest().langs[lang]?.latest;
}

// 아침 메일은 2026-12 에 끝났다(시안 design/no-mail N02). 첫 화면 버튼은 고른 언어, 수준의 오늘 지문을 바로 연다(가입 없이).
// 날짜 지문 페이지가 ?level= 을 읽어 수준을 고른다. 언어 첫 페이지(/en/)는 목록이라 오늘 날짜로 바로 보낸다. 매일 알림은 앱(iOS)이 한다.
export function readHref(lang: string, level: string, day?: string): string {
  return day ? `/${lang}/${day}/?level=${level === "a" ? "a" : "b"}` : `/${lang}/`;
}

export const APP_URL = "https://apps.apple.com/kr/app/id6848535254";

const APPLE =
  "M16.4 12.6c0-2.4 2-3.5 2-3.6-1.1-1.6-2.8-1.8-3.4-1.8-1.4-.1-2.8.9-3.5.9s-1.8-.9-3-.8C7 7.3 5.6 8.2 4.8 9.6c-1.6 2.8-.4 6.9 1.2 9.2.8 1.1 1.7 2.3 2.9 2.3 1.2-.1 1.6-.8 3-.8s1.8.8 3 .7c1.3 0 2-1.1 2.8-2.3.9-1.3 1.2-2.5 1.2-2.6 0 0-2.5-1-2.5-3.5zM14.1 5.6c.6-.8 1.1-1.8 1-2.9-.9 0-2.1.6-2.7 1.4-.6.7-1.1 1.8-1 2.8 1 .1 2.1-.5 2.7-1.3z";

// 앱 받기 줄(시안 N02): 앱 아이콘, 설명, App Store 배지. 안드로이드 앱은 준비 중
export function AppRow({ where }: { where: string }) {
  return (
    <>
      <div className="app-row">
        <img className="ic" src="/assets/brand/app-icon-96.png" alt="" width={40} height={40} />
        <div className="tx">
          <b>매일 알림은 앱에서</b>
          <span>정한 시간에 오늘 지문을 알려 드려요</span>
        </div>
        <a className="store" href={APP_URL} data-track={where} onClick={() => fireGtag("app_store_click", { placement: where })}>
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d={APPLE} />
          </svg>
          App Store
        </a>
      </div>
      <p className="app-soon">안드로이드 앱은 준비 중이에요</p>
    </>
  );
}
