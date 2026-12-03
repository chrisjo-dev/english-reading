// 첫 화면 오픈채팅 홍보 팝업(시안 design/openchat-popup O01, 2026-12-03 승인)이 언제 뜰지 정한다.
// 닫기, 바깥 누르기, Esc, "일주일 동안 보지 않기"는 모두 이 기기에서 7일 숨김. "들어가기"를 누르면 다시 띄우지 않는다.
// localStorage 가 막힌 브라우저(일부 인앱, 사생활 보호)에서도 지키려고 쿠키에도 같이 적고 둘 중 하나라도 있으면 따른다.
export const OPENCHAT_URL = "https://open.kakao.com/o/gQGcsVYi";
export const KEY = "dkh-openchat";
export const WEEK = 7 * 24 * 60 * 60 * 1000;
// 홍보를 끝낼 날(이 날 0시부터 안 뜬다). 빈 값이면 끝없이 띄운다
export const END = "";

// 저장값: "joined" 또는 숨김이 풀리는 시각(밀리초 숫자 문자열)
export function shouldShow(saved: (string | null)[], now: number, end = END): boolean {
  if (end && now >= new Date(end + "T00:00:00+09:00").getTime()) return false;
  for (const v of saved) {
    if (!v) continue;
    if (v === "joined") return false;
    const until = Number(v);
    // 시계를 크게 되돌린 기기에서 영영 숨지 않게, 7일보다 먼 값은 무시한다
    if (Number.isFinite(until) && until > now && until - now <= WEEK) return false;
  }
  return true;
}

function readCookie(): string | null {
  const m = document.cookie.match(new RegExp("(?:^|; )" + KEY + "=([^;]*)"));
  return m ? decodeURIComponent(m[1]) : null;
}

export function readSaved(): (string | null)[] {
  let ls: string | null = null;
  try { ls = localStorage.getItem(KEY); } catch {}
  let ck: string | null = null;
  try { ck = readCookie(); } catch {}
  return [ls, ck];
}

export function save(value: string, maxAgeSec: number): void {
  try { localStorage.setItem(KEY, value); } catch {}
  try { document.cookie = `${KEY}=${encodeURIComponent(value)}; max-age=${maxAgeSec}; path=/; SameSite=Lax`; } catch {}
}

export function hideWeek(now = Date.now()): void {
  save(String(now + WEEK), WEEK / 1000);
}

export function markJoined(): void {
  save("joined", 400 * 24 * 60 * 60);  // 쿠키 최대 보관 기간 안에서 넉넉히
}
