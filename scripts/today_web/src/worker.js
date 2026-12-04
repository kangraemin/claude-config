// 하루 작업 — 비공개 페이지. 주소 ?k=<BOARD_KEY> 한 번 → 쿠키 1년.
const authed = (req, env) => { const m = (req.headers.get("cookie") || "").match(/(?:^|;\s*)tk=([^;]+)/); return !!(m && decodeURIComponent(m[1]) === env.KEY); };
const lock = s => new Response(`<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex"><title>한 일</title><style>body{margin:0;padding:64px 24px;font-family:-apple-system,BlinkMacSystemFont,"Apple SD Gothic Neo",sans-serif;color:#191f28}main{max-width:400px;margin:auto}h1{font-size:24px;margin:0 0 24px}input{width:100%;box-sizing:border-box;font-size:17px;padding:16px;border:0;background:#f2f4f6;border-radius:14px;margin-bottom:12px;outline:none}button{width:100%;font-size:17px;font-weight:600;padding:16px;border:0;border-radius:14px;background:#3182f6;color:#fff}</style></head><body><main><h1>${s === 403 ? "열쇠가 달라요" : "열쇠"}</h1><form onsubmit="event.preventDefault();var k=document.getElementById('k').value.trim();if(k)location.href='/?k='+encodeURIComponent(k)"><input id="k" autocomplete="off" autocapitalize="off"><button>열기</button></form></main></body></html>`, { status: s, headers: { "content-type": "text/html; charset=utf-8", "cache-control": "no-store" } });
export default {
  async fetch(req, env) {
    const url = new URL(req.url), k = url.searchParams.get("k");
    if (url.pathname === "/robots.txt") return new Response("User-agent: *\nDisallow: /\n");
    let ck = null;
    if (k) { if (k !== env.KEY) return lock(403); ck = `tk=${encodeURIComponent(k)}; Max-Age=31536000; Path=/; Secure; SameSite=Lax`; }
    if (!ck && !authed(req, env)) return lock(401);
    if (ck) return new Response(null, { status: 302, headers: { location: "/", "set-cookie": ck } });
    const p = url.pathname === "/" ? "/index.html" : url.pathname;
    const r = await env.ASSETS.fetch(new Request(new URL(p, url.origin), req));
    const h = new Headers(r.headers); h.set("cache-control", "no-store"); h.set("x-robots-tag", "noindex");
    return new Response(r.body, { status: r.status, headers: h });
  }
};
