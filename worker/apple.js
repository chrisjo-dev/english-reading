// iOS 앱 계정 삭제 때 Sign in with Apple 토큰을 철회한다(App Store 계정 삭제 요구, 2026-12-18 보안 리뷰).
// 앱이 Apple 확인 창에서 새로 받은 authorization code 를 보내면, client_secret(ES256 JWT)으로 refresh token 을 받아 바로 철회한다.
// 비밀값: npx wrangler secret put APPLE_TEAM_ID, APPLE_KEY_ID, APPLE_PRIVATE_KEY(.p8 파일 내용). 저장소에는 넣지 않는다.
import { reply } from './events.js';

const APP = 'capacitor://localhost';
const CLIENT_ID = 'com.dokhaehanip.app';
const CODE_RE = /^[A-Za-z0-9._-]{1,1024}$/;
const b64url = (buf) => btoa(String.fromCharCode(...new Uint8Array(buf))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
const enc = (o) => b64url(new TextEncoder().encode(JSON.stringify(o)));

export async function clientSecret(env, now = Date.now()) {
  const pem = env.APPLE_PRIVATE_KEY.replace(/-----[^-]+-----/g, '').replace(/\s+/g, '');
  const der = Uint8Array.from(atob(pem), (c) => c.charCodeAt(0));
  const key = await crypto.subtle.importKey('pkcs8', der, { name: 'ECDSA', namedCurve: 'P-256' }, false, ['sign']);
  const iat = Math.floor(now / 1000);
  const body = enc({ alg: 'ES256', kid: env.APPLE_KEY_ID }) + '.' +
    enc({ iss: env.APPLE_TEAM_ID, iat, exp: iat + 300, aud: 'https://appleid.apple.com', sub: CLIENT_ID });
  const sig = await crypto.subtle.sign({ name: 'ECDSA', hash: 'SHA-256' }, key, new TextEncoder().encode(body)); // WebCrypto 는 JWT 와 같은 r||s 모양
  return body + '.' + b64url(sig);
}

export async function appleRevoke(request, env, fetchImpl = fetch) {
  if (request.method !== 'POST') return reply(405);
  if (request.headers.get('Origin') !== APP) return reply(403);
  if (env.APP_LIMIT) {
    const { success } = await env.APP_LIMIT.limit({ key: 'apple:' + (request.headers.get('CF-Connecting-IP') || 'none') });
    if (!success) return reply(429, APP);
  }
  if (!env.APPLE_TEAM_ID || !env.APPLE_KEY_ID || !env.APPLE_PRIVATE_KEY) return reply(500, APP);
  const text = await request.text();
  let code;
  try { code = JSON.parse(text).code; } catch { code = null; }
  if (text.length > 2048 || typeof code !== 'string' || !CODE_RE.test(code)) return reply(400, APP);
  try {
    const secret = await clientSecret(env);
    const form = (o) => ({ method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' }, body: new URLSearchParams({ client_id: CLIENT_ID, client_secret: secret, ...o }) });
    const t = await fetchImpl('https://appleid.apple.com/auth/token', form({ grant_type: 'authorization_code', code }));
    if (!t.ok) return reply(502, APP);
    const { refresh_token: rt } = await t.json();
    if (typeof rt !== 'string' || !rt) return reply(502, APP);
    const r = await fetchImpl('https://appleid.apple.com/auth/revoke', form({ token: rt, token_type_hint: 'refresh_token' }));
    return reply(r.ok ? 204 : 502, APP);
  } catch { return reply(502, APP); }
}
