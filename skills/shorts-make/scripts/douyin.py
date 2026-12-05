#!/usr/bin/env python3
"""더우인 영상 찾기·받기 (로그인 없이).
더우인 웹 검색은 로그인 필수이고, 해외 번호(+82)로 문자 로그인을 시도하면 '请使用抖音手机APP登录'가 떠서 막힌다(12/05).
대신 바이두 검색(site:douyin.com)으로 영상 주소를 찾고, 영상 페이지는 로그인 없이 열리니 <video> 주소를 읽어 curl로 받는다.
  python3 douyin.py find "汉服 喷火" ["古风 喷火" ...]   -> 주소 || 제목
  python3 douyin.py get 7445297273149426979 --out dir    -> dir/<id>.mp4 + 제목·좋아요 줄
크롬은 chromectl(Profile 1)로만 연다. tmux -L gh 안에서 돌린다.
"""
import sys, os, time, json, re, argparse, subprocess, urllib.parse
sys.path.insert(0, os.path.expanduser('~/.claude/skills/chrome-direct'))
import chromectl as c

def find(qs, profile='Profile 1'):
    out = []
    for q in qs:
        m = c.new_tab("https://www.baidu.com/s?wd=" + urllib.parse.quote(q + ' site:douyin.com'), profile=profile)
        try:
            time.sleep(10)
            r = c.run_js(m, r"""JSON.stringify([...document.querySelectorAll('[mu]')].map(d=>[d.getAttribute('mu'),(d.querySelector('h3')||d).innerText.replace(/\s+/g,' ').slice(0,90)]).filter(x=>/douyin\.com\/video\/\d+/.test(x[0])))""")
            for u, t in json.loads(r or '[]'):
                if u not in [o[0] for o in out]:
                    out.append((u, t)); print(u, '||', t, flush=True)
        finally:
            c.close_tab(m)
    return out

def get(vid, outdir, profile='Profile 1'):
    os.makedirs(outdir, exist_ok=True)
    m = c.new_tab("https://www.douyin.com/video/" + vid, profile=profile)
    try:
        src = ''
        for _ in range(6):
            time.sleep(4)
            src = c.run_js(m, r"""(()=>{const v=document.querySelector('video');if(!v)return '';const s=[...v.querySelectorAll('source')].map(x=>x.src).filter(Boolean);return s[0]||v.currentSrc||''})()""") or ''
            if src.startswith('http'): break
        info = c.run_js(m, r"""(document.querySelector('[data-e2e=video-detail]')||document.body).innerText.replace(/\s+/g,' ').slice(0,200)""")
    finally:
        c.close_tab(m)
    if not src.startswith('http'):
        print('RESULT: FAIL no video src'); return None
    p = os.path.join(outdir, vid + '.mp4')
    subprocess.run(['curl', '-sL', '-m', '120', '-A', 'Mozilla/5.0 (Macintosh) Chrome/130', '-e', 'https://www.douyin.com/', '-o', p, src], check=True)
    print('INFO', info); print('RESULT: OK', p)
    return p

if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('cmd', choices=['find', 'get']); ap.add_argument('args', nargs='+')
    ap.add_argument('--out', default='.'); ap.add_argument('--profile', default='Profile 1')
    a = ap.parse_args()
    if a.cmd == 'find': find(a.args, a.profile)
    else:
        for v in a.args: get(re.sub(r'\D', '', v), a.out, a.profile)
