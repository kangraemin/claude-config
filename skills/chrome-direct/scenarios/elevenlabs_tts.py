#!/usr/bin/env python3
"""일레븐랩스 웹(Text to Speech)에서 문장마다 목소리 mp3를 뽑아 폴더에 NN.mp3로 저장한다(결제 단계 없음).
사용: python3 elevenlabs_tts.py --voice "Anna Kim - Tender" --lines 문장.txt --out <폴더> [--search "Anna Kim"] [--start 0]
     python3 elevenlabs_tts.py --credits          # 남은 크레딧만 출력
- 문장.txt는 한 줄에 한 문장. 결과는 <폴더>/00.mp3, 01.mp3 … (이미 있는 번호는 건너뛴다 = 멱등).
- --voice: 라이브러리 목록에서 이름이 이 글로 시작하는 목소리를 'Use'로 고른다. 지금 고른 목소리와 같으면 그대로 쓴다.
- 쇼츠 렌더러는 편 JSON에 "voice_dir": "<폴더>"를 적으면 edge-tts 대신 이 파일을 쓴다(make_short.py·build_itemguide.py).
사전 조건: Chrome Profile 1이 elevenlabs.io에 로그인(remin1994 구글 계정). 크레딧 1글자=1(무료 10,000/월).
왜 화면 조작인가: 사용자 결정(12/11)으로 API 키·API 호출은 쓰지 않고 웹 화면에서만 뽑는다.
함정(12/12):
- 생성 1번에 Generation 1·2가 생기고 크레딧은 1번만 빠진다. 첫 'Download' 버튼이 Generation 1.
- 크레딧 숫자·<audio> src는 늦게 바뀐다. 끝남은 편집기 밖에 같은 문장이 하나 더 보이는 것(생성 카드)으로 본다.
- 두 번째 내려받기부터 크롬 '여러 파일 다운로드 허용' 질문이 뜬다. 한 번 허용하면 그 뒤로 안 뜬다(사이트 설정에 남음).
- 다운로드가 막히면 <audio>가 data:audio/mpeg;base64 일 때만 그 값을 직접 저장한다(blob:은 fetch 실패).
- 버튼 글이 'Generate speech\nLoading...'일 때가 있어 startsWith로 찾는다.
- 목소리를 못 고르면 만들지 않고 FAIL(exit 1)로 끝낸다. 예전엔 앞 목소리로 조용히 만들었다(12/12).
- 같은 문장을 목소리만 바꿔 뽑으면 앞 생성 카드를 새 카드로 착각한다. 그래서 시작할 때 화면을 새로 열고, 두 세션이 같이 쓰지 않게 잠근다(12/12).
"""
import argparse, base64, fcntl, glob, json, os, sys, time
sys.path.insert(0, os.path.expanduser('~/.claude/skills/chrome-direct'))
import chromectl as c  # noqa: E402

URL = 'https://elevenlabs.io/app/speech-synthesis/text-to-speech'
DL = os.path.expanduser('~/Downloads')


def tab():
    for t in c.tabs(with_id=True):
        if 'elevenlabs.io/app/speech-synthesis/text-to-speech' in str(t):
            return f'id:{t[4]}', False
    t = c.new_tab(URL, profile='Profile 1')
    time.sleep(6)
    return t, True


def J(t, body):
    return c.js_json(t, body, timeout=30)


def credits(t):
    # 상단 광고 띠 '30,000 credits for only $1'을 읽지 않게, 생성 버튼 옆 '9,219 credit…' 칸(글만 있는 요소)만 본다
    return J(t, "const e=[...document.querySelectorAll('span,div,p')].find(e=>e.children.length===0&&/^[\\d,]+ cre/.test(e.innerText.trim())); return e?e.innerText.trim().split(' ')[0]:null")


