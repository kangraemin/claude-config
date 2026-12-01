#!/usr/bin/env python3
"""Reddit 서브레딧에 글 쓰기 (old.reddit.com/r/<sub>/submit, 실제 Chrome).

사용법:
  python3 reddit_post.py <sub> <제목.txt> <본문.txt> [--profile "Profile 5"] [--user oguriworks] [--flair "<플레어 글자>"] [--submit]

- 본문이 있는 text(self) 글만 쓴다. 링크는 본문 안에 넣는다.
- 기본은 dry-run: 칸만 채우고 캡처까지(--submit일 때만 submit 클릭).
- 멱등: 그 서브에 최근 30일 안에 같은 제목으로 내가 쓴 글이 있으면 SKIP_EXISTS.
- old.reddit 글쓰기 폼은 평범한 textarea(title, text) + submit 버튼이라 JS로 채운다(새 reddit은 contenteditable라 안 먹음, reddit_comment.py와 같은 이유).
- 보안문자(captcha)·카르마 부족·플레어 필수면 화면 오류 글을 그대로 내고 멈춘다.
마지막 줄: RESULT: OK <글 링크> | DRY_RUN <캡처> | SKIP_EXISTS <링크> | BLOCKED <이유> | FAIL <이유>
"""
import argparse, json, os, sys, time
sys.path.insert(0, os.path.expanduser('~/.config/claude-accounts/personal/skills/chrome-direct'))
import chromectl as c

ap = argparse.ArgumentParser()
ap.add_argument('sub')
ap.add_argument('titlefile')
ap.add_argument('textfile')
ap.add_argument('--profile', default='Profile 5')
ap.add_argument('--user', default='oguriworks')
ap.add_argument('--flair', default='')
ap.add_argument('--submit', action='store_true')
ap.add_argument('--shot', default='/tmp/reddit_post.png')
a = ap.parse_args()
title = open(a.titlefile).read().strip()
body = open(a.textfile).read().strip()
SV = ("function sv(el,v){const P=el.tagName=='TEXTAREA'?HTMLTextAreaElement.prototype:HTMLInputElement.prototype;"
      "Object.getOwnPropertyDescriptor(P,'value').set.call(el,v);['input','change','keyup'].forEach(k=>el.dispatchEvent(new Event(k,{bubbles:true})))};")


def mine(t):
    c.goto(t, f'https://old.reddit.com/user/{a.user}/submitted/'); time.sleep(5)
    return c.js_json(t, "const T=%s;const x=[...document.querySelectorAll('.thing.link')].find(e=>{const s=e.querySelector('a.title');return s&&s.textContent.trim()==T});"
                        "return x?x.querySelector('a.comments').href:''" % json.dumps(title))


def run(t):
    c.goto(t, 'https://old.reddit.com/'); time.sleep(4)
    who = c.js_json(t, "const u=document.querySelector('#header .user a');return u&&u.textContent")
    if not who or who.lower() != a.user.lower():
        return f'BLOCKED 로그인 계정 {who!r}'
    ex = mine(t)
    if ex:
        return 'SKIP_EXISTS ' + ex.replace('old.reddit.com', 'www.reddit.com')
    c.goto(t, f'https://old.reddit.com/r/{a.sub}/submit?selftext=true'); time.sleep(6)
    ok = c.js_json(t, SV + "const ti=document.querySelector('textarea[name=title]');const tx=document.querySelector('textarea[name=text]');"
                          "if(!ti||!tx)return 'noform: '+document.body.innerText.slice(0,200);sv(ti,%s);sv(tx,%s);return 'ok'" % (json.dumps(title), json.dumps(body)))
    if ok != 'ok':
        return 'BLOCKED ' + ok.replace('\n', ' ')
    if a.flair:
        print('flair', c.js_json(t, "const b=document.querySelector('.flairselector-button, button.flairselect-btn, #flair-btn');if(!b)return 'nobtn';b.click();return 'opened'"))
        time.sleep(3)
        print('flair pick', c.js_json(t, "const T=%s;const li=[...document.querySelectorAll('.flairselector li, .flairoptionpane li')].find(x=>x.textContent.trim()==T);if(!li)return 'none: '+[...document.querySelectorAll('.flairselector li')].map(x=>x.textContent.trim()).join('|');li.click();"
                                         "const s=document.querySelector('.flairselector button[type=submit], .flairselector .flairselection button');if(s)s.click();return 'ok'" % json.dumps(a.flair)))
        time.sleep(2)
    cap = c.js_json(t, "return !!document.querySelector('.g-recaptcha, iframe[src*=recaptcha], #captcha')")
    if not a.submit:
        c.shot(t, a.shot)
        return f'DRY_RUN {a.shot} captcha={cap}'
    c.js_json(t, "const b=document.querySelector('#newlink button[name=submit], button[name=submit].btn');b.click();return 1")
    for _ in range(15):
        time.sleep(2)
        r = c.js_json(t, "const e=[...document.querySelectorAll('.error, .status')].filter(x=>x.offsetParent&&x.textContent.trim()).map(x=>x.textContent.trim()).join(' | ');"
                         "return {u:location.href,err:e}")
        if '/comments/' in r['u']:
            return 'OK ' + r['u'].replace('old.reddit.com', 'www.reddit.com')
        if r['err'] and 'submitting' not in r['err']:
            last = r['err']
    c.shot(t, a.shot)
    return f"FAIL {locals().get('last', '이동 안 됨')[:200]} {a.shot}"


t = c.new_tab('https://old.reddit.com/', profile=a.profile)
res = 'FAIL'
try:
    res = run(t)
except Exception as e:
    res = f'FAIL {e}'
finally:
    if not res.startswith(('DRY_RUN', 'FAIL', 'BLOCKED')):
        c.close_tab(t)
print('RESULT:', res)
