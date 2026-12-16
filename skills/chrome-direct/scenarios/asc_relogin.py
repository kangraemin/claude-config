#!/usr/bin/env python3
"""Usage: asc_relogin.py [--url https://appstoreconnect.apple.com/apps]
App Store Connect가 로그아웃(…/login?…authResult=FAILED)이면 패스키로 다시 로그인한다. 사람 손 불필요.
하는 일: 탭 열기 → 이미 로그인이면 OK → 빈 곳 클릭(저장 비밀번호 자동완성 목록 닫기) → '패스키로 로그인' 실제 클릭
        → macOS 패스키 시트(창 가운데 뜸) '계속'을 실제 클릭 → 주소가 /login을 벗어났는지 확인.
왜 화면 조작인가: 로그인 폼은 idmsa cross-origin iframe이라 JS로 못 누르고, 패스키 시트는 DOM 밖이다.
Gotcha(2026-12-07 Drape 검증):
- 이메일칸 자동완성 목록이 '패스키로 로그인' 버튼을 덮는다 → 먼저 빈 곳을 클릭한다. 안 닫으면 '비밀번호 및 패스키 관리' 탭이 열린다.
- 버튼 위치는 창 기준 (가로 0.561, 세로 0.6695). 시트 '계속'은 창 중심에서 (+197, +117)pt(구글 패스키 시트와 같음).
- 저장 비밀번호 자동입력은 쓰지 않는다(틀린 값일 수 있음). 키체인 암호는 절대 입력하지 않는다.
RESULT: ALREADY | OK | FAIL <주소>
"""
import argparse, os, subprocess, sys, time
sys.path.insert(0, os.path.expanduser('~/.config/claude-accounts/personal/skills/chrome-direct'))
import chromectl as c

ap = argparse.ArgumentParser(); ap.add_argument('--url', default='https://appstoreconnect.apple.com/apps')
a = ap.parse_args()
href = lambda t: c.js_json(t, 'return location.href') or ''
t = c.new_tab(a.url, profile='Profile 1')
try:
    time.sleep(12)
    if '/login' not in href(t):
        print('RESULT: ALREADY'); sys.exit(0)
    # 창만 올리면 다른 세션이 보던 탭이 앞에 남아 클릭이 그 탭에 들어간다(2026-12-16) → 내 탭을 활성 탭으로.
    tref, win = c.ref(t); c.jxa(f"const W = {win}, id = {tref}.id(); W.activeTabIndex = W.tabs.id().indexOf(id) + 1; W.index = 1; C.activate()"); time.sleep(0.5)
    # 앱 충돌 알림창이 떠 있으면 패스키 시트의 '계속'이 안 눌린다(2026-12-16)
    subprocess.run(['killall', 'UserNotificationCenter'], capture_output=True); time.sleep(1)
    x1, y1, x2, y2 = c.window_bounds(); W, H = x2 - x1, y2 - y1
    for _ in range(2):
        subprocess.run([*c.CLI, f"c:{x1 + int(W * 0.2)},{y1 + int(H * 0.5)}"]); time.sleep(1)
        subprocess.run([*c.CLI, f"c:{x1 + int(W * 0.561)},{y1 + int(H * 0.6695)}"]); time.sleep(4)
        subprocess.run([*c.CLI, f"c:{(x1 + x2) // 2 + 197},{(y1 + y2) // 2 + 117}"]); time.sleep(15)
        if '/login' not in href(t):
            print('RESULT: OK'); sys.exit(0)
    print('RESULT: FAIL', href(t))
finally:
    c.close_tab(t)
