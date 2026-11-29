"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { fireGtag } from "@/lib/gtag";
import { readMe, type Me } from "@/lib/me";
import { useLatest } from "./ref/latest";
import { useJoinHref } from "./forms";

// 위 메뉴(GNB) 시안 A(design/gnb-mobile G01, G02, G03). 지문 페이지와 같은 마크업, 같은 CSS(../app/gnb.css)를 쓴다.
// 첫 화면은 언어가 정해지지 않아 칩 문구를 "언어"로 두고, 시트에는 언어별 단어 복습 줄을 넣지 않는다.
const LANGS = [
  { code: "en", name: "영어", level: "B1~B2" },
  { code: "ja", name: "일본어", level: "JLPT N3" },
  { code: "de", name: "독일어", level: "B1~B2" },
];

// 시트가 열린 동안 iOS 상태 표시줄도 어둡게: 흰 바탕 위 rgba(16,24,40,.40) 합성색. 돌려주는 함수가 원래대로 되돌린다(없었으면 지운다)
const SHEET_THEME = "#9fa3a9";
function tintThemeColor(): () => void {
  let m = document.querySelector<HTMLMetaElement>('meta[name="theme-color"]');
  const prev = m ? m.getAttribute("content") : null;
  if (!m) {
    m = document.createElement("meta");
    m.name = "theme-color";
    document.head.appendChild(m);
  }
  m.setAttribute("content", SHEET_THEME);
  const meta = m;
  return () => {
    if (prev === null) meta.remove();
    else meta.setAttribute("content", prev);
  };
}

const plain = (t: string) => t.replace(/\{([^{}|]+)\|[^{}|]+\}/g, "$1");

const Down = () => (
  <svg viewBox="0 0 24 24" aria-hidden="true">
    <path d="M6 9l6 6 6-6" />
  </svg>
);
const MenuIcon = () => (
  <svg viewBox="0 0 24 24" aria-hidden="true">
    <path d="M4 7h16M4 12h16M4 17h16" />
  </svg>
);
const X = () => (
  <svg viewBox="0 0 24 24" aria-hidden="true">
    <path d="M6 6l12 12M18 6L6 18" />
  </svg>
);
const Check = () => (
  <svg viewBox="0 0 24 24" aria-hidden="true">
    <path d="M5 12.5l4.5 4.5L19 7.5" />
  </svg>
);
const Globe = () => (
  <svg viewBox="0 0 24 24" aria-hidden="true">
    <circle cx="12" cy="12" r="9" />
    <path d="M3 12h18M12 3c2.5 2.6 3.8 5.6 3.8 9s-1.3 6.4-3.8 9c-2.5-2.6-3.8-5.6-3.8-9S9.5 5.6 12 3z" />
  </svg>
);
// 오늘 복습할 단어: 오늘까지 복습할 단어 수와, 가장 많은 언어의 최신 지문 단어 카드 주소(마이페이지 me.js 와 같은 규칙)
function dueToday(langs: Record<string, { latest?: string }>): { n: number; href: string } | null {
  try {
    const db = JSON.parse(localStorage.getItem("drill:v1") || "null") || {};
    const t = new Date();
    const ty = `${t.getFullYear()}-${String(t.getMonth() + 1).padStart(2, "0")}-${String(t.getDate()).padStart(2, "0")}`;
    const by: Record<string, number> = {};
    let n = 0;
    for (const it of Object.values(db.items || {}) as { due?: string; l?: string }[]) {
      if (it.due && it.due <= ty) {
        n++;
        by[String(it.l)] = (by[String(it.l)] || 0) + 1;
      }
    }
    const l = Object.keys(by).sort((a, b) => by[b] - by[a])[0];
    // 개수는 이동할 언어의 것(마이페이지 '○○ 오늘 복습 N개 풀기'와 같다)
    return n && l && langs[l]?.latest ? { n: by[l], href: `/${l}/${langs[l].latest}/#drill` } : null;
  } catch {
    return null;
  }
}
// 아침 메일 설정 설명: 마이페이지(me.js)가 이 기기에 남긴 dkh-me 의 ml(받을 언어), mo(받는 중). tools/gnb.py SCRIPT 와 같은 문구
function mailNote(): string {
  try {
    const k = JSON.parse(localStorage.getItem("dkh-me") || "null") || {};
    if (typeof k.mo !== "boolean") return "";
    const names: Record<string, string> = { en: "영어", ja: "일본어", de: "독일어" };
    return k.mo ? `${names[k.ml] || "영어"}, 매일 아침` : "받지 않는 중";
  } catch {
    return "";
  }
}
// 고른 언어는 브라우저에 남긴다(tools/gnb.py SCRIPT, tools/hls.py auto_script 와 같은 키 hl)
const keepLang = (v: string) => {
  try {
    localStorage.setItem("hl", v);
  } catch {}
};
const Right = () => (
  <svg viewBox="0 0 24 24" aria-hidden="true">
    <path d="M9 6l6 6-6 6" />
  </svg>
);

