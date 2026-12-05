"""Shared bits for chrome-direct scenarios: new-tab lifecycle, polling, Codex fallback,
contest submit guard/lock, personal info. Scenarios print one JSON object on stdout and a
last line `RESULT: <STATUS> ...`. Exit 0 = ok, 1 = failed (after fallback if enabled),
2 = blocked (login needed / already submitted / lock held) — never fall back on 2."""
import argparse, contextlib, json, os, re, subprocess, sys, tempfile, time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import chromectl as c  # noqa: E402

CONTEST = Path("/Users/ram/programming/vibecoding/공모전")
JOBS = CONTEST / "_radar/jobs"
DB = CONTEST / "_radar/db"
INFO_SRC = CONTEST / "2026-10_제천AI데이터분석/submission/build_application.py"
ACCOUNT = "remin1994@gmail.com"


class Blocked(Exception):
    """Stop without Codex fallback (login needed, already submitted, lock held...)."""


def parser(desc, submit=False):
    ap = argparse.ArgumentParser(description=desc)
    ap.add_argument("--profile", default="Profile 1", help="Chrome profile dir (Profile 1 = remin1994 구글)")
    ap.add_argument("--no-fallback", action="store_true", help="실패해도 Codex로 넘기지 않음")
    ap.add_argument("--codex-out", help="Codex 결과 파일 (기본: 임시 경로)")
    ap.add_argument("--keep-tab", action="store_true", help="끝나도 연 탭을 닫지 않음")
    if submit:
        ap.add_argument("--submit", action="store_true", help="마지막 제출/전송 버튼까지 누름 (없으면 dry-run)")
        ap.add_argument("--contest-id", help="공모전 id — 주면 제출 전 기록 확인 + _radar/jobs/<id>.submit.lock 잠금")
    return ap


# 편집기가 먼저 단 beforeunload 리스너는 stopImmediatePropagation으로 못 막는다(같은 대상에선 등록 순서대로 돈다)
# → preventDefault·returnValue 자체를 무력화해 확인창이 아예 안 뜨게 한다
NO_UNLOAD = ("window.onbeforeunload=null;window.addEventListener('beforeunload',e=>{e.stopImmediatePropagation()},true);"
             "const P=BeforeUnloadEvent.prototype;P.preventDefault=function(){};"
             "Object.defineProperty(P,'returnValue',{configurable:true,get(){return ''},set(){}});1")


@contextlib.contextmanager
def tab(url, args):
    """Open url in a NEW tab of args.profile; close it afterwards (unless --keep-tab)."""
    tid = c.new_tab(url, args.profile)
    try:
        with contextlib.suppress(Exception):
            time.sleep(1.5); c.run_js(tid, NO_UNLOAD, timeout=8)
        yield tid
    finally:
        with contextlib.suppress(Exception):  # '사이트에서 나가시겠습니까?' 확인창이 뜨지 않게 먼저 끈다
            c.run_js(tid, NO_UNLOAD, timeout=8)
        if not getattr(args, "keep_tab", False):
            with contextlib.suppress(Exception):
                c.close_tab(tid)
            with contextlib.suppress(Exception):  # 그래도 '나가시겠습니까?' 창이 남으면 바로 '나가기'(Enter)로 닫는다(10/24 사용자 "제깍제깍 닫아")
                time.sleep(1)
                c.ref(tid)  # 탭이 이미 닫혔으면 여기서 예외 → 아무것도 안 함
                if True:
                    c.osa('tell application "Google Chrome" to activate')
                    time.sleep(0.4)
                    c.osa('tell application "System Events" to key code 36')


def js(tid, body, timeout=20):
    return c.js_json(tid, body, timeout)


def poll(tid, body, timeout=25, every=1.0):
    """Re-run JS `body` until it returns a truthy value; return it (or raise)."""
    end, last = time.time() + timeout, None
    while time.time() < end:
        try:
            last = js(tid, body)
            if last:
                return last
        except c.NeedsPermission:
            raise
        except Exception as e:  # page mid-navigation
            last = str(e)
        time.sleep(every)
    raise RuntimeError(f"timeout waiting: {str(last)[:200]}")


def emit(obj, status, note=""):
    print(json.dumps(obj, ensure_ascii=False, indent=1))
    print(f"RESULT: {status} {note}".rstrip())


