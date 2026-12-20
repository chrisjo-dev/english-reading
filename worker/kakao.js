// 카카오 로그인 코드를 id_token 으로 바꿔 준다(릴리랑 worker/kakao.js 와 같은 방식).
// Client Secret 이 필요한 단계라 브라우저 대신 여기서 한다. 돌려주는 것은 id_token 하나뿐이다.
// 세션은 브라우저가 Supabase signInWithIdToken 으로 만든다.
// 비밀값: npx wrangler secret put KAKAO_REST_API_KEY, KAKAO_CLIENT_SECRET. 저장소에는 넣지 않는다.
// 사이트(dokhaehanip.com)와 주소가 달라서(api.dokhaehanip.com) CORS 를 사이트 한 곳에만 연다.
const TOKEN_URL = 'https://kauth.kakao.com/oauth/token';
const SITE = 'https://dokhaehanip.com';
const MAX_BODY = 2048;
const CODE_RE = /^[A-Za-z0-9_-]{1,512}$/;

function cors(origin) {
  return {
    'Access-Control-Allow-Origin': origin,
    'Access-Control-Allow-Methods': 'POST, OPTIONS',
    'Access-Control-Allow-Headers': 'Content-Type',
    'Access-Control-Max-Age': '600',
    Vary: 'Origin',
  };
}

function json(status, obj, origin) {
  return new Response(JSON.stringify(obj), {
    status,
    headers: { 'Content-Type': 'application/json', 'Cache-Control': 'no-store', ...(origin ? cors(origin) : {}) },
  });
}

export async function kakaoToken(request, env, fetchImpl = fetch) {
  const origin = env.SITE_ORIGIN || SITE;
  const ok = request.headers.get('Origin') === origin;
  if (request.method === 'OPTIONS') {
    return ok ? new Response(null, { status: 204, headers: cors(origin) }) : json(403, { error: 'forbidden' });
  }
  if (request.method !== 'POST') return json(405, { error: 'method_not_allowed' }, ok ? origin : null);
  if (!ok) return json(403, { error: 'forbidden' });
  if (!env.KAKAO_REST_API_KEY || !env.KAKAO_CLIENT_SECRET) return json(500, { error: 'not_configured' }, origin);

  const text = await request.text();
  if (text.length > MAX_BODY) return json(400, { error: 'bad_request' }, origin);
  let code;
  try { code = JSON.parse(text).code; } catch { return json(400, { error: 'bad_request' }, origin); }
  if (typeof code !== 'string' || !CODE_RE.test(code)) return json(400, { error: 'bad_request' }, origin);

  const idToken = await exchange(env, code, origin + '/join/callback/', fetchImpl);
  return idToken ? json(200, { id_token: idToken }, origin) : json(400, { error: 'exchange_failed' }, origin);
}

// 인가 코드를 id_token 으로 바꾼다. 실패하면 null
async function exchange(env, code, redirectUri, fetchImpl) {
  try {
    const res = await fetchImpl(TOKEN_URL, {
      method: 'POST',
      headers: { 'Content-Type': 'application/x-www-form-urlencoded;charset=utf-8' },
      body: new URLSearchParams({
        grant_type: 'authorization_code',
        client_id: env.KAKAO_REST_API_KEY,
        client_secret: env.KAKAO_CLIENT_SECRET,
        redirect_uri: redirectUri,
        code,
      }),
    });
    if (!res.ok) return null;
    const data = await res.json();
    return data && typeof data.id_token === 'string' && data.id_token ? data.id_token : null;
  } catch { return null; }
}

// iOS 앱 카카오 로그인(1.1). 앱의 시스템 로그인 창(ASWebAuthenticationSession)이 카카오 인가 뒤 여기로 오면
// 코드를 id_token 으로 바꿔 앱 주소(dokhaehanip://auth)로 돌려보낸다. 그 창만 이 주소를 받는다.
// id_token 은 앱이 만든 nonce 의 해시를 담고 있어 원래 nonce 를 모르면 Supabase 세션을 만들 수 없다.
// 카카오 개발자 콘솔의 Redirect URI 에 APP_BACK 을 등록해야 한다.
export const APP_BACK = 'https://api.dokhaehanip.com/kakao/app';
const STATE_RE = /^[a-f0-9]{32}$/;
export async function kakaoApp(request, env, fetchImpl = fetch) {
  const u = new URL(request.url), state = u.searchParams.get('state') || '';
  const back = (q) => new Response(null, { status: 302, headers: { Location: 'dokhaehanip://auth?' + new URLSearchParams(q), 'Cache-Control': 'no-store' } });
  if (request.method !== 'GET') return new Response(null, { status: 405 });
  if (!STATE_RE.test(state)) return new Response(null, { status: 400 });
  if (u.searchParams.get('error') === 'access_denied') return back({ error: 'canceled', state });
  const code = u.searchParams.get('code') || '';
  if (!CODE_RE.test(code) || !env.KAKAO_REST_API_KEY || !env.KAKAO_CLIENT_SECRET) return back({ error: 'failed', state });
  const idToken = await exchange(env, code, APP_BACK, fetchImpl);
  return back(idToken ? { id_token: idToken, state } : { error: 'failed', state });
}