export default function Nav() {
  const latest = useLatest();
  const data = latest.langs;
  const enHref = latest.hl?.en;
  // 로그인 여부(아침 메일 설정 줄)와 오늘 복습할 단어(이 기기 drill:v1, tools/gnb.py SCRIPT 와 같은 규칙)
  const [signedIn, setSignedIn] = useState(false);
  const [mailDesc, setMailDesc] = useState("");
  const [mailOn, setMailOn] = useState(false);
  const [due, setDue] = useState<{ n: number; href: string } | null>(null);
  useEffect(() => {
    const on = readMe().on;
    setSignedIn(on);
    setMailDesc(mailNote());
    // 이미 메일을 받는 중이면 위 메뉴의 메일로 받기를 뺀다(tools/gnb.py SCRIPT 와 같다, 시안 U02)
    try {
      setMailOn(on && (JSON.parse(localStorage.getItem("dkh-me") || "null") || {}).mo === true);
    } catch {
      setMailOn(false);
    }
    setDue(dueToday(data));
  }, [data]);
  // 열린 것: 언어 시트(칩) 또는 메뉴(☰, 시안 C design/gnb-mobile G13, G14). 둘 중 하나만 열린다
  const [panel, setPanel] = useState<"sheet" | "menu" | null>(null);
  const open = panel === "sheet";
  // 메일로 받기는 아래 메일 칸으로 내리지 않고 바로 가입 화면으로(시안 K28b). 로그인했으면 마이페이지 메일 칸
  const mailHref = useJoinHref("en", "b");
  const chip = useRef<HTMLButtonElement>(null);
  const sheet = useRef<HTMLDivElement>(null);
  const burger = useRef<HTMLButtonElement>(null);
  const menu = useRef<HTMLDivElement>(null);
  const today = (c: string) => (data[c]?.latest ? `/${c}/${data[c].latest}/` : `/${c}/`);

  const now = useRef<"sheet" | "menu" | null>(null);
  useEffect(() => {
    now.current = panel;
  }, [panel]);
  // 닫으면 연 단추로 포커스를 돌린다
  const close = useCallback(() => {
    (now.current === "menu" ? burger : chip).current?.focus();
    setPanel(null);
  }, []);

  useEffect(() => {
    if (!panel) return;
    const box = panel === "sheet" ? sheet : menu;
    const root = document.documentElement;
    root.classList.add("gnb-lock");
    const untint = tintThemeColor();
    // 포커스는 시트 자체로(링크로 옮기면 iOS Safari가 파란 테두리를 그린다)
    box.current?.focus();
    const key = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        close();
        return;
      }
      if (e.key !== "Tab" || !box.current) return;
      const f = Array.from(box.current.querySelectorAll<HTMLElement>("a[href],button"));
      if (!f.length) return;
      const a = f[0];
      const z = f[f.length - 1];
      if (document.activeElement === box.current) {
        e.preventDefault();
        (e.shiftKey ? z : a).focus();
      } else if (e.shiftKey && document.activeElement === a) {
        e.preventDefault();
        z.focus();
      } else if (!e.shiftKey && document.activeElement === z) {
        e.preventDefault();
        a.focus();
      } else if (!box.current.contains(document.activeElement)) {
        e.preventDefault();
        a.focus();
      }
    };
    document.addEventListener("keydown", key);
    return () => {
      document.removeEventListener("keydown", key);
      root.classList.remove("gnb-lock");
      untint();
    };
  }, [panel, close]);

  return (
    <>
      <header className="gnb">
        <div className="gnb-in">
          <Link className="gnb-brand" href="/" prefetch={false}>
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src="/assets/brand/duck-lying-64.png" alt="" width={40} height={26} />
            <span>독해한입</span>
          </Link>
          <nav className="gnb-seg" aria-label="언어">
            {LANGS.map((l) => (
              <a key={l.code} href={today(l.code)} onClick={() => fireGtag("read_today_click", { lang: l.code })}>
                {l.name}
              </a>
            ))}
          </nav>
          <a className="gnb-past" href="#past">
            지난 지문
          </a>
          <button
            ref={chip}
            className="gnb-tap gnb-chip"
            id="gnb-chip"
            type="button"
            aria-haspopup="dialog"
            aria-expanded={open}
            aria-controls="gnb-sheet"
            aria-label="언어 고르기"
            onClick={() => {
              if (open) close();
              else {
                setPanel("sheet");
                fireGtag("gnb_sheet_open", { lang: "" });
              }
            }}
          >
            <span className="gnb-pill">
              언어
              <Down />
            </span>
          </button>
          <a className="gnb-tap gnb-mail" href={mailHref} hidden={mailOn}>
            <span className="gnb-pill">메일로 받기</span>
          </a>
          <button
            ref={burger}
            className="gnb-tap gnb-burger"
            id="gnb-burger"
            type="button"
            aria-haspopup="dialog"
            aria-expanded={panel === "menu"}
            aria-controls="gnb-menu"
            aria-label="메뉴"
            onClick={() => {
              if (panel === "menu") close();
              else {
                setPanel("menu");
                fireGtag("gnb_menu_open", { lang: "" });
              }
            }}
          >
            <span className="gnb-pill">
              <MenuIcon />
            </span>
          </button>
        </div>
      </header>
      <div className="gnb-scrim" id="gnb-scrim" hidden={!panel} onClick={close} />
      <div
        ref={sheet}
        className="gnb-sheet"
        id="gnb-sheet"
        role="dialog"
        aria-modal="true"
        aria-labelledby="gnb-sheet-h"
        tabIndex={-1}
        hidden={!open}
      >
        <div className="gs-handle" />
        <p className="gs-title" id="gnb-sheet-h">어떤 언어를 읽을까요?</p>
        <p className="gs-hint">언어를 누르면 그 언어의 오늘 지문으로 가요</p>
        {LANGS.map((l) => (
          <div className="gs-row" key={l.code}>
            <a className="gs-tx" href={today(l.code)} onClick={() => fireGtag("read_today_click", { lang: l.code })}>
              <span className="gs-badge" aria-hidden="true">
                {l.code.toUpperCase()}
              </span>
              <span className="gs-tt">
                <span className="gs-nm">{l.name}</span>
                <span className="gs-ds">
                  {data[l.code]?.topic ? `${l.level}, 오늘은 ${plain(data[l.code].topic)}` : `${l.level} ${l.name} 읽기`}
                </span>
              </span>
            </a>
            <a className="gs-past" href={`/${l.code}/archive/`} aria-label={`${l.name} 지난 지문`}>
              지난 지문
              <Right />
            </a>
          </div>
        ))}
      </div>
      {/* 메뉴(tools/gnb.py header_html 과 같은 마크업). 첫 화면은 언어가 없어 '학습'과 '해설 언어'는 없다 */}
      <div
        ref={menu}
        className="gnb-menu"
        id="gnb-menu"
        role="dialog"
        aria-modal="true"
        aria-labelledby="gnb-menu-h"
        tabIndex={-1}
        hidden={panel !== "menu"}
      >
        <div className="gm-head">
          <p id="gnb-menu-h">메뉴</p>
          <button className="gm-x" id="gnb-menu-x" type="button" aria-label="메뉴 닫기" onClick={close}>
            <X />
          </button>
        </div>
        <div className="gm-acct">
        <MeButton />
        {signedIn && (
          <a className="gm-row" id="gnb-mailset" href="/me/#mailcard">
            <span>
              아침 메일 설정
              <small className="gm-d" id="gnb-mailset-d">
                {mailDesc}
              </small>
            </span>
            <Right />
          </a>
        )}
        </div>
        {/* 학습(시안 G21, G22). 첫 화면은 언어가 없어 오늘 복습할 단어와 내 해석 노트만 */}
        <p className="gm-sec">학습</p>
        {due && (
          <a className="gm-row" id="gnb-due" href={due.href}>
            <span>오늘 복습할 단어</span>
            <b className="gm-n" id="gnb-due-n">
              {due.n}
            </b>
            <Right />
          </a>
        )}
        <a className="gm-row" href="/me/notes/">
          내 해석 노트
          <Right />
        </a>
        {/* 언어(시안 design/gnb-mobile G16). 영어 해설 페이지가 있을 때만 */}
        {enHref && (
          <div className="gm-hl" id="gnb-hl">
            <p className="gm-sec">
              <Globe />
              화면 언어 (Language)
            </p>
            <nav className="gm-lang" aria-label="Language">
              <Link data-hl="ko" lang="ko" href="/" prefetch={false} aria-current="true" onClick={() => keepLang("ko")}>
                한국어
                <Check />
              </Link>
              <a data-hl="en" lang="en" href={enHref} onClick={() => keepLang("en")}>
                English
                <Check />
              </a>
            </nav>
          </div>
        )}
        <p className="gm-foot">
          <a href="/about/">소개</a>
          <a href="/privacy/">개인정보처리방침</a>
          <a href="/contact/">연락처</a>
        </p>
      </div>
    </>
  );
}

