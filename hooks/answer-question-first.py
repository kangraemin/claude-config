#!/usr/bin/env python3
"""사용자 말에 답하기 전 도구 사용 막기 (2026-11-28 "내가 직접 말하면 대답을 바로바로 하라고", "질문이 아니라고 내가 말한 것도 씹었잖아").
최근 사용자 말(일반 입력 + 작업 중 끼어든 말, 질문 여부 무관)마다 첫 도구 호출을 한 번 막는다.
막히면 그 말에 대한 답을 글로 먼저 쓰고 다시 호출하면 통과(같은 말엔 한 번만 막음 — 쓰는 중인 글은 기록에 아직 없어서 글 유무로는 판정 못 함).
서브에이전트는 건너뛴다."""
import hashlib, json, os, sys
MID = "The user sent a new message while you were working:"
STATE = os.path.expanduser("~/.claude/hooks/.answer-first-state.json")
def texts(e):
    c = (e.get("message") or {}).get("content")
    if isinstance(c, str): return [("plain", c)]
    out = []
    for x in c or []:
        if not isinstance(x, dict): continue
        if x.get("type") == "text": out.append(("plain", x.get("text") or ""))
        elif x.get("type") == "tool_result":
            cc = x.get("content")
            for y in (cc if isinstance(cc, list) else [{"type": "text", "text": cc or ""}]):
                if isinstance(y, dict) and y.get("type") == "text": out.append(("tr", y.get("text") or ""))
    return out
def last_user_msg(lines):
    answered = False  # 앞 턴에서 이미 글로 답한 말은 다시 막지 않음
    for l in reversed(lines):
        try: e = json.loads(l)
        except Exception: continue
        if e.get("type") == "assistant" and any(k == "plain" and len(s.strip()) >= 15 for k, s in texts(e)):
            answered = True; continue
        a = e.get("attachment") or {}
        if a.get("type") == "queued_command" and isinstance(a.get("prompt"), str) and a["prompt"].strip():
            if a["prompt"].lstrip().startswith("<"): continue  # <task-notification> 같은 시스템 알림은 사용자 말 아님(11/28)
            return a["prompt"].strip()  # 작업 중 보낸 말은 뒤 글과 상관없이 한 번은 막는다(11/28 약국 질문 놓침)
        if e.get("type") != "user" or e.get("isMeta"): continue
        q = None
        for k, s in texts(e):
            if MID in s:
                q = s.split(MID, 1)[1].split("This is how Claude Code surfaces", 1)[0].strip()
                if q: return q  # 작업 중 보낸 말: 항상 한 번 막음
            elif k == "plain" and s.strip() and not s.startswith("<") and "hook additional context" not in s and "[Request interrupted" not in s:
                q = (q + "\n" + s) if q else s
        if q: return None if answered else q.strip()
    return None
def main():
    try: d = json.load(sys.stdin)
    except Exception: return 0
    if d.get("agent_id") or d.get("agent_type"): return 0
    p = d.get("transcript_path")
    if not p: return 0
    try: lines = open(p, encoding="utf-8").read().splitlines()[-400:]
    except Exception: return 0
    q = last_user_msg(lines)
    if not q or q.startswith(("정기 점검", "<<")): return 0
    key = hashlib.sha1((d.get("session_id", "") + "|" + q).encode()).hexdigest()
    try: st = json.load(open(STATE))
    except Exception: st = {}
    if st.get(d.get("session_id", "")) == key: return 0
    st[d.get("session_id", "")] = key
    try: json.dump(st, open(STATE, "w"))
    except Exception: return 0
    sys.stderr.write("⛔ 사용자가 직접 한 말에 먼저 답하라(11/28 \"내가 직접 말하면 대답을 바로바로 하라고\"). 이 말에 대한 답을 글로 쓴 뒤 같은 도구를 다시 호출하면 통과: " + q[:120].replace("\n", " ") + "\n")
    return 2
sys.exit(main())
