#!/usr/bin/env python3
"""빌드 폴더를 웹 업로드 영역(react-dropzone)에 '폴더째 끌어다 놓기'처럼 넣는다. zip을 안 받는 포털용(CrazyGames 'Archive files are not supported').

사용: python3 portal_folder_drop.py <빌드폴더> --match id:<tab> [--root crazygames] [--zone '선택자'] [--chunk 2000000]
  - 파일을 하나로 이어 base64 조각(기본 2MB)으로 탭에 보낸 뒤, 파일마다 File을 만들고 path='/<root>/<상대경로>'를 붙여
    가짜 drop 이벤트(dataTransfer.files·items)를 업로드 영역에 쏜다. react-dropzone(file-selector)은 미리 붙은 path를 그대로 쓴다.
  - 왜 이렇게: http://127.0.0.1 로 fetch 하면 Chrome '로컬 네트워크 접근' 허락 창에서 멈춘다(11/7). input.files는 webkitRelativePath를 못 붙인다.
마지막 줄: RESULT: OK <파일 수> <바이트> / FAIL <이유>
2026-11-07 CrazyGames 개발자 포털 제출 1단계에서 사용(Survive by Luck, 341개 38.5MB).
"""
import argparse, base64, json, os, sys
sys.path.insert(0, os.path.expanduser('~/.claude/skills/chrome-direct'))
from chromectl import run_js  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument('dir'); ap.add_argument('--match', required=True)
ap.add_argument('--root', default=None, help='끌어다 놓은 폴더 이름(기본: 폴더 이름)')
ap.add_argument('--zone', default='', help="drop을 받을 요소 선택자(기본: 'Drag & drop' 글자가 든 가장 안쪽 요소)")
ap.add_argument('--chunk', type=int, default=2_000_000)
ap.add_argument('--input', type=int, default=-1, help='drop 대신 n번째 input[type=file](폴더 선택 칸)에 webkitRelativePath 붙은 파일을 넣고 change(CrazyGames는 이것만 먹음)')
ap.add_argument('--flat', action='store_true', help='폴더 항목 대신 파일 목록(path 붙음)으로 놓는다(react-dropzone용)')
a = ap.parse_args()
root = os.path.abspath(a.dir); name = os.path.basename(root) if a.root is None else a.root  # --root '' 이면 경로 앞에 폴더 이름을 안 붙인다
files = sorted(os.path.relpath(os.path.join(d, f), root) for d, _, n in os.walk(root) for f in n if not f.startswith('.'))
blob = bytearray(); man = []
for f in files:
    b = open(os.path.join(root, f), 'rb').read(); man.append([f, len(blob), len(b)]); blob += b
b64 = base64.b64encode(bytes(blob)).decode()
run_js(a.match, 'window.__pd=[];1')
for i in range(0, len(b64), a.chunk):
    run_js(a.match, f'window.__pd.push({json.dumps(b64[i:i + a.chunk])});1', 120)
