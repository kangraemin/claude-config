#!/usr/bin/env python3
"""weinovel_episodes.py — 웨이노벨(weinovel.com) 작품 회차를 md 원고에서 올리고(공개) 사이트 저장본과 대조한다.

사용법:
  python3 weinovel_episodes.py verify --novel 469 --dir submission/김은미 [--profile "Profile 16"]
  python3 weinovel_episodes.py post   --novel 469 --dir submission/김은미 --ills work/img-em/ills.json --img-dir work/img-em [--submit]
  python3 weinovel_episodes.py entry  [--profile "Profile 16"]        # /contest/my-entries 출력(stage·checklist)

하는 일:
- md 첫 줄 '# N화 제목' → 회차 제목(N화 뺌), 2줄부터 본문. 빈 줄로 문단을 나누고, 여러 줄 문단은 줄마다 TEXT 블록(보고서 줄이 한 문단으로 뭉치지 않게).
- ills.json [{key, ep, anchor}] → 해당 회차에서 anchor 문단 뒤에 IMAGE 블록. 그림은 <img-dir>/<key>.jpg를 /api/writer/episodes/upload-image로 올림.
- 이미 있는 회차(같은 episodeNumber)는 PUT으로 덮고, 없으면 POST. 저장본 블록이 원고와 같으면 건너뜀(멱등). --submit 없으면 무엇을 할지만 출력.
- verify: 사이트 저장본 블록 JSON == 원고 블록인지, 공개 여부, 글자 수(줄바꿈 제외)를 회차마다 출력.

사전 조건: 그 Chrome 프로필에서 weinovel.com 로그인(구글), 참가 신청·작품 등록 완료(작품 id).
왜 화면 대신 API: 편집기(contenteditable) 붙여넣기는 문단·그림 위치가 흔들림. 페이지 안 fetch에 localStorage accessToken(Bearer)을 붙이면 사이트가 쓰는 API 그대로 됨(쿠키만으로는 401).
함정: 새 에피소드 화면(/episodes/new)을 열기만 해도 빈 초안 '1화'가 자동 생성됨 → 같은 번호로 PUT해서 덮는다.
      참가 신청 '등록하고 공모전 참가'는 alert('소설이 등록되었습니다')를 띄워 JS가 막힘 → 창을 앞으로 띄우고 확인 버튼을 클릭해야 함(이 스크립트 범위 밖).
"""
import argparse, base64, json, os, re, sys, time
sys.path.insert(0, os.path.expanduser('~/.claude/skills/chrome-direct'))
import chromectl as c

BASE = 'https://weinovel.com'

def build(dirp, ills=None):
    eps = []
    for i in range(1, 200):
        p = os.path.join(dirp, f'{i:02d}.md')
        if not os.path.exists(p): break
        L = open(p, encoding='utf-8').read().split('\n')
        title = re.sub(rf'^#\s*{i}화\s*', '', L[0]).lstrip('# ').strip()
        body = '\n'.join(L[1:])
        blocks = []
        for para in [x.strip() for x in re.split(r'\n\s*\n', body) if x.strip()]:
            for line in [l.strip() for l in para.split('\n') if l.strip()]:
                blocks.append({'type': 'TEXT', 'data': {'text': line}})
            for il in (ills or []):
                if il['ep'] == i and il['anchor'] in para:
                    blocks.append({'type': 'IMAGE', 'data': {'url': il['url']}})
        eps.append({'n': i, 'title': title, 'blocks': blocks, 'md_chars': len(body.replace('\n', ''))})
    return eps

def api(t, method, path, body=None):
    b = '' if body is None else ',body:' + json.dumps(json.dumps(body, ensure_ascii=False), ensure_ascii=False)
    c.run_js(t, "window.__wr=null;fetch('/api'+" + json.dumps(path) + ",{method:" + json.dumps(method) +
             ",headers:{'Authorization':'Bearer '+localStorage.getItem('accessToken'),'Content-Type':'application/json'}" + b +
             "}).then(r=>r.text().then(x=>window.__wr=JSON.stringify({s:r.status,t:x})));1")
    for _ in range(60):
        time.sleep(0.7)
        v = c.run_js(t, 'window.__wr')
        if v and v not in ('null', 'missing value'):
            d = json.loads(v); return d['s'], d['t']
    raise RuntimeError('api timeout ' + path)

