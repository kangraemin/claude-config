"""영상 한 번 디코드로 여러 시각의 프레임을 뽑는다(12/10 속도 개선).
예전: 시각마다 ffmpeg -ss t -i v -frames:v 1 을 따로 띄웠다(gate 한 번에 88번, 동시에 띄워 서로 밀어냄).
지금: ffmpeg 하나가 영상을 처음부터 한 번 읽으며 select로 '각 시각 이상 첫 프레임'만 골라 낸다.
-ss를 -i 앞에 둔 정확 탐색도 '그 시각 이상 첫 프레임'을 주므로 같은 프레임이다(12/10 실측: 3편 x 40장 바이트까지 같음, 0.8초 vs 3~4.4초).
장 수가 안 맞으면(두 시각이 한 프레임에 걸림, 영상 끝 너머) None → 부르는 쪽이 예전 방식으로 뽑는다.
결과는 영상 sha256 + 필터 + 시각 기준으로 ~/.cache/shorts-gate/frames/에 남겨 같은 영상을 다시 검사하면 디코드도 안 한다."""
import hashlib, os, shutil, subprocess, tempfile, threading

CACHE = os.path.expanduser('~/.cache/shorts-gate/frames')
_SHA, _LOCK = {}, threading.Lock()


def vsha(v):
    st = os.stat(v); k = (os.path.abspath(v), st.st_size, st.st_mtime)
    with _LOCK:
        if k in _SHA: return _SHA[k]
    h = hashlib.sha256()
    with open(v, 'rb') as f:
        for b in iter(lambda: f.read(1 << 22), b''): h.update(b)
    with _LOCK: _SHA[k] = h.hexdigest()
    return _SHA[k]


def _select(ts):
    e = '+'.join(f'gte(t,{t})' for t in ts)
    return f"select='gt({e},ld(0))*st(0,{e})'"


def _key(v, kind, vf, ts, extra=()):
    h = hashlib.sha1('\0'.join([vsha(v), kind, vf or '', ','.join(ts), ' '.join(extra)]).encode()).hexdigest()
    return os.path.join(CACHE, h)


def raw(v, ts, vf, size):
    """ts(문자열 시각, 오름차순·중복 없음)마다 rawvideo 바이트 목록, 안 되면 None."""
    k = _key(v, 'raw', vf, ts) + '.bin'
    if os.path.exists(k):
        b = open(k, 'rb').read()
        if len(b) == size * len(ts): return [b[i * size:(i + 1) * size] for i in range(len(ts))]
    b = subprocess.run(['ffmpeg', '-v', 'error', '-nostdin', '-i', v, '-vf', f'{_select(ts)},{vf}', '-fps_mode', 'passthrough',
                        '-f', 'rawvideo', '-'], capture_output=True).stdout
    if len(b) != size * len(ts): return None
    os.makedirs(CACHE, exist_ok=True); tmp = k + '.%d' % os.getpid(); open(tmp, 'wb').write(b); os.replace(tmp, k)
    return [b[i * size:(i + 1) * size] for i in range(len(ts))]


def files(v, ts, outs, extra=()):
    """ts(문자열 시각, 오름차순·중복 없음)마다 그림 파일을 outs 경로(확장자로 형식)에 쓴다. 성공하면 True."""
    ext = os.path.splitext(outs[0])[1]
    kd = _key(v, 'files' + ext, '', ts, extra)
    if not (os.path.isdir(kd) and len(os.listdir(kd)) == len(ts)):
        with tempfile.TemporaryDirectory() as d:
            subprocess.run(['ffmpeg', '-v', 'error', '-nostdin', '-y', '-i', v, '-vf', _select(ts), '-fps_mode', 'passthrough', *extra,
                            os.path.join(d, 'x%05d' + ext)], capture_output=True)
            got = sorted(os.listdir(d))
            if len(got) != len(ts): return False
            os.makedirs(CACHE, exist_ok=True); tmp = kd + '.%d' % os.getpid()
            shutil.copytree(d, tmp); shutil.rmtree(kd, ignore_errors=True); os.replace(tmp, kd)
    got = sorted(os.listdir(kd))
    for g, o in zip(got, outs): shutil.copyfile(os.path.join(kd, g), o)
    return True
