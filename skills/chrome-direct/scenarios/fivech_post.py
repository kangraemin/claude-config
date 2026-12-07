#!/usr/bin/env python3
"""fivech_post.py --board https://eagle.5ch.io/livejupiter/ --title T --body-file b.txt [--key 1234567890] [--retry 6 --every 600] [--submit]

5ch에 새 스레드(--key 없으면) 또는 답글(--key 스레드 번호)을 UPLIFT 로그인 상태의 실제 Chrome(Profile 1)으로 쓴다.
- 한국 IP는 UPLIFT(浪人) 없이는 못 쓴다. 계정: ~/.claude/.env UPLIFT_5CH_EMAIL / UPLIFT_5CH_PASSWORD (12/07 Apple Pay 결제, 메일은 iCloud 스팸함).
- 순서: uplift.5ch.io 로그인(이미 됐으면 건너뜀) → 게시판 폼 채움 → 確認 화면 → 承諾 submit.
- 함정(12/07):
  - 폼의 submit 버튼 name이 'submit'이라 f.submit()이 막힌다. HTMLFormElement.prototype.submit.call(f)로 보낸다.
  - 크롬 번역이 켜져 있으면 submit value가 번역돼 바뀐다. 첫 폼은 '新規スレッド作成'으로 되돌려 보낸다.
  - 'スレッド立てすぎです'(같은 IP·AS 묶음에서 이미 세움)는 기다리면 풀린다 → --retry/--every.
- 이미 같은 제목 스레드가 subject.txt에 있으면 SKIP_EXISTS.
마지막 줄: RESULT: POSTED <url> | SKIP_EXISTS <url> | TATESUGI | ERROR <msg> | DRY
"""
import argparse, os, re, sys, time, urllib.request

sys.path.insert(0, os.path.expanduser("~/.config/claude-accounts/personal/skills/chrome-direct"))
import chromectl as c  # noqa: E402


def find_thread(board, title):
    req = urllib.request.Request(board + "subject.txt", headers={"User-Agent": "Mozilla/5.0"})
    s = urllib.request.urlopen(req, timeout=20).read().decode("cp932", "ignore")
    for line in s.splitlines():
        if title in line:
            key = line.split(".dat")[0]
            host = board.split("/")[2]
            bbs = board.rstrip("/").split("/")[-1]
            return f"https://{host}/test/read.cgi/{bbs}/{key}/"
    return None


def login(t):
    c.goto(t, "https://uplift.5ch.io/dashboard")
    time.sleep(4)
    if "dashboard" in (c.js_json(t, "return location.href") or ""):
        return True
    c.goto(t, "https://uplift.5ch.io/login")
    time.sleep(4)
    c.fill(t, "#user_login", c.secret("UPLIFT_5CH_EMAIL"))
    c.fill(t, "#user_pass", c.secret("UPLIFT_5CH_PASSWORD"))
    c.run_js(t, "document.querySelector('#user_pass').form.submit();1")
    time.sleep(5)
    return "dashboard" in (c.js_json(t, "return location.href") or "")


def attempt(t, a, body):
    url = a.board if not a.key else a.board.replace(a.board.split("/")[-2] + "/", "") + f"test/read.cgi/{a.board.rstrip('/').split('/')[-1]}/{a.key}/"
    c.goto(t, url)
    time.sleep(5)
    fill = f"""(() => {{ const f = [...document.forms].find(f => f.action.includes('bbs.cgi'));
  if (!f) return 'noform';
  const sj = f.querySelector('[name=subject]'); if (sj) sj.value = {c.q(a.title or '')};
  f.querySelector('[name=MESSAGE]').value = {c.q(body)};
  const s = f.querySelector('[name=submit]'); if (s) s.value = {c.q('書き込む' if a.key else '新規スレッド作成')};
  setTimeout(() => HTMLFormElement.prototype.submit.call(f), 10); return 'ok'; }})()"""
    r = c.run_js(t, fill)
    if r != "ok":
        return "ERROR " + str(r)
    time.sleep(7)
    for _ in range(2):  # 確認 화면(쿠키 확인)이면 승낙
        txt = c.js_json(t, "return document.title + ' ' + document.body.innerText.slice(0, 400)") or ""
        if "feature" in (c.js_json(t, "return [...document.querySelectorAll('input')].map(i=>i.name).join(',')") or "") and "ERROR" not in txt:
            c.run_js(t, "(()=>{const f=[...document.forms].find(f=>f.action.includes('bbs.cgi'));setTimeout(()=>HTMLFormElement.prototype.submit.call(f),10);return 1})()")
            time.sleep(7)
    txt = c.js_json(t, "return document.title + ' ' + document.body.innerText.slice(0, 300)") or ""
    if "立てすぎ" in txt or "너무 많" in txt:
        return "TATESUGI"
    if "ERROR" in txt:
        return "ERROR " + re.sub(r"\s+", " ", txt)[:150]
    return "MAYBE " + re.sub(r"\s+", " ", txt)[:100]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", required=True)
    ap.add_argument("--title")
    ap.add_argument("--key")
    ap.add_argument("--body-file", required=True)
    ap.add_argument("--retry", type=int, default=1)
    ap.add_argument("--every", type=int, default=600)
    ap.add_argument("--submit", action="store_true")
    a = ap.parse_args()
    body = open(a.body_file, encoding="utf-8").read().rstrip()
    if not a.key:
        u = find_thread(a.board, a.title)
        if u:
            print("RESULT: SKIP_EXISTS", u)
            return
    if not a.submit:
        print("title:", a.title, "\n" + body)
        print("RESULT: DRY")
        return
    t = c.new_tab("https://uplift.5ch.io/login", profile="Profile 1")
    try:
        if not login(t):
            print("RESULT: ERROR uplift login")
            return
        for i in range(a.retry):
            r = attempt(t, a, body)
            print(time.strftime("%H:%M"), "try", i + 1, r, flush=True)
            if not a.key:
                time.sleep(5)
                u = find_thread(a.board, a.title)
                if u:
                    print("RESULT: POSTED", u)
                    return
            elif r.startswith("MAYBE"):
                print("RESULT: POSTED", a.key)
                return
            if r != "TATESUGI" or i == a.retry - 1:
                print("RESULT:", r.split(" ")[0] if r == "TATESUGI" else r)
                return
            time.sleep(a.every)
    finally:
        c.close_tab(t)


if __name__ == "__main__":
    main()