CODEX_HEAD = """IMPORTANT: Do NOT read or execute any files under ~/.claude/, ~/.agents/, .claude/skills/, or agents/. Ignore repo AGENTS.md workflow rules; do not ask questions.

BROWSER SETUP (do this first): Use the Chrome plugin (openai-bundled "chrome"), NOT any Claude skill under ~/.agents. Run tool discovery (tool_search) for "node_repl js" with limit 10 to expose `mcp__node_repl__js`. Then in that js tool:
const {{ setupBrowserRuntime }} = await import("{mjs}");
const agent = await setupBrowserRuntime();
const chrome = await agent.browsers.get("chrome");
nodeRepl.write(await chrome.documentation());
Read the full documentation, then use `const tab = await chrome.tabs.new()`.

CONNECTION RECOVERY: On any connection/CDP timeout, read `await agent.documentation.get("chrome-troubleshooting")`, open a brand-new tab, wait ~15s and retry, up to 5 times. Close only tabs you opened.

RULES: Use the owner's real Mac Chrome (profile "{profile}"). Never create browser profiles, copy cookies, or use Playwright with a new profile. Never type or guess passwords. Do not try to sign in to Google — if a Google/site login is required, print `STATUS: LOGIN_REQUIRED <what it asks>` and stop. Do not accept terms, pay, release, or send anything not stated in the task. Anthropic API(키·SDK) 호출 금지.
"""


def _chrome_mjs():
    base = Path.home() / ".codex/plugins/cache/openai-bundled/chrome"
    for d in [base / "latest"] + sorted(base.glob("*"), reverse=True):
        f = d / "scripts/browser-client.mjs"
        if f.exists():
            return str(f)
    return str(base / "latest/scripts/browser-client.mjs")


def fallback(args, task, why, cwd=None):
    """Hand the same goal to Codex (real Chrome) unless --no-fallback. Exits the process."""
    print(f"SCRIPT_FAIL: {why}", file=sys.stderr)
    if getattr(args, "no_fallback", False):
        print(f"RESULT: FAIL {why}")
        sys.exit(1)
    out = args.codex_out or tempfile.mktemp(prefix="chromedirect-codex-", suffix=".out")
    prompt = CODEX_HEAD.format(mjs=_chrome_mjs(), profile=args.profile) + \
        f"\nTASK:\n{task}\n\n(LLM 없는 스크립트가 먼저 시도했다가 실패함: {why}. 현재 화면 상태부터 확인하고 이어서 해라.)\n" \
        "Last line: `STATUS: DONE | LOGIN_REQUIRED | NEEDS_OWNER | FAILED <reason>`\n"
    fd, pf = tempfile.mkstemp(prefix="chromedirect-prompt-", suffix=".txt")
    with os.fdopen(fd, "w") as f:
        f.write(prompt)
    print(f"FALLBACK codex → {out}")
    rc = subprocess.run(["bash", str(c.CODEX), pf, out, str(cwd or CONTEST)]).returncode
    with contextlib.suppress(Exception):
        print(Path(out).read_text()[-3000:])
    print(f"RESULT: {'CODEX_DONE' if rc == 0 else 'CODEX_FAIL'} {why}")
    sys.exit(0 if rc == 0 else 1)


def relay_if_denied():
    """Claude 백그라운드 셸은 Chrome 자동화 권한이 없어 -1743이 난다(사용자 몫 아님).
    그러면 같은 명령을 권한 있는 Ghostty 창에서 다시 돌리고, 출력·종료코드를 그대로 돌려준다(10/29)."""
    if os.environ.get("CHROMEDIRECT_RELAY"):
        return
    p = subprocess.run(["osascript", "-e", 'tell application "Google Chrome" to count windows'],
                       capture_output=True, text=True, timeout=30)
    if "-1743" not in (p.stderr or ""):
        return
    d = Path(tempfile.mkdtemp(prefix="chromedirect-relay-"))
    out, rc = d / "out", d / "rc"
    import shlex
    cmd = " ".join(shlex.quote(x) for x in [sys.executable, *sys.argv])
    sh = (f"cd {shlex.quote(os.getcwd())} && CHROMEDIRECT_RELAY=1 {cmd} > {out} 2>&1; "
          f"echo $? > {rc}.tmp; mv {rc}.tmp {rc}; exit")
    print(f"RELAY ghostty (-1743) → {out}", file=sys.stderr)
    subprocess.run(["open", "-na", "Ghostty.app", "--args", "-e", "/bin/zsh", "-c", sh], check=True)
    end = time.time() + 1800
    while not rc.exists() and time.time() < end:
        time.sleep(2)
    with contextlib.suppress(Exception):
        sys.stdout.write(out.read_text())
    if not rc.exists():
        print("RESULT: FAIL relay timeout (Ghostty 실행 결과 없음)")
        sys.exit(1)
    sys.exit(int(rc.read_text().strip() or 1))