MIME = {'.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.png': 'image/png', '.mp3': 'audio/mpeg', '.css': 'text/css', '.woff2': 'font/woff2', '.webp': 'image/webp', '.bin': 'application/octet-stream', '.svg': 'image/svg+xml'}
js = """(() => { const s = atob(window.__pd.join('')); window.__pd = null; const u = new Uint8Array(s.length);
for (let i = 0; i < s.length; i++) u[i] = s.charCodeAt(i);
const man = %s, mime = %s, root = %s;
const fs = man.map(([p, o, n]) => { const ext = p.slice(p.lastIndexOf('.')); const f = new File([u.subarray(o, o + n)], p.split('/').pop(), { type: mime[ext] || 'application/octet-stream' });
  Object.defineProperty(f, 'path', { value: '/' + root + '/' + p }); Object.defineProperty(f, 'webkitRelativePath', { value: root + '/' + p }); return f; });
// 폴더째 놓은 것처럼: 가짜 FileSystemEntry 나무(webkitGetAsEntry로 폴더를 훑는 업로더용)
const mkDir = (nm, full) => ({ isFile: false, isDirectory: true, name: nm, fullPath: full, kids: new Map(),
  createReader() { let done = false; const k = [...this.kids.values()]; return { readEntries: (ok) => { setTimeout(() => { if (done) ok([]); else { done = true; ok(k); } }, 0); } }; } });
const top = mkDir(root, '/' + root);
fs.forEach((f, i) => { const parts = man[i][0].split('/'); let d = top;
  parts.slice(0, -1).forEach(pp => { if (!d.kids.has(pp)) d.kids.set(pp, mkDir(pp, d.fullPath + '/' + pp)); d = d.kids.get(pp); });
  d.kids.set(f.name, { isFile: true, isDirectory: false, name: f.name, fullPath: d.fullPath + '/' + f.name, file: (ok) => setTimeout(() => ok(f), 0) }); });
const items = [{ kind: 'file', type: '', getAsFile: () => null, webkitGetAsEntry: () => top, getAsEntry: () => top }];
window.__pdItems = fs.map(f => ({ kind: 'file', type: f.type, getAsFile: () => f, webkitGetAsEntry: () => null }));
const dt = { files: %s ? fs : [], items: %s ? window.__pdItems : items, types: ['Files'], dropEffect: 'copy', effectAllowed: 'all', getData: () => '', setData() {}, clearData() {} };
if (%s >= 0) {
  // 11/7: chromectl JS는 격리된 세계에서 돈다. 여기서 File에 붙인 webkitRelativePath·input.files 바꿔치기는 페이지(React)에 안 보인다(포털이 폴더를 납작하게 올림).
  // 그래서 바이트는 blob URL로 넘기고, File 만들기·change 쏘기는 페이지 세계에 <script>를 넣어 한다. 결과는 data-pd 속성으로 돌려받는다
  const url = URL.createObjectURL(new Blob([u])); const idx = %s;
  const code = `(async () => { const de = document.documentElement; try { const buf = new Uint8Array(await (await fetch(${JSON.stringify(url)})).arrayBuffer());
    const man = ${JSON.stringify(man)}, mime = ${JSON.stringify(mime)}, root = ${JSON.stringify(root)};
    const fs = man.map(([p, o, n]) => { const ext = p.slice(p.lastIndexOf('.')); const f = new File([buf.subarray(o, o + n)], p.split('/').pop(), { type: mime[ext] || 'application/octet-stream' });
      const rp = root ? root + '/' + p : p; Object.defineProperty(f, 'webkitRelativePath', { value: rp }); Object.defineProperty(f, 'path', { value: rp }); return f; });
    const inp = document.querySelectorAll('input[type=file]')[${idx}]; if (!inp) { de.dataset.pd = 'FAIL noinput'; return; }
    Object.defineProperty(inp, 'files', { get: () => fs, configurable: true });
    inp.dispatchEvent(new Event('change', { bubbles: true })); setTimeout(() => delete inp.files, 3000);
    de.dataset.pd = 'OK ' + fs.length + ' ' + buf.length + ' input ' + fs[0].webkitRelativePath; } catch (e) { de.dataset.pd = 'FAIL ' + e.message; } })()`;
  document.documentElement.dataset.pd = ''; const sc = document.createElement('script'); sc.textContent = code; document.head.appendChild(sc); sc.remove();
  return 'SENT'; }
let z = %s ? document.querySelector(%s) : null;
if (!z) { const c = [...document.querySelectorAll('div')].filter(d => /Drag & drop/.test(d.innerText)); z = c[c.length - 1]; while (z && !z.getAttribute('tabindex') && z.parentElement && /Drag & drop/.test(z.parentElement.innerText) && z.parentElement.tagName === 'DIV' && !z.querySelector('input[type=file]')) z = z.parentElement; }
if (!z) return 'FAIL nozone';
for (const t of ['dragenter', 'dragover', 'drop']) { const e = new Event(t, { bubbles: true, cancelable: true }); Object.defineProperty(e, 'dataTransfer', { value: dt }); z.dispatchEvent(e); }
return 'OK ' + fs.length + ' ' + u.length; })()""" % (json.dumps(man), json.dumps(MIME), json.dumps(name), json.dumps(a.flat), json.dumps(a.flat), a.input, a.input, json.dumps(a.zone), json.dumps(a.zone))
r = run_js(a.match, js, 180)
if a.input >= 0:  # 페이지 세계 스크립트가 끝나길 기다린다
    import time
    for _ in range(60):
        time.sleep(2); r = run_js(a.match, 'document.documentElement.dataset.pd || "WAIT"')
        if r != 'WAIT': break
print('RESULT:', r)
sys.exit(0 if str(r).startswith('OK') else 1)
