#!/usr/bin/env python3
"""진짜 Chrome을 잠금 없이 직접 건드리는 Bash 명령을 막는다 (2026-12-01).

사용자: "공모전조사하는거랑 sns세션이 크롬 즈그맘대로 왓다갓다하는데 이럴땐 좀 나눠서쓰도록 좀 안해둿나 훅으로",
"sns세션뿐만아니라 그 스레드댓글다는거때문에 크롬난리다".
크롬 조작은 chromectl.py(또는 그걸 쓰는 chrome-direct·my-sns 스크립트)로만 한다 — chromectl이 크롬 잠금
(~/.claude/state/chrome.lock)을 잡아 한 번에 한 작업만 크롬을 쓰게 하고, 다른 작업은 먼저 온 순서대로 기다린다.
"""
import json, re, sys

d = json.load(sys.stdin)
if d.get("tool_name") != "Bash":
    sys.exit(0)
cmd = (d.get("tool_input") or {}).get("command", "")
if "chromectl" in cmd:
    sys.exit(0)
raw_osa = re.search(r"osascript", cmd) and re.search(r"Google Chrome|Application\(['\"]Chrome|\bChrome\b.*execute|tell application \"Chrome\"", cmd)
open_chrome = re.search(r"open\s+(-\w+\s+)*-a\s+['\"]?Google Chrome", cmd)
if raw_osa or open_chrome:
    print("⛔ 크롬을 잠금 없이 직접 건드리는 명령이다(12/01 \"공모전조사·sns·스레드댓글이 크롬 왓다갓다\"). "
          "python3 ~/.claude/skills/chrome-direct/chromectl.py (tabs·newtab·js·click·fill·close …)로 해라 — "
          "다른 작업이 크롬을 쓰는 중이면 자동으로 기다린다. 쓰는 중인 작업: ~/.claude/state/chrome.owner.json", file=sys.stderr)
    sys.exit(2)
sys.exit(0)
