"use client";

import { useEffect, useRef, useState } from "react";
import { fireGtag } from "@/lib/gtag";
import { KEY, OPENCHAT_URL, hideWeek, markJoined, readSaved, shouldShow } from "@/lib/openchat";

// 첫 화면 오픈채팅 홍보 팝업(시안 design/openchat-popup O01). 들어오고 2초 뒤 한 번 뜬다. 언제 뜰지는 lib/openchat.ts
export default function OpenChat() {
  const [open, setOpen] = useState(false);
  const join = useRef<HTMLAnchorElement>(null);

  useEffect(() => {
    if (!shouldShow(readSaved(), Date.now())) return;
    // 2초 사이 다른 탭에서 닫았을 수 있으니 띄우기 직전에 한 번 더 본다
    const t = setTimeout(() => { if (shouldShow(readSaved(), Date.now())) setOpen(true); }, 2000);
    // 떠 있는 동안 다른 탭에서 닫거나 들어가면 이 탭도 닫는다
    const onStorage = (e: StorageEvent) => { if (e.key === KEY && !shouldShow(readSaved(), Date.now())) setOpen(false); };
    window.addEventListener("storage", onStorage);
    return () => { clearTimeout(t); window.removeEventListener("storage", onStorage); };
  }, []);

  useEffect(() => {
    if (!open) return;
    join.current?.focus();
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") close("esc"); };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [open]);

  function close(how: string) {
    hideWeek();
    setOpen(false);
    fireGtag("openchat_close", { how });
  }

  if (!open) return null;
  return (
    <div className="oc-dim" onClick={(e) => { if (e.target === e.currentTarget) close("outside"); }}>
      <div className="oc-card" role="dialog" aria-modal="true" aria-labelledby="oc-t">
        <button type="button" className="oc-x" aria-label="닫기" onClick={() => close("x")}>
          <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3 3l10 10M13 3L3 13" stroke="currentColor" strokeWidth="2" strokeLinecap="round" /></svg>
        </button>
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img className="oc-duck" src="/assets/brand/duck-lying-512.png" alt="" width={96} height={96} />
        <p className="oc-k">새 소식</p>
        <h2 className="oc-t" id="oc-t">독해한입 오픈채팅방이<br />열렸어요</h2>
        <p className="oc-d">오늘 지문 이야기, 해석 질문,<br />공부 기록을 같이 나눠요.<br />닉네임으로 편하게 들어오세요.</p>
        <a ref={join} className="oc-go" href={OPENCHAT_URL} target="_blank" rel="noopener noreferrer"
          onClick={() => { markJoined(); setOpen(false); fireGtag("openchat_join", {}); }}>
          <svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M12 3C6.5 3 2 6.6 2 11c0 2.8 1.9 5.3 4.7 6.7l-1 3.6c-.1.3.3.6.6.4l4.3-2.8c.5.1.9.1 1.4.1 5.5 0 10-3.6 10-8S17.5 3 12 3z" /></svg>
          카카오톡 오픈채팅 들어가기
        </a>
        <button type="button" className="oc-later" onClick={() => close("week")}>일주일 동안 보지 않기</button>
      </div>
    </div>
  );
}