def upload(t, novel, path):
    b64 = base64.b64encode(open(path, 'rb').read()).decode()
    c.run_js(t, "window.__b64='';1")
    for i in range(0, len(b64), 90000):
        c.run_js(t, 'window.__b64+=' + json.dumps(b64[i:i + 90000]) + ';1')
    name = os.path.basename(path)
    c.run_js(t, "window.__wr=null;(()=>{const s=atob(window.__b64);const u=new Uint8Array(s.length);for(let i=0;i<s.length;i++)u[i]=s.charCodeAt(i);"
             "const fd=new FormData();fd.append('file',new File([u]," + json.dumps(name) + ",{type:'image/jpeg'}));fd.append('novelId','" + str(novel) + "');"
             "fetch('/api/writer/episodes/upload-image',{method:'POST',headers:{'Authorization':'Bearer '+localStorage.getItem('accessToken')},body:fd})"
             ".then(r=>r.text().then(x=>window.__wr=JSON.stringify({s:r.status,t:x})));return 1})()")
    for _ in range(90):
        time.sleep(1)
        v = c.run_js(t, 'window.__wr')
        if v and v not in ('null', 'missing value'):
            d = json.loads(v)
            if d['s'] == 200: return BASE + json.loads(d['t'])['url']
            raise RuntimeError('upload ' + v[:200])
    raise RuntimeError('upload timeout')

def site_eps(t, novel):
    s, x = api(t, 'GET', f'/writer/novels/{novel}/episodes')
    out = {}
    for e in json.loads(x):
        s2, d = api(t, 'GET', f"/writer/novels/{novel}/episodes/{e['id']}")
        d = json.loads(d); d['blocks'] = json.loads(d.get('content') or '[]'); out[e['episodeNumber']] = d
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=['verify', 'post', 'entry'])
    ap.add_argument('--novel', type=int); ap.add_argument('--dir'); ap.add_argument('--ills'); ap.add_argument('--img-dir')
    ap.add_argument('--profile', default='Profile 16'); ap.add_argument('--submit', action='store_true')
    a = ap.parse_args()
    t = c.new_tab(BASE + '/contest', a.profile); time.sleep(5)
    try:
        if a.cmd == 'entry':
            s, x = api(t, 'GET', '/contest/my-entries'); print(x[:1500]); print('RESULT: OK' if s == 200 else f'RESULT: FAIL {s}'); return
        site = site_eps(t, a.novel)
        if a.cmd == 'verify':
            eps = build(a.dir); bad = 0
            for e in eps:
                d = site.get(e['n'])
                if not d: print(e['n'], '없음'); bad += 1; continue
                txt = [b for b in d['blocks'] if b['type'] == 'TEXT']; mine = [b for b in e['blocks'] if b['type'] == 'TEXT']
                ok = txt == mine and d.get('published') and d.get('title') == e['title']
                bad += not ok
                print(e['n'], 'OK' if ok else 'DIFF', 'pub', d.get('published'), 'chars', len(''.join(b['data']['text'] for b in txt)), '/', e['md_chars'],
                      'img', sum(b['type'] == 'IMAGE' for b in d['blocks']))
            print('RESULT: OK' if not bad else f'RESULT: DIFF {bad}'); return
        ills = json.load(open(a.ills)) if a.ills else []
        have = {b['data']['url'].rsplit('_', 1)[-1] for d in site.values() for b in d['blocks'] if b['type'] == 'IMAGE'}
        for il in ills:
            fn = il['key'] + '.jpg'
            ex = [b['data']['url'] for d in site.values() for b in d['blocks'] if b['type'] == 'IMAGE' and b['data']['url'].endswith('_' + fn)]
            il['url'] = ex[0] if ex else (upload(t, a.novel, os.path.join(a.img_dir, fn)) if a.submit else BASE + '/upimage/DRYRUN_' + fn)
        n = 0
        for e in build(a.dir, ills):
            d = site.get(e['n'])
            if d and d['blocks'] == e['blocks'] and d.get('published'): print(e['n'], '같음 — 건너뜀'); continue
            body = {'title': e['title'], 'episodeNumber': e['n'], 'requiredCredit': 0, 'published': True, 'content': json.dumps(e['blocks'], ensure_ascii=False)}
            if not a.submit: print(e['n'], ('PUT' if d else 'POST'), '예정 (--submit 없음)'); continue
            s, x = api(t, 'PUT', f"/writer/novels/{a.novel}/episodes/{d['id']}", body) if d else api(t, 'POST', f'/writer/novels/{a.novel}/episodes', body)
            print(e['n'], s, x[:120]); n += s == 200
        print(f'RESULT: OK posted={n}' if a.submit else 'RESULT: DRYRUN')
    finally:
        c.close_tab(t)

if __name__ == '__main__':
    main()