// 로그인과 마이페이지(시안 design/kakao-login K15). 저장값을 읽는 규칙은 ../lib/me.ts(tools/gnb.py 의 SCRIPT 와 같다)
function MeButton() {
  const [me, setMe] = useState<Me>({ on: false, nick: "", streak: 0 });
  useEffect(() => setMe(readMe()), []);
  return (
    <a
      className={`gnb-tap gnb-me${me.on ? " in" : ""}`}
      id="gnb-me"
      href={me.on ? "/me/" : "/login/?next=%2F"}
      aria-label={me.on ? `마이페이지${me.streak ? `, 연속 ${me.streak}일` : ""}` : "로그인"}
    >
      <span className="gnb-pill">
        <span className="gm-ic">
          <svg viewBox="0 0 24 24">
            <circle cx="12" cy="8" r="4" />
            <path d="M4 21c1.5-4 4.5-6 8-6s6.5 2 8 6" />
          </svg>
        </span>
        <span className="gm-av">{me.on ? me.nick.charAt(0) || "나" : ""}</span>
        <span className="gm-t">{me.on ? "마이페이지" : "로그인"}</span>
        <span className="gm-b" hidden={!me.streak}>
          {me.streak ? `${me.streak}일` : ""}
        </span>
      </span>
    </a>
  );
}
