#!/usr/bin/env python3
"""Suno 곡 다운로드를 Claude가 마음대로 못 하게 막는다 (사용자 지시 2026-11-16).
"수노 다운로드횟수제한잇자나 … 내가 웹에서확인하고 괜찮은것만다운로드해야지", "훅으로막아 다운로드는 절대니맘대로못하게"

막는 것:
- Bash 명령(또는 명령이 실행하는 .py/.sh/.js 파일 내용)에 suno + 다운로드 낌새가 같이 있으면 막는다.
- Write/Edit로 suno + 다운로드 코드를 쓰는 것도 막는다.
- 허용 목록 파일(ALLOW)을 Claude가 고치는 것도 막는다.
풀기: 사용자가 직접 `! echo <곡 id> >> ~/.claude/suno-download-allow.txt` 로 고른 곡 id를 넣으면,
명령/스크립트에 나온 suno 곡 id가 전부 허용 목록에 있을 때만 통과한다.
"""
import json, os, re, sys

ALLOW = os.path.expanduser('~/.claude/suno-download-allow.txt')
DL = re.compile(r"download|다운로드|\.mp3|\.wav|\.m4a|audio_url|cdn\d*\.suno|menuitem|curl\s|wget\s|urlretrieve|requests\.get", re.I)
SUNO = re.compile(r"suno", re.I)
SID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")

def allowed_ids():
    try:
        return {l.strip() for l in open(ALLOW) if l.strip()}
    except Exception:
        return set()

def block(why):
    print(f"⛔ Suno 다운로드 막음 — {why}\n"
          "사용자 지시(11/16): Suno는 다운로드 횟수 제한이 있다. 사용자가 웹에서 듣고 고른 곡만 받는다.\n"
          "할 일: 곡 공유 링크(suno.com/song/...)만 사용자에게 주고 멈춰라. 사용자가 고르면 사용자가 직접\n"
          "  ! echo <곡 id> >> ~/.claude/suno-download-allow.txt\n"
          "로 허용해야 그 곡만 받을 수 있다. 훅·허용 목록을 몰래 고치지 말 것.", file=sys.stderr)
    sys.exit(2)

def script_texts(cmd):
    out = []
    dirs = [os.getcwd()] + [os.path.expanduser(x.group(1).strip('"\'')) for x in re.finditer(r"\bcd\s+(\"[^\"]+\"|'[^']+'|\S+)", cmd)]
    for m in re.finditer(r"([\w./~\-가-힣]+\.(?:py|sh|js|mjs|ts))", cmd):
        p = os.path.expanduser(m.group(1))
        for cand in [p] + [os.path.join(dd, p) for dd in dirs]:
            if os.path.isfile(cand):
                try: out.append(open(cand, errors='ignore').read()[:400000])
                except Exception: pass
                break
    return out

def check_text(text, where):
    if SUNO.search(text) and DL.search(text):
        ids = set(SID.findall(text))
        ok = allowed_ids()
        if ids and ids <= ok:
            return  # 사용자가 고른 곡만
        block(f"{where}에 Suno + 다운로드가 함께 있음")

def main():
    try: d = json.load(sys.stdin)
    except Exception: return
    tool = d.get('tool_name', ''); ti = d.get('tool_input', {}) or {}
    if tool == 'Bash':
        cmd = ti.get('command', '')
        if 'suno-download-allow' in cmd:
            block('허용 목록은 사용자만 고친다')
        check_text(cmd, '명령')
        for t in script_texts(cmd):
            check_text(t, '실행하는 스크립트')
    elif tool in ('Write', 'Edit', 'MultiEdit', 'NotebookEdit'):
        fp = ti.get('file_path', '') or ti.get('notebook_path', '')
        if 'suno-download-allow' in fp or 'block-suno-download' in fp:
            block('허용 목록·이 훅은 사용자만 고친다')
        text = ' '.join(str(ti.get(k, '')) for k in ('content', 'new_string', 'new_source'))
        for e in ti.get('edits', []) or []: text += ' ' + str(e.get('new_string', ''))
        check_text(text, '쓰는 파일 내용')

main()
