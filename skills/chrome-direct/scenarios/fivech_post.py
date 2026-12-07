#!/usr/bin/env python3
"""fivech_post.py --board https://eagle.5ch.io/livejupiter/ --title T --body-file b.txt [--key 1234567890] [--retry 6 --every 600] [--submit]

5ch에 새 스레드(--key 없으면) 또는 답글(--key 스레드 번호)을 UPLIFT 로그인 상태의 실제 Chrome(Profile 1)으로 쓴다.
- 한국 IP는 UPLIFT(浪人) 없이는 못 쓴다. 계정: ~/.claude/.env UPLIFT_5CH_EMAIL / UPLIFT_5CH_PASSWORD (12/07 Apple Pay 결제, 메일은 iCloud 스팸함).
- 순서: uplift.5ch.io 로그인(이미 됐으면 건너뜀) → 게시판 폼 채움 → 確認 화면 → 承諾 submit.
- 함정(12/07):
  - 크롬 번역이 켜진 프로필에선 확인 화면의 submit 값이 한국어로 바뀌어 거짓 '스레드가 너무 많습니다' 오류가 난다.
    그래서 폼을 누르지 않고 페이지 안 fetch로 cp932 인코딩 POST를 직접 보낸다(응답도 shift_jis로 읽어 원문 판정).
  - 진짜 'スレッド立てすぎ'(같은 IP·AS 묶음)는 기다리면 풀린다 → --retry/--every.
- 이미 같은 제목 스레드가 subject.txt에 있으면 SKIP_EXISTS.
마지막 줄: RESULT: POSTED <url> | SKIP_EXISTS <url> | TATESUGI | ERROR <msg> | DRY
"""
import argparse, os, re, sys, time, urllib.parse, urllib.request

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


def fetchw(t, js):
    c.run_js(t, "window.__r=null;(function(){" + js + ".then(x=>window.__r=x,e=>window.__r='ERR '+e)})();1")
    for _ in range(40):
        time.sleep(1)
        r = c.js_json(t, "return window.__r")
        if r:
            return r
    return "TIMEOUT"


def post(t, path, data):
    body = "&".join(k + "=" + urllib.parse.quote(v.encode("cp932")) for k, v in data.items())
    html = fetchw(t, f"fetch({c.q(path)},{{method:'POST',credentials:'include',headers:{{'Content-Type':'application/x-www-form-urlencoded'}},body:{c.q(body)}}}).then(r=>r.arrayBuffer()).then(b=>new TextDecoder('shift_jis').decode(b))")
    return html, re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"<script.*?</script>", "", html, flags=re.S)))


def attempt(t, a, body):
    # 폼 submit 대신 fetch로 cp932 POST: 크롬 번역이 submit 값을 바꿔 거짓 'スレッド立てすぎ' 오류가 났다(12/07)
    bbs = a.board.rstrip("/").split("/")[-1]
    c.goto(t, a.board if not a.key else a.board.rsplit(bbs, 1)[0] + f"test/read.cgi/{bbs}/{a.key}/")
    time.sleep(5)
    f = c.js_json(t, "const f=[...document.forms].find(f=>f.action.includes('bbs.cgi'));if(!f)return null;const g=n=>(f.querySelector('[name='+n+']')||{}).value||'';return {time:g('time'),cert:g('cert'),site:g('site')}")
    if not f:
        return "ERROR noform"
    data = {"FROM": "", "mail": "", "MESSAGE": body, "bbs": bbs, "time": f["time"], "cert": f["cert"], "site": f["site"]}
    if a.key:
        data.update(key=a.key, submit="書き込む")
    else:
        data.update(subject=a.title, submit="新規スレッド作成")
    html, txt = post(t, "/test/bbs.cgi", data)
    m = dict(re.findall(r'name="?(\w+)"? value="([^"]*)"', html))
    if "feature" in m:  # 書き込み確認(쿠키) 화면 → 승낙
        for k in ("feature", "time", "sid", "cert"):
            if k in m:
                data[k] = m[k]
        data["submit"] = m.get("submit", "上記全てを承諾して書き込む")
        html, txt = post(t, "/test/bbs.cgi?guid=ON", data)
    if "書きこみました" in txt:
        return "MAYBE ok"
    if "立てすぎ" in txt or "立ち杉" in txt or "立てられません" in txt:
        return "TATESUGI " + txt[:120]
    return "ERROR " + txt[:200]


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
            if not r.startswith("TATESUGI") or i == a.retry - 1:
                print("RESULT:", r.split(" ")[0] if r == "TATESUGI" else r)
                return
            time.sleep(a.every)
    finally:
        c.close_tab(t)


if __name__ == "__main__":
    main()
