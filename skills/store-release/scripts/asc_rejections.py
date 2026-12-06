#!/usr/bin/env python3
"""App Store 반려 원문(Resolution Center)을 로그인된 Chrome의 ASC 세션으로 읽는다.
사용: asc_rejections.py <앱ID> [<앱ID> ...] [--profile "Profile 1"] [--out dir]
왜 화면 세션인가: 반려 원문은 공개 API에 없고 asc web은 비밀번호+2FA가 필요하다. 크롬엔 패스키로 로그인돼 있다.
하는 일: /iris/v1 reviewSubmissions → resolutionCenterThreads → resolutionCenterMessages를 페이지 안 fetch로 읽어 앱별 md로 저장.
마지막 줄 RESULT: OK n | BLOCKED 이유"""
import sys, os, json, time, re, argparse, html
sys.path.insert(0, os.path.expanduser('~/.config/claude-accounts/personal/skills/chrome-direct'))
import chromectl as c

ap = argparse.ArgumentParser(); ap.add_argument('apps', nargs='+'); ap.add_argument('--profile', default='Profile 1')
ap.add_argument('--out', default='.'); a = ap.parse_args()

JS_START = r"""
window.__rej = {state:'run'};
(async () => {
 const g = async u => { const r = await fetch(u, {credentials:'include', headers:{'x-csrf-itc':'[asc-ui]'}}); if(!r.ok) throw new Error(r.status+' '+u); return r.json(); };
 const out = {};
 for (const app of APPS) {
  try {
   const subs = await g(`/iris/v1/apps/${app}/reviewSubmissions?limit=20`);
   out[app] = [];
   for (const s of subs.data) {
     let th; try { th = await g(`/iris/v1/resolutionCenterThreads?filter[reviewSubmission]=${s.id}`); } catch(e) { th = {data:[]}; }
     const threads = [];
     for (const t of th.data) {
       const m = await g(`/iris/v1/resolutionCenterThreads/${t.id}/resolutionCenterMessages?include=rejections&limit=50`);
       threads.push({thread:t.attributes, messages:m.data.map(x=>x.attributes), rejections:(m.included||[]).map(x=>x.attributes)});
     }
     out[app].push({id:s.id, state:s.attributes.state, submitted:s.attributes.submittedDate, threads});
   }
  } catch(e) { out[app] = {error:String(e)}; }
 }
 window.__rej = {state:'done', out};
})().catch(e => window.__rej = {state:'err', err:String(e)});
return 'started';
"""

t = c.new_tab('https://appstoreconnect.apple.com/apps', profile=a.profile)
try:
    for _ in range(20):
        time.sleep(2)
        u = c.js_json(t, "return location.href")
        if u and 'appstoreconnect.apple.com/apps' in u and 'login' not in u: break
    else:
        print('RESULT: BLOCKED ASC 로그인 안 됨'); sys.exit(1)
    time.sleep(3)
    c.js_json(t, JS_START.replace('APPS', json.dumps(a.apps)))
    for _ in range(120):
        time.sleep(3)
        r = c.js_json(t, "return window.__rej", timeout=60)
        if r and r.get('state') != 'run': break
    if not r or r.get('state') != 'done':
        print('RESULT: BLOCKED', (r or {}).get('err')); sys.exit(1)
    os.makedirs(a.out, exist_ok=True)
    n = 0
    for app, subs in r['out'].items():
        p = os.path.join(a.out, f'{app}.json'); json.dump(subs, open(p, 'w'), ensure_ascii=False, indent=1)
        lines = [f'# {app}']
        if isinstance(subs, dict): lines.append(f'- 오류 {subs.get("error")}')
        else:
            for s in subs:
                for th in s['threads']:
                    for m in th['messages']:
                        body = re.sub(r'<[^>]+>', '\n', html.unescape(m.get('messageBody') or '')); body = re.sub(r'\n\s*\n+', '\n', body).strip()
                        lines.append(f'\n## {s["state"]} {m.get("createdDate","")}\n{body}'); n += 1
                    for rj in th['rejections']:
                        lines.append(f'- 사유 {json.dumps(rj.get("reasons"), ensure_ascii=False)}')
        open(os.path.join(a.out, f'{app}.md'), 'w').write('\n'.join(lines))
    print(f'RESULT: OK {n} messages -> {a.out}')
finally:
    c.close_tab(t)
