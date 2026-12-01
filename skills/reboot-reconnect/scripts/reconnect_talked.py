#!/usr/bin/env python3
"""지정 시각 이후 사용자가 직접 말을 건 등록 세션만 리모트로 다시 연다.

  reconnect_talked.py --since 12:00                 # 미리보기(바꾸는 것 없음)
  reconnect_talked.py --since 12:00 --apply         # 그 세션만 재연결
  reconnect_talked.py --since 12:00 --apply --close-others  # 나머지 tmux 세션은 닫음

파일 수정 시각으로 고르지 않는다(재연결·자동 점검도 수정 시각을 바꾼다).
대화 기록의 사용자 메시지에서 자동 메시지를 빼고 판정한다.
--close-others는 tmux 세션 이름을 하나씩 닫는다. pkill -f 금지: 명령줄에
claude-accounts 경로가 들어가 tmux 서버와 세션 전부가 죽는다(2026-11-03 사고).
"""
import argparse, datetime as d, json, os, subprocess, sys

REMOTES = os.path.expanduser("~/.config/claude-accounts/remotes.json")
KST = d.timezone(d.timedelta(hours=9))
AUTO = ("<", "[Image", "[계정 이동", "[계정 전환 재시작]", "Another Claude", "Stop hook", "정기 점검", "Caveat", "[Request",
        "This session is being", "# ", "my-sns 레포.")
ACCOUNT = ["claude-account"]


def when(s, base):
    if len(s) <= 5:
        h, m = s.split(":")
        return base.replace(hour=int(h), minute=int(m), second=0, microsecond=0)
    return d.datetime.fromisoformat(s).replace(tzinfo=KST)


def human_messages(path, since, until, extra_auto=()):
    out = []
    if not os.path.exists(path):
        return out
    with open(path, "rb") as f:
        for b in f:
            if b'"type":"user"' not in b:
                continue
            try:
                o = json.loads(b)
            except Exception:
                continue
            if o.get("type") != "user" or o.get("isSidechain") or o.get("isMeta"):
                continue
            c = o.get("message", {}).get("content")
            if isinstance(c, list):
                if any(isinstance(i, dict) and i.get("type") == "tool_result" for i in c):
                    continue
                c = " ".join(i.get("text", "") for i in c if isinstance(i, dict))
            if not isinstance(c, str) or not c.strip() or c.strip().startswith(AUTO + tuple(extra_auto)):
                continue
            ts = o.get("timestamp")
            if not ts:
                continue
            t = d.datetime.fromisoformat(ts.replace("Z", "+00:00"))
            if since <= t < until:
                out.append((t, c.strip()))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", required=True, help="HH:MM(오늘) 또는 YYYY-MM-DD HH:MM")
    ap.add_argument("--until", help="이 시각 이전 메시지만 본다. 기본 지금")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--close-others", action="store_true")
    a = ap.parse_args()
    now = d.datetime.now(KST)
    since, until = when(a.since, now), when(a.until, now) if a.until else now
    remotes = json.load(open(REMOTES))
    talked, others = [], []
    for x in remotes:
        m = human_messages(x.get("transcript", ""), since, until)
        (talked if m else others).append((x, m))
    for x, m in talked:
        t, c = m[-1]
        print(f"TALKED {x['name']} {len(m)}건 마지막 {t.astimezone(KST):%H:%M} {c[:50]!r}".replace("\n", " "))
    print("OTHERS", ", ".join(x["name"] for x, _ in others))
    if a.close_others:
        for x, _ in others:
            if not a.apply:
                continue
            r = subprocess.run(["tmux", "kill-session", "-t", "=" + x["tmux"]], capture_output=True, text=True)
            if r.returncode == 0:
                print("CLOSED", x["name"])
    if a.apply:
        for x, _ in talked:
            r = subprocess.run(ACCOUNT + ["remotes", "reconnect", x["name"]], capture_output=True, text=True, timeout=120)
            print(r.stdout.strip()[-300:] or r.stderr.strip()[-300:])
    print(("RESULT: OK " if a.apply else "RESULT: DRY-RUN ") + str(len(talked)) + "개")


if __name__ == "__main__":
    sys.exit(main())