def cur_voice(t):
    # 지금 목소리 = 편집기 위 칩(x<700)과 오른쪽 Settings 칸(x>700)에 같은 이름으로 두 번 나오는 버튼 글
    return J(t, "const bs=[...document.querySelectorAll('button')].map(b=>[b.innerText.trim(),b.getBoundingClientRect().x]).filter(x=>x[0]&&x[0].length<90&&!x[0].includes('\\n')); const r=bs.find(x=>x[1]>700&&bs.some(y=>y[0]===x[0]&&y[1]<700)); return r?r[0]:null")


def pick_voice(t, name, search, exact=False, lang=''):
    """목소리 창에서 이름으로 고른다. exact면 이름이 똑같은 줄만, lang(예: American, Japanese)이 있으면 그 글자가 든 줄만 고른다(같은 이름이 여러 개라 Alex가 호주 목소리로 잡혔다)."""
    now = cur_voice(t) or ''
    if now == name and not (lang and ' - ' not in name):  # 'Alex'처럼 짧은 이름은 다른 나라 목소리일 수 있어 다시 고른다
        return 'same'
    J(t, f"const b=[...document.querySelectorAll('button')].find(b=>b.innerText.trim()==={json.dumps(now, ensure_ascii=False)}&&b.getBoundingClientRect().x>700); b&&b.click(); return 1")
    time.sleep(2)
    # 창이 처음부터 언어 필터(Korean)를 걸고 열려 영어 목소리가 안 나온다(12/12) → 필터부터 지운다
    J(t, "const b=[...document.querySelectorAll('[role=dialog] button')].find(b=>b.innerText.trim()==='Reset all filters'); b&&b.click(); return 1")
    time.sleep(1.5)
    r = 'NF'
    for box in ('Explore', 'My voices'):  # 기본 목소리(Adam - Dominant, Firm 등)는 My voices 쪽에만 있을 때가 있다
        J(t, f"const b=[...document.querySelectorAll('[role=dialog] button,[role=dialog] [role=tab],[role=dialog] [role=radio]')].find(b=>b.innerText.trim()==={box!r}); b&&b.click(); return 1")
        time.sleep(1.5)
        for q in dict.fromkeys([search, name]):
            # 상단 'Search everything' 말고 목소리 창 안 검색칸(마지막 search 입력칸)
            J(t, f"const i=[...document.querySelectorAll('input')].filter(i=>/search/i.test(i.placeholder||'')&&!/everything/i.test(i.placeholder||'')).pop(); if(!i) return 0; i.focus(); i.select(); document.execCommand('insertText',false,{json.dumps(q, ensure_ascii=False)}); return 1")
            time.sleep(3.5)
            r = J(t, f"const nm={json.dumps(name, ensure_ascii=False)}, lg={json.dumps(lang)}; const ls=[...document.querySelectorAll('[role=dialog] li')]; const ex=ls.filter(e=>e.innerText.trim().split('\\n')[0].trim()===nm); const li=(lg?ex.find(e=>e.innerText.includes(lg)):ex[0])||({str(not exact).lower()}?ls.find(e=>e.innerText.trim().startsWith(nm)):null); if(!li) return 'NF'; const u=[...li.querySelectorAll('button')].find(b=>(b.innerText||b.getAttribute('aria-label'))==='Use'); if(!u) return 'NOUSE'; u.click(); return 'ok '+li.innerText.replace(/\\s+/g,' ').slice(0,90)") or 'NF'
            if r.startswith('ok'):
                break
        if r.startswith('ok'):
            break
    if not r.startswith('ok'):
        return r
    print('고른 줄:', r[3:])
    for _ in range(8):
        time.sleep(1)
        cv = cur_voice(t) or ''
        if cv == name or (not exact and cv.startswith(name)):
            return 'ok'
    return 'notset ' + cv


def set_text(t, line):
    return J(t, "const ed=document.querySelector('.tiptap.ProseMirror'); const cn=ed.querySelector('[data-node-view-content]')||ed; const tg=cn.querySelector('p')||cn; ed.focus(); const r=document.createRange(); r.selectNodeContents(tg); const s=getSelection(); s.removeAllRanges(); s.addRange(r); document.execCommand('insertText',false," + json.dumps(line, ensure_ascii=False) + "); return cn.innerText.trim()")