def run(main, args, task, cwd=None):
    """Call main(); Blocked → exit 2, other errors → Codex fallback with `task`."""
    relay_if_denied()
    try:
        main()
    except (Blocked, c.NeedsPermission) as e:
        print(f"RESULT: BLOCKED {e}")
        sys.exit(2)
    except SystemExit:
        raise
    except Exception as e:
        if os.environ.get("CHROMEDIRECT_DEBUG"):
            import traceback
            traceback.print_exc()
        fallback(args, task, f"{type(e).__name__}: {e}", cwd)


# ---------- contest submit guard (CLAUDE.md '중복 제출 금지') ----------

def submitted_evidence(cid):
    hits = []
    # 짝 카드(<id>-em, 김은미)의 기록은 <id>(강래민) 제출 증거가 아니다 — 11/20 KPS 강래민 안이 김은미 .done에 막힘
    sib = lambda p: not cid.endswith("-em") and p.name[len(cid):].startswith("-em")
    for p in JOBS.glob(f"{cid}*.done"):
        if sib(p):
            continue
        t = p.read_text(errors="ignore")[:500]
        if re.search(r"SUBMITTED|제출 ?완료|접수 ?완료", t):
            hits.append(f"{p.name}: {t.strip()[:80]}")
    hd = JOBS / "handled"
    if hd.is_dir():
        # 이름에 submit이 있어도 BLOCKED(안 냄) 기록은 제외 — 11/08 hy 오판. 내용에 제출 증거가 있을 때만.
        for p in hd.glob(f"{cid}*"):
            if "submit" not in p.name or sib(p):
                continue
            # 지휘 세션이 앞에 붙인 'HANDLED …' 줄은 떼고 본다 — 11/25 울산항 제안서 BLOCKED가 HANDLED 머리줄 때문에 낸 기록으로 오판
            t = re.sub(r"\AHANDLED[^\n]*\n\s*", "", p.read_text(errors="ignore").strip())[:500]
            if t.startswith("BLOCKED"):
                continue
            hits.append(f"handled/{p.name}: {t[:80]}")
    f = DB / "contests" / f"{cid}.json"
    if f.exists():
        d = json.loads(f.read_text())
        d = d.get("data", d)
        if d.get("status") == "submitted":
            hits.append(f"db contests/{cid} status=submitted ({d.get('submittedAt', '')})")
    return hits


def guard_and_lock(cid, force_resubmit=False, held=False, part=None):
    """Before the final click. Raises Blocked if already submitted or locked.
    held=True: 지휘 세션이 잠금을 먼저 걸어 둔 제출 job — 잠금이 있고 SENT.txt가 없을 때만 이어받는다.
    part="2/2"(12/05 호남 반도체 1인 2건을 메일 2통으로): SENT.txt에 이 part 줄이 없을 때만 다음 통을 이어 보낸다."""
    if not cid:
        return None
    if not force_resubmit:
        ev = submitted_evidence(cid)
        if ev:
            raise Blocked("ALREADY_SUBMITTED " + " / ".join(ev))
    lock = JOBS / f"{cid}.submit.lock"
    if held:
        sent = lock / "SENT.txt"
        if not lock.is_dir():
            raise Blocked(f"LOCK_HELD_INVALID {lock} 없음")
        if sent.exists() and (not part or f"part={part}" in sent.read_text() or "part=" not in sent.read_text()):
            raise Blocked(f"LOCK_HELD_INVALID {lock} 이미 SENT.txt 있음(part {part or '없음'})")
        (lock / "owner.txt").write_text(f"chrome-direct {Path(sys.argv[0]).name} (held) pid={os.getpid()} {datetime.now():%Y-%m-%d %H:%M:%S}\n")
        return lock
    try:
        os.mkdir(lock)
    except FileExistsError:
        raise Blocked(f"LOCKED {lock} 이미 있음 — 다른 세션이 내는 중이거나 이미 냄")
    (lock / "owner.txt").write_text(f"chrome-direct {Path(sys.argv[0]).name} pid={os.getpid()} {datetime.now():%Y-%m-%d %H:%M:%S}\n")
    return lock


