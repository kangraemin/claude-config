#!/usr/bin/env python3
"""[제출 준비] 로컬 파일을 remin1994 구글 드라이브(Chrome Profile 1)에 올리고 '링크가 있는 모든 사용자·뷰어'로 공유한다.
Gmail 25MB 넘는 공모전 작품(ZIP·영상)을 메일 본문 다운로드 링크로 낼 때 쓴다(2026-11-09 김천 삼색이수 웹툰 44.8MB).

방식: drive.google.com 탭 안에서 SAPISIDHASH(로그인 쿠키) + 페이지에 박힌 API 키로 clients6.google.com Drive v3를 부른다.
  - 키 고르기: 페이지 HTML의 AIza… 키를 차례로 /drive/v3/about에 넣어 200 나오는 것(11/09엔 AIzaSyD_In…).
  - www.googleapis.com은 401, X-Origin 헤더를 넣으면 400 'Origin doesn't match Host for XD3'.
  - 파일은 base64 300KB 조각으로 탭에 밀어 넣은 뒤 resumable 업로드(8MB 조각) → permissions anyone/reader.
같은 이름 파일이 이미 있고 크기가 같으면 새로 올리지 않고 그 파일을 공유만 한다(--force-new 로 무시).
끝나면 비로그인 curl로 링크가 열리는지(로그인 화면 아님) 확인한다.

  drive_upload_share.py <파일> [--folder-name 이름] [--out result.json]
출력 RESULT: OK <fileId> <공유링크>
"""
import base64
import json
import subprocess
import sys
import time
from pathlib import Path

from _common import ACCOUNT, Blocked, emit, parser, run, tab
import chromectl as c

ap = parser(__doc__)
ap.add_argument("file")
ap.add_argument("--out")
ap.add_argument("--force-new", action="store_true")
ap.add_argument("--replace", metavar="FILE_ID", help="이 드라이브 파일의 내용을 새 판으로 바꾼다(링크 그대로, 11/28 카카오 시연 영상)")
ap.add_argument("--account", default=ACCOUNT, help="드라이브 주인 계정(김은미면 eunmikim19950109@gmail.com + --profile 'Profile 16', 11/16)")
a = ap.parse_args()
F = Path(a.file).resolve()
SIZE = F.stat().st_size

AUTH = r"""
window.__dauth = async () => {
  const sap = (document.cookie.match(/(?:^|; )SAPISID=([^;]+)/) || [])[1];
  if (!sap) throw new Error('nosapisid');
  const ts = Math.floor(Date.now() / 1000);
  const buf = await crypto.subtle.digest('SHA-1', new TextEncoder().encode(ts + ' ' + sap + ' ' + location.origin));
  const h = [...new Uint8Array(buf)].map(b => b.toString(16).padStart(2, '0')).join('');
  return {Authorization: 'SAPISIDHASH ' + ts + '_' + h, 'X-Goog-AuthUser': String(window.__du || 0)};
};
window.__dapi = async (path, opt = {}) => {
  const u = 'https://clients6.google.com' + path + (path.includes('?') ? '&' : '?') + 'key=' + window.__dkey;
  const r = await fetch(u, {...opt, credentials: 'include', headers: {...(await window.__dauth()), ...(opt.headers || {})}});
  return r;
};
"""


def async_js(tid, body, timeout=300):
    """body: async 함수 본문(문자열을 return). 결과를 window.__r에 두고 기다린다."""
    c.run_js(tid, "window.__r=null;(async()=>{" + body + "})().then(v=>window.__r={ok:v},e=>window.__r={err:String(e)});1")
    t0 = time.time()
    while time.time() - t0 < timeout:
        time.sleep(2)
        v = c.run_js(tid, "window.__r ? JSON.stringify(window.__r) : ''")
        if v:
            r = json.loads(v)
            if "err" in r:
                raise RuntimeError(r["err"])
            return r["ok"]
    raise RuntimeError("timeout")


KEYJS = r"""
  const keys = [...new Set([...document.documentElement.innerHTML.matchAll(/AIza[0-9A-Za-z_-]{35}/g)].map(m => m[0]))];
  for (const k of keys) { window.__dkey = k;
    const r = await window.__dapi('/drive/v3/about?fields=user(emailAddress)');
    if (r.ok) return JSON.stringify({key: k.slice(0, 10), user: (await r.json()).user.emailAddress}); }
  throw new Error('no working key among ' + keys.length);"""


