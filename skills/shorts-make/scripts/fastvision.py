"""macOS Vision 스크립트(ocr_ko.py·vision_heads.py)를 빠르게 돌린다(12/10 속도 개선).
- 그림 여러 장을 몇 묶음으로 나눠 동시에 돌린다(예전: 한 프로세스가 한 장씩 차례로 — gate 한 번에 OCR만 45~60%).
- 결과를 그림 내용(sha1)+스크립트+언어 기준으로 ~/.cache/shorts-gate/에 남겨, 같은 영상을 다시 검사하면 Vision을 다시 안 돌린다.
출력은 원래 스크립트의 JSON과 같다({경로: 결과}). 검사 기준은 바꾸지 않는다."""
import hashlib, json, os, select, subprocess, threading
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

D = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.expanduser('~/.cache/shorts-gate/vision')
UV = ['uv', 'run', '-q', '--no-project', '--with', 'pyobjc-framework-Vision', '--with', 'pyobjc-framework-Quartz', 'python']
WORKERS = int(os.environ.get('SHORTS_VISION_WORKERS') or max(2, min(4, (os.cpu_count() or 4) // 2)))
_SEM = threading.BoundedSemaphore(WORKERS)   # 한 프로세스 안 여러 검사가 동시에 불러도 Vision 프로세스는 WORKERS개까지
# 12/10 상주 일꾼: 묶음마다 uv·파이썬·Vision을 새로 띄우면 묶음당 약 0.7초(실측: 빈 시작 0.44초, 1장 1.08초, 10장 4.38초).
# 일꾼을 WORKERS개 띄워 두고 계속 쓴다. 일꾼이 죽으면 새로 띄워 다시 묻고, 그래도 안 되면 예전처럼 스크립트를 따로 실행한다.
_IDLE, _ALL, _LOCK = [], [], threading.Lock()
SERVER = os.environ.get('SHORTS_VISION_SERVER', '1') != '0'


def _spawn():
    p = subprocess.Popen(UV + [os.path.join(D, 'vision_server.py')], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.DEVNULL, text=True, bufsize=1, start_new_session=True)
    _ALL.append(p)
    return p


def _ask(script, files, langs):
    """상주 일꾼에게 묻는다 → {경로: 결과} 또는 None(일꾼이 죽음)."""
    with _LOCK:
        p = _IDLE.pop() if _IDLE else None
    if p is None or p.poll() is not None:
        p = _spawn()
    try:
        p.stdin.write(json.dumps({'script': script, 'files': files, 'langs': langs}, ensure_ascii=False) + '\n'); p.stdin.flush()
        # 12/10 실측: Vision이 동물 자세 찾기 안에서 영영 멈춘 일(28분, CPU 0%) → 시간 상한 넘기면 일꾼을 죽이고 새로 띄워 다시 묻는다
        if not select.select([p.stdout], [], [], _limit(files))[0]:
            raise TimeoutError
        line = p.stdout.readline()
        r = json.loads(line)
    except Exception:
        _kill(p)
        return None
    with _LOCK:
        _IDLE.append(p)
    return r if isinstance(r, dict) and all(f in r for f in files) else None


def _limit(files):
    """상주 일꾼 한 묶음 시간 상한. 보통 15장 1.5초·OCR 10장 4.5초 → 멈춘 일꾼은 빨리 버리고 새로 띄운다(마지막 수단인 따로 실행은 300초)."""
    return 30 + 2 * len(files)


def _kill(p):
    try: os.killpg(p.pid, 9)
    except Exception:
        try: p.kill()
        except Exception: pass


def _close():
    for p in _ALL:
        try: p.stdin.close()
        except Exception: pass
        _kill(p)


import atexit
atexit.register(_close)


def _parse(o, g):
    """결과 JSON이 묶음의 그림을 전부 담고 있으면 그 결과. 12/10 실측: Vision 프로세스가 결과를 다 찍은 뒤 끝날 때 SIGKILL(137)을 받는 일이 있다
    (예전 gate의 'OCR 실행 실패'도 이것) — 출력은 마지막에 한 번에 찍으므로 다 읽히면 결과는 온전하다."""
    try:
        r = json.loads(o.stdout)
    except Exception:
        return None
    return r if isinstance(r, dict) and all(f in r for f, _ in g) else None


def _key(script, langs, path):
    h = hashlib.sha1()
    h.update(open(os.path.join(D, script), 'rb').read()); h.update(b'\0' + (langs or '').encode() + b'\0')
    h.update(open(path, 'rb').read())
    return h.hexdigest()


def run(script, files, env=None, chunk=10, retries=1):
    """→ SimpleNamespace(returncode, stdout=JSON 글, stderr). subprocess.run(...)을 바로 바꿔 끼울 수 있게 같은 모양."""
    files = list(files)
    env = env or os.environ
    langs = env.get('OCR_LANGS') or ''
    os.makedirs(CACHE, exist_ok=True)
    out, todo = {}, []
    for f in files:
        try:
            k = _key(script, langs, f); p = os.path.join(CACHE, k + '.json')
        except OSError:
            todo.append((f, None)); continue
        if os.path.exists(p):
            try: out[f] = json.load(open(p)); continue
            except Exception: pass
        todo.append((f, p))
    groups = [todo[i:i + chunk] for i in range(0, len(todo), chunk)]

    def one(g):
        if SERVER:
            for _ in range(2):
                with _SEM:
                    r = _ask(script, [f for f, _ in g], langs)
                if r is not None:
                    return g, None, r
        for _ in range(retries + 2):
            with _SEM:
                try:
                    o = subprocess.run(UV + [os.path.join(D, script)] + [f for f, _ in g], capture_output=True, text=True,
                                       env=dict(env), stdin=subprocess.DEVNULL, timeout=300)
                except subprocess.TimeoutExpired as x:
                    o = SimpleNamespace(returncode=124, stdout='', stderr=f'Vision 시간 초과({x.timeout}초)')
            r = _parse(o, g)
            if r is not None: break
        return g, o, r
    err = None
    with ThreadPoolExecutor(WORKERS) as ex:
        for g, o, r in ex.map(one, groups):
            if r is None:
                err = err or o; continue
            for f, p in g:
                out[f] = r.get(f, [])
                if p:
                    tmp = p + '.%d' % os.getpid()
                    json.dump(out[f], open(tmp, 'w')); os.replace(tmp, p)
    if err is not None:
        return SimpleNamespace(returncode=err.returncode, stdout=err.stdout, stderr=err.stderr)
    return SimpleNamespace(returncode=0, stdout=json.dumps({f: out[f] for f in files}, ensure_ascii=False), stderr='')