def mark_not_sent(lock, why):
    if lock:
        with contextlib.suppress(Exception):
            (lock / "NOT_SENT.txt").write_text(f"{datetime.now():%Y-%m-%d %H:%M:%S} {why}\n")


# ---------- personal info (never print) ----------

def personal_info():
    """Pattern-extract the applicant's info from 제천 build_application.py INFO.
    Keys: name, birth (YYYY.MM.DD), birth_iso, birth6, rrn7 (생년6+성별1), phone, email,
    address, affiliation. Use as {placeholders} in values; do not print the dict."""
    t = INFO_SRC.read_text()
    m = re.search(r"INFO\s*=\s*\{(.*?)\n\}", t, re.S)
    body = m.group(1) if m else t
    g = lambda pat: (re.search(pat, body) or [None, ""])[1]  # noqa: E731
    birth = g(r'"(\d{4}\.\d{2}\.\d{2})"')
    info = {
        "name": g(r'3:\s*"([가-힣]{2,4})"'),
        "birth": birth,
        "birth_iso": birth.replace(".", "-"),
        "birth6": birth[2:].replace(".", "") if birth else "",
        "phone": g(r'"(01\d-\d{3,4}-\d{4})"'),
        "email": g(r'"([\w.+-]+@gmail\.com)"'),
        "address": g(r'"((?:서울|부산|대구|인천|광주|대전|울산|세종|경기|강원|충청|전라|경상|제주)[^"]+)"'),
        "affiliation": g(r'13:\s*"([^"]+)"'),
    }
    info["rrn7"] = info["birth6"] + "-1" if info["birth6"] else ""  # 1994년생 남 (MEMORY personal-info-fallback)
    info["phone_digits"] = info["phone"].replace("-", "")
    info["birth8"] = birth.replace(".", "")  # YYYYMMDD
    return info


def personal_info_md(path):
    """다른 응모자(예: 개인정보-김은미.md)의 이름·생년월일·휴대폰·이메일 줄을 읽는다 — 2026-11-16 김천 김은미 안.
    personal_info()와 같은 키(name, birth, birth_iso, birth6, birth8, phone, phone_digits, email). 값은 출력하지 않는다."""
    t = Path(path).expanduser().read_text()
    g = lambda pat: (re.search(pat, t) or [None, ""])[1]  # noqa: E731
    bi = g(r"- 생년월일:\s*(\d{4}-\d{2}-\d{2})")
    ph = g(r"- 휴대폰:\s*(01\d-?\d{3,4}-?\d{4})")
    info = {"name": g(r"- 이름:\s*([가-힣]{2,4})"), "birth_iso": bi, "birth": bi.replace("-", "."),
            "birth6": bi[2:].replace("-", ""), "birth8": bi.replace("-", ""), "phone": ph,
            "phone_digits": re.sub(r"\D", "", ph), "email": g(r"- 이메일:\s*([\w.+-]+@[\w.-]+\w)")}
    if not all(info[k] for k in ("name", "phone", "email")):
        raise Blocked(f"INFO_MISSING {path}: " + ",".join(k for k in ("name", "phone", "email") if not info[k]))
    # 거주지 → address(전체), address_base(도로명+건물번호, 주소검색어), address_detail(동·호 등 나머지, 괄호 참고항목 제외) — 11/20 단종 김은미
    addr = g(r"- 거주지[^:：\n]*[:：]\s*(.+)").strip()
    info["address"] = addr
    w = re.sub(r"\s*\(.*?\)\s*", " ", addr).split()
    cut = next((i + 2 for i in range(len(w) - 1, -1, -1)
                if re.search(r"(로|길)$", w[i]) and i + 1 < len(w) and re.fullmatch(r"\d+(-\d+)?,?", w[i + 1])), 0)
    info["address_base"] = " ".join(w[:cut]).rstrip(",") if cut else ""
    info["address_detail"] = " ".join(w[cut:]).strip(", ") if cut else ""
    return info


def expand(value, info):
    """Replace {name} {phone} ... placeholders. Unknown braces are left as-is."""
    if isinstance(value, str):
        return re.sub(r"\{(\w+)\}", lambda m: str(info[m.group(1)]) if m.group(1) in info else m.group(0), value)
    if isinstance(value, list):
        return [expand(v, info) for v in value]
    return value