def gen(t, line):
    pre = line[:12]
    for _ in range(10):
        r = J(t, "const b=[...document.querySelectorAll('button')].find(b=>/^(Re)?[Gg]enerate speech/.test(b.innerText.trim())); if(!b) return 'nobtn'; if(b.disabled||/Loading/.test(b.innerText)) return 'busy'; b.click(); return 'ok'")
        if r == 'ok':
            break
        time.sleep(1.5)
    else:
        return False
    for _ in range(40):
        time.sleep(1.5)
        if (J(t, f"return document.body.innerText.split({json.dumps(pre, ensure_ascii=False)}).length-1") or 0) >= 2:
            time.sleep(3)
            return True
    return False


def save(t, dest):
    before = set(os.listdir(DL))
    J(t, "const b=[...document.querySelectorAll('button')].filter(b=>(b.innerText||b.getAttribute('aria-label')||'').trim()==='Download')[0]; b&&b.click(); return 1")
    for _ in range(20):
        time.sleep(1)
        new = [f for f in os.listdir(DL) if f not in before and f.endswith('.mp3')]
        if new:
            os.replace(os.path.join(DL, new[0]), dest)
            return 'download'
    src = J(t, "const a=document.querySelector('audio'); return a&&a.src.startsWith('data:audio')?a.src.split(',')[1]:null")
    if src:
        open(dest, 'wb').write(base64.b64decode(src))
        return 'data'
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--voice'); ap.add_argument('--search'); ap.add_argument('--lines'); ap.add_argument('--out')
    ap.add_argument('--start', type=int, default=0); ap.add_argument('--exact', action='store_true'); ap.add_argument('--lang', default=''); ap.add_argument('--credits', action='store_true')
    a = ap.parse_args()
    lock = open('/tmp/elevenlabs_tts.lock', 'w'); fcntl.flock(lock, fcntl.LOCK_EX)  # 한 탭을 두 세션이 같이 쓰면 글·목소리가 섞인다
    t, opened = tab()
    try:
        if a.credits:
            print('RESULT: credits', credits(t)); return
        lines = [x.strip() for x in open(a.lines, encoding='utf-8') if x.strip()]
        os.makedirs(a.out, exist_ok=True)
        todo = [i for i in range(a.start, len(lines)) if not os.path.exists(f'{a.out}/{i:02d}.mp3')]
        need = sum(len(lines[i]) for i in todo)
        cr = int((credits(t) or '0').replace(',', ''))
        print(f'할 문장 {len(todo)}개 {need}글자, 남은 크레딧 {cr}')
        if todo and cr and need > cr:
            print('RESULT: FAIL 크레딧 부족'); sys.exit(1)
        if todo and a.voice:
            if not opened:
                c.goto(t, URL); time.sleep(6)
            r = pick_voice(t, a.voice, a.search or a.voice.split(' - ')[0], a.exact, a.lang)
            print('목소리', a.voice, r)
            if r not in ('same', 'ok'):
                print(f'RESULT: FAIL 목소리를 못 고름 {a.voice} ({r})'); sys.exit(1)
        for i in todo:
            got = set_text(t, lines[i])
            if got != lines[i]:
                print(f'RESULT: FAIL {i} 글 넣기 실패'); sys.exit(1)
            time.sleep(1.2)
            if not gen(t, lines[i]):
                print(f'RESULT: FAIL {i} 생성 시간 초과'); sys.exit(1)
            how = save(t, f'{a.out}/{i:02d}.mp3')
            if not how:
                print(f'RESULT: FAIL {i} 내려받기 실패(크롬 여러 파일 다운로드 허용 확인)'); sys.exit(1)
            print(f'{i:02d}.mp3 {how}')
        print(f'RESULT: OK {len(glob.glob(a.out + "/*.mp3"))}개 남은 크레딧 {credits(t)}')
    finally:
        if opened:
            c.close_tab(t)


if __name__ == '__main__':
    main()
