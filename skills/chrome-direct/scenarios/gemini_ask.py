#!/usr/bin/env python3
"""gemini_ask.py --prompt-file p.txt [--image a.jpg ...] [--profile "Profile 1"] [--out answer.md] [--timeout 300]

Gemini 웹(gemini.google.com/app)에 로그인된 Chrome 프로필로 새 대화를 열고,
그림을 붙여넣기(paste 이벤트)로 첨부한 뒤 프롬프트를 넣어 보내고, 답이 끝날 때까지 기다려 답 글을 저장한다.

사전 조건: 그 프로필이 구글에 로그인돼 있어야 한다(아니면 google_relogin을 시도).
왜 화면 조작인가: 사용자의 Gemini 앱(구독) 답을 그대로 받기 위해서다. API 키 호출과 결과가 다르다.
마지막 줄: RESULT: OK <글자 수> | NO_EDITOR | NO_ANSWER | ATTACH_FAIL
"""
import argparse, base64, mimetypes, os, sys, time

sys.path.insert(0, os.path.expanduser("~/.config/claude-accounts/personal/skills/chrome-direct"))
import chromectl as c  # noqa: E402

EDITOR = "rich-textarea .ql-editor, div.ql-editor[contenteditable=true]"


def paste_image(t, path):
    mime = mimetypes.guess_type(path)[0] or "image/jpeg"
    b64 = base64.b64encode(open(path, "rb").read()).decode()
    c.run_js(t, "window.__gi=[];1")
    for i in range(0, len(b64), 300000):
        c.run_js(t, f"window.__gi.push({c.q(b64[i:i+300000])});1", 60)
    return c.run_js(t, f"""(() => {{ const s = atob(window.__gi.join('')); window.__gi = null;
  const u = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) u[i] = s.charCodeAt(i);
  const ed = document.querySelector({c.q(EDITOR)}); if (!ed) return 'noeditor';
  ed.focus(); const dt = new DataTransfer();
  dt.items.add(new File([u], {c.q(os.path.basename(path))}, {{type: {c.q(mime)}}}));
  ed.dispatchEvent(new ClipboardEvent('paste', {{clipboardData: dt, bubbles: true, cancelable: true}}));
  return 'ok ' + u.length; }})()""", 120)


def type_prompt(t, text):
    return c.run_js(t, f"""(() => {{ const ed = document.querySelector({c.q(EDITOR)}); ed.focus();
  const dt = new DataTransfer(); dt.setData('text/plain', {c.q(text)});
  ed.dispatchEvent(new ClipboardEvent('paste', {{clipboardData: dt, bubbles: true, cancelable: true}}));
  return String(ed.innerText.length); }})()""")


def count_attached(t):
    return c.js_json(t, "return document.querySelectorAll('uploader-file-preview, .file-preview-container img, [data-test-id*=file-preview], .attachment-preview-wrapper img').length")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prompt-file", required=True)
    ap.add_argument("--image", action="append", default=[])
    ap.add_argument("--profile", default="Profile 1")
    ap.add_argument("--out")
    ap.add_argument("--timeout", type=int, default=300)
    ap.add_argument("--keep-tab", action="store_true")
    a = ap.parse_args()
    prompt = open(a.prompt_file, encoding="utf-8").read().strip()

    t = c.new_tab("https://gemini.google.com/app", profile=a.profile)
    try:
        ok = False
        for _ in range(30):
            time.sleep(1)
            try:
                if c.js_json(t, f"return !!document.querySelector({c.q(EDITOR)})"):
                    ok = True
                    break
            except Exception:
                pass
        if not ok:
            if "accounts.google.com" in (c.js_json(t, "return location.href") or ""):
                c.google_relogin(t)
                c.goto(t, "https://gemini.google.com/app")
                time.sleep(5)
                ok = bool(c.js_json(t, f"return !!document.querySelector({c.q(EDITOR)})"))
        if not ok:
            print("RESULT: NO_EDITOR")
            return
        for i, p in enumerate(a.image):
            r = paste_image(t, p)
            print("paste", os.path.basename(p), r)
            time.sleep(3)
            if i == 0:  # 처음 그림을 올리면 '이미지 및 파일에서 콘텐츠 생성' 동의 창이 뜨고, 누르기 전엔 첨부가 안 된다(12/05)
                agreed = c.js_json(t, """const b = [...document.querySelectorAll('button')].find(b => ['동의','Agree'].includes(b.innerText.trim()));
  if (!b) return false; b.click(); return true""")
                if agreed:
                    print("consent clicked; re-paste")
                    time.sleep(2)
                    if not count_attached(t):
                        paste_image(t, p)
                        time.sleep(3)
        if a.image:
            for _ in range(60):  # 업로드 끝날 때까지
                time.sleep(1)
                busy = c.js_json(t, "return !!document.querySelector('mat-progress-spinner, .loading-indicator, [aria-busy=true] uploader-file-preview')")
                if not busy:
                    break
            n = count_attached(t)
            print("attached", n)
            if not n:
                print("RESULT: ATTACH_FAIL")
                return
        # 글 넣기: Gemini는 Trusted Types라 innerHTML 대입이 막힌다(12/05). text/plain paste 이벤트로 넣는다.
        r = type_prompt(t, prompt)
        print("typed", r)
        time.sleep(1.5)
        before = c.js_json(t, "return document.querySelectorAll('model-response').length") or 0
        sent = c.js_json(t, """const b = [...document.querySelectorAll('button')].find(b => /send|보내기|전송/i.test((b.getAttribute('aria-label')||'') + b.className) && !b.disabled);
  if (!b) return false; b.click(); return true""")
        print("sent", sent)
        if not sent:
            print("RESULT: NO_SEND")
            return
        end = time.time() + a.timeout
        last, stable = "", 0
        while time.time() < end:
            time.sleep(4)
            st = c.js_json(t, f"""const rs = document.querySelectorAll('model-response');
  const busy = !!document.querySelector('button[aria-label*="Stop"], button[aria-label*="중지"], .stop-icon');
  return {{n: rs.length, busy, text: rs.length > {before} ? rs[rs.length-1].innerText : ''}}""") or {}
            txt = st.get("text", "")
            if txt and not st.get("busy") and txt == last:
                stable += 1
                if stable >= 2:
                    break
            else:
                stable = 0
            last = txt
        if not last:
            print("RESULT: NO_ANSWER")
            return
        if a.out:
            open(a.out, "w", encoding="utf-8").write(last)
        print(last)
        print(f"RESULT: OK {len(last)}")
    finally:
        if not a.keep_tab:
            with __import__("contextlib").suppress(Exception):
                c.close_tab(t)


if __name__ == "__main__":
    main()