def main():
    with tab("https://drive.google.com/drive/my-drive", a) as tid:
        time.sleep(6)
        # 첫 계정(u/0)이 회사 계정이면 드라이브가 '조직에서 액세스를 허용하지 않습니다'로 막힌다(11/28) → 계정 번호를 차례로 본다
        info = None
        for u in range(0, 5):
            if u:
                c.run_js(tid, f"location.href='https://drive.google.com/drive/u/{u}/my-drive';1"); time.sleep(7)
            here = c.run_js(tid, "location.host")
            if here != "drive.google.com":
                print(f"u/{u} 막힘: {here}"); continue
            c.run_js(tid, AUTH + f";window.__du={u};1")
            try:
                got = json.loads(async_js(tid, KEYJS, 60))
            except RuntimeError as e:
                print(f"u/{u} 키 없음: {e}"); continue
            print(f"u/{u} = {got['user']}")
            if got["user"].lower() == a.account.lower():
                info = got; break
        if info is None:
            raise Blocked(f"NO_DRIVE_ACCOUNT {a.account}")
        if info["user"].lower() != a.account.lower():
            raise Blocked(f"WRONG_ACCOUNT {info['user']}")
        name = json.dumps(F.name, ensure_ascii=False)
        fid = None
        if a.replace:
            fid = None  # 아래에서 PATCH로 내용만 바꾼다
        elif not a.force_new:
            found = json.loads(async_js(tid, f"""
              const q = encodeURIComponent("name = " + JSON.stringify({name}).replace(/"/g, "'") + " and trashed = false");
              const r = await window.__dapi('/drive/v3/files?fields=files(id,name,size)&q=' + q);
              return JSON.stringify((await r.json()).files || []);"""))
            same = [f for f in found if int(f.get("size", 0)) == SIZE]
            if same:
                fid = same[0]["id"]
                print("기존 파일 재사용", fid)
        if not fid:
            init_path = (f"/upload/drive/v3/files/{a.replace}?uploadType=resumable&fields=id" if a.replace
                         else "/upload/drive/v3/files?uploadType=resumable&fields=id")
            init_method = "PATCH" if a.replace else "POST"
            b64 = base64.b64encode(F.read_bytes()).decode()
            c.run_js(tid, "window.__cu=[];1")
            n = 0
            for i in range(0, len(b64), 300000):
                c.run_js(tid, f"window.__cu.push({json.dumps(b64[i:i+300000])});1", 60)
                n += 1
                if n % 20 == 0:
                    print(f"조각 {n}/{len(b64)//300000+1}", flush=True)
            got = c.run_js(tid, r"""(() => { const s = atob(window.__cu.join('')); window.__cu = null;
              const u = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) u[i] = s.charCodeAt(i);
              window.__blob = new Blob([u]); return String(u.length); })()""", 120)
            if int(got) != SIZE:
                raise RuntimeError(f"size mismatch {got} != {SIZE}")
            fid = async_js(tid, f"""
              const meta = {{name: {name}}};
              const r0 = await window.__dapi({json.dumps(init_path)}, {{method: {json.dumps(init_method)},
                headers: {{'Content-Type': 'application/json; charset=UTF-8', 'X-Upload-Content-Length': String(window.__blob.size)}},
                body: JSON.stringify(meta)}});
              if (!r0.ok) throw new Error('init ' + r0.status + ' ' + (await r0.text()).slice(0, 200));
              const loc = r0.headers.get('Location'); if (!loc) throw new Error('no Location header');
              const B = window.__blob, CH = 8 * 1024 * 1024; let last;
              for (let s = 0; s < B.size; s += CH) {{
                const e = Math.min(s + CH, B.size);
                last = await fetch(loc, {{method: 'PUT', credentials: 'include', headers: {{'Content-Range': 'bytes ' + s + '-' + (e - 1) + '/' + B.size}}, body: B.slice(s, e)}});
                if (!(last.status === 308 || last.ok)) throw new Error('chunk ' + s + ' ' + last.status + ' ' + (await last.text()).slice(0, 200));
              }}
              const j = await last.json(); return j.id;""", 900)
            print("업로드", fid)
        perm = async_js(tid, f"""
          const r = await window.__dapi('/drive/v3/files/{fid}/permissions?fields=id,type,role', {{method: 'POST',
            headers: {{'Content-Type': 'application/json'}}, body: JSON.stringify({{type: 'anyone', role: 'reader'}})}});
          const t = await r.text(); if (!r.ok) throw new Error('perm ' + r.status + ' ' + t.slice(0, 200)); return t;""")
        meta = json.loads(async_js(tid, f"""
          const r = await window.__dapi('/drive/v3/files/{fid}?fields=id,name,size,md5Checksum,webViewLink,owners(emailAddress)');
          return await r.text();"""))
    link = f"https://drive.google.com/file/d/{fid}/view?usp=sharing"
    # 비로그인으로 열리는지
    page = subprocess.run(["curl", "-sL", "-A", "Mozilla/5.0", link], capture_output=True, text=True, timeout=60).stdout
    public = F.name in page or F.stem in page
    import hashlib
    md5 = hashlib.md5(F.read_bytes()).hexdigest()
    res = {"file": str(F), "size": SIZE, "fileId": fid, "link": link, "drive": meta, "permission": json.loads(perm),
           "md5_local": md5, "md5_match": meta.get("md5Checksum") == md5, "public_curl_shows_name": public}
    if a.out:
        Path(a.out).write_text(json.dumps(res, ensure_ascii=False, indent=1))
    if not (res["md5_match"] and public):
        emit(res, "BLOCKED", "md5 불일치 또는 비로그인 열람 실패")
        raise Blocked("verify")
    emit(res, "OK", f"{fid} {link}")


run(main, a, f"Chrome 프로필 '{a.profile}'({a.account})에서 drive.google.com에 {F} 를 업로드하고 '링크가 있는 모든 사용자·뷰어'로 공유한 뒤 파일 링크만 출력. 같은 이름·크기 파일이 이미 있으면 새로 올리지 말고 그 파일을 공유.")
