#!/usr/bin/env python3
"""일레븐랩스 Voice Library 목록을 긁어 JSON으로 저장한다(읽기만, 크레딧 0).
사용법: python3 elevenlabs_voice_library.py out.json [--gender male|female] [--lang en] [--accent american] [--use social_media] [--search 이름] [--rounds 25]
하는 일: 필터 건 목록을 끝까지 내리며 줄마다 이름·글(설명, 사용량)을 모은다. 이름 뒤 사용량(예 399.9K)으로 많이 쓰인 순서를 볼 수 있다.
사전 조건: Chrome Profile 1에 일레븐랩스 로그인. API 키는 쓰지 않는다(사용자 지시: 웹에서만).
함정: voice id는 화면에서 안 읽힌다. 목소리는 이름으로 elevenlabs_tts.py --voice "<이름>" --exact에 넘긴다. 목록이 줄을 재활용해서 내리는 동안 모아야 한다.
"""
import argparse, json, os, sys, time
from urllib.parse import urlencode
sys.path.insert(0, os.path.expanduser('~/.claude/skills/chrome-direct'))
import chromectl as c  # noqa: E402

JS = '''
const seen=window.__vv=window.__vv||{};
for(const e of document.querySelectorAll('li')){const x=e.innerText.trim(); if(x.length>40&&!e.closest('nav,aside')&&/\\d[KMB]?\\b/.test(x)){const k=x.split('\\n')[0]+'|'+x.slice(0,120); seen[k]=x.slice(0,700)}}
const sc=[...document.querySelectorAll('*')].filter(e=>e.scrollHeight>e.clientHeight+400&&e.clientHeight>300).sort((a,b)=>b.scrollHeight-a.scrollHeight)[0]; if(sc)sc.scrollTop=sc.scrollHeight; else scrollTo(0,1e7);
return Object.keys(seen).length
'''


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('out'); ap.add_argument('--gender'); ap.add_argument('--lang'); ap.add_argument('--accent')
    ap.add_argument('--use'); ap.add_argument('--search'); ap.add_argument('--rounds', type=int, default=25)
    a = ap.parse_args()
    q = {'gender': a.gender, 'required_languages': a.lang, 'accent': a.accent, 'use_cases': a.use, 'search': a.search}
    t = c.new_tab('https://elevenlabs.io/app/voice-library?' + urlencode({k: v for k, v in q.items() if v}), profile='Profile 1')
    try:
        time.sleep(7)
        last = same = 0
        for _ in range(a.rounds):
            n = c.js_json(t, JS, timeout=30) or 0
            same = same + 1 if n == last else 0
            last = n
            if same >= 4:
                break
            time.sleep(1.3)
        d = c.js_json(t, 'return Object.values(window.__vv||{})', timeout=60) or []
    finally:
        c.close_tab(t)
    rows = [{'name': x.split('\n')[0].strip(), 'text': x} for x in d]
    json.dump(rows, open(a.out, 'w'), ensure_ascii=False, indent=1)
    print(f'{len(rows)}개 → {a.out}')
    print('RESULT: ' + ('OK' if rows else 'FAIL 목록 0개(로그인·화면 확인)'))
    sys.exit(0 if rows else 1)


if __name__ == '__main__':
    main()
