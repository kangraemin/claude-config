#!/usr/bin/env python3
"""긴 원본을 볼 때마다 구간별 재밌는 순간을 글로 남긴다(12/07 사용자 "원본볼때마다 구간별로 재밌는포인트 텍스트로 저장해둔다며",
"원본받는김에 다른 재밌는포인트 찾아서 다른쇼츠도 만들 수도 있자나").
catalog.csv는 영상 한 줄이라 21분 예능의 다른 라운드·반응이 안 남았다. 그래서 원본마다 순간 여러 줄 + 어디까지 훑었는지를 따로 둔다.

  moments.py add  --url U --a 374.6 --b 387 --what "나는 있지다 라운드, O 다섯 개 나와야" --why "결과 궁금증→한 명 X" [--kind 반전] [--who ITZY]
  moments.py scanned --url U --to 1270 --dur 1270     # 원본을 몇 초까지 훑었나(끝까지 보면 --to = 길이)
  moments.py list --url U                              # 그 원본 순간 전부(초 순)
  moments.py find 채령 O/X                             # 모든 낱말이 들어간 순간(아직 안 쓴 것 먼저)
  moments.py used --url U --a 374.6 --short kp-en-xxx  # 쇼츠에 쓴 순간 표시
  moments.py add ... --ref <참고 쇼츠 링크>            # 참고가 쓴 원본 구간과 그게 왜 재밌었는지(3단계 분석)
  moments.py get --url U --a 374 --b 418 --out x.mp4   # 기록한 구간만 다시 받기(1080p)
  moments.py check episodes/x.json                     # 편의 원본이 끝까지 훑어졌고 순간이 충분한지(gate·훅이 부름)
저장: 쇼츠/clips/moments.csv, 쇼츠/clips/scanned.csv. 마지막 줄 RESULT: OK|FAIL ...
"""
import argparse, csv, json, os, re, subprocess, sys
from datetime import date
from pathlib import Path

ROOT = Path.home() / "programming/vibecoding/쇼츠/clips"
MOM, SCAN = ROOT / "moments.csv", ROOT / "scanned.csv"
MC = ["vid", "url", "a", "b", "what", "why", "kind", "who", "used_in", "seen", "ref"]   # ref: 이 구간을 쓴 참고 쇼츠 id(참고가 왜 재밌었나 분석)
SC = ["vid", "url", "dur", "scanned_to", "seen"]
SCAN_MIN, PER_MIN = .9, 4.0   # 원본 90% 이상 훑기, 4분마다 순간 1개 이상(최소 3개)


def vid(url):
    m = re.search(r'(?:v=|shorts/|youtu\.be/|/video/)([\w-]{6,})', url or '')
    return m.group(1) if m else (url or '').rstrip('/').split('/')[-1]


def load(p, cols):
    return list(csv.DictReader(p.open(encoding='utf-8'))) if p.exists() else []


def save(p, cols, rows):
    ROOT.mkdir(parents=True, exist_ok=True)
    with p.open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, cols); w.writeheader(); w.writerows(rows)


def moments(v): return sorted((r for r in load(MOM, MC) if r['vid'] == v), key=lambda r: float(r['a']))


def scanned(v): return next((r for r in load(SCAN, SC) if r['vid'] == v), None)


def source_url(e):
    u = e.get('source_urls') or {}
    return (u.get('video') if isinstance(u, dict) else None) or e.get('source_url') or ''


def dur(path):
    r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', path], capture_output=True, text=True)
    try: return float(r.stdout.strip())
    except ValueError: return None


def check_fail(e):
    """편의 원본(유튜브 긴 영상)이 끝까지 훑어졌고 순간이 길이에 맞게 남았나. 아니면 이유 문자열."""
    url = source_url(e)
    ref = (e.get('source_urls') or {}).get('reference') if isinstance(e.get('source_urls'), dict) else None
    if ref:   # 12/07 사용자 5단계: 1 찐 원본 찾기 2 원본 재밌는 부분 3 참고 부분이 왜 재밌었나 4 기승전결 5 기록
        if not url or vid(url) == vid(ref) or '/shorts/' in url: return '참고 쇼츠도 원본을 가공한 것 — 찐 원본(긴 영상)을 찾아 source_urls.video에 적는다'
        rm = [r for r in moments(vid(url)) if r.get('ref') == vid(ref)]
        if not rm: return f'참고 {vid(ref)}가 쓴 원본 구간과 왜 재밌었는지 기록 없음 — moments.py add ... --ref {ref}'
        if any(len(r['why']) < 6 for r in rm): return '참고 구간 기록에 왜 재밌었는지(why)가 너무 짧음'
    if not re.search(r'youtube\.com/watch|youtu\.be/', url): return None   # 틱톡·짧은 클립 편은 catalog.csv로 충분
    v = vid(url); s = scanned(v); m = moments(v)
    if not s: return f'원본 {v}를 어디까지 훑었는지 기록 없음 — 원본 전체를 보고 moments.py add·scanned로 남긴다'
    d = float(s['dur'] or 0) or (dur(e.get('source', '')) or 0)
    if d and float(s['scanned_to']) < d * SCAN_MIN: return f'원본 {v}를 {float(s["scanned_to"]):.0f}/{d:.0f}초만 훑음({SCAN_MIN:.0%} 미만)'
    need = max(3, int(d / 60 / PER_MIN)) if d else 3
    if len(m) < need: return f'원본 {v} 재밌는 순간 {len(m)}개({d / 60:.0f}분이면 {need}개 이상) — 구간별로 더 찾아 남긴다'
    bad = [r for r in m if len(r['what']) < 4 or len(r['why']) < 2]
    if bad: return f'순간 {len(bad)}개에 무엇(what)·왜 재밌나(why)가 비었음'


def main():
    ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest='cmd', required=True)
    a = sp.add_parser('add'); a.add_argument('--url', required=True); a.add_argument('--a', type=float, required=True); a.add_argument('--b', type=float, required=True)
    a.add_argument('--what', required=True); a.add_argument('--why', required=True); a.add_argument('--kind', default=''); a.add_argument('--who', default=''); a.add_argument('--ref', default='')
    s = sp.add_parser('scanned'); s.add_argument('--url', required=True); s.add_argument('--to', type=float, required=True); s.add_argument('--dur', type=float, required=True)
    l = sp.add_parser('list'); l.add_argument('--url', required=True)
    f = sp.add_parser('find'); f.add_argument('words', nargs='+')
    u = sp.add_parser('used'); u.add_argument('--url', required=True); u.add_argument('--a', type=float, required=True); u.add_argument('--short', required=True)
    c = sp.add_parser('check'); c.add_argument('ep')
    g = sp.add_parser('get'); g.add_argument('--url', required=True); g.add_argument('--a', type=float, required=True); g.add_argument('--b', type=float, required=True); g.add_argument('--out', required=True)
    x = ap.parse_args()
    if x.cmd == 'add':
        if x.b <= x.a: sys.exit('RESULT: FAIL b가 a보다 커야 함')
        rows = [r for r in load(MOM, MC) if not (r['vid'] == vid(x.url) and abs(float(r['a']) - x.a) < .5)]
        rows.append(dict(vid=vid(x.url), url=x.url, a=x.a, b=x.b, what=x.what, why=x.why, kind=x.kind, who=x.who, used_in='', seen=str(date.today()), ref=vid(x.ref) if x.ref else ''))
        save(MOM, MC, rows); print(f'RESULT: OK {vid(x.url)} 순간 {len(moments(vid(x.url)))}개')
    elif x.cmd == 'scanned':
        rows = [r for r in load(SCAN, SC) if r['vid'] != vid(x.url)]
        rows.append(dict(vid=vid(x.url), url=x.url, dur=x.dur, scanned_to=x.to, seen=str(date.today())))
        save(SCAN, SC, rows); print(f'RESULT: OK {vid(x.url)} {x.to:.0f}/{x.dur:.0f}초 훑음')
    elif x.cmd == 'list':
        s = scanned(vid(x.url)); print(f"훑음: {s['scanned_to']}/{s['dur']}초" if s else '훑음: 기록 없음')
        for r in moments(vid(x.url)): print(f"{float(r['a']):7.1f}~{float(r['b']):7.1f} [{r['kind']}] {r['what']} — {r['why']}  {('사용:' + r['used_in']) if r['used_in'] else ''}")
        print(f'RESULT: OK {len(moments(vid(x.url)))}')
    elif x.cmd == 'find':
        hit = [r for r in load(MOM, MC) if all(w.lower() in ' '.join(r.values()).lower() for w in x.words)]
        for r in sorted(hit, key=lambda r: bool(r['used_in'])): print(f"{r['vid']} {float(r['a']):.1f}~{float(r['b']):.1f} {r['what']} — {r['why']} {r['used_in']}")
        print(f'RESULT: OK {len(hit)}')
    elif x.cmd == 'used':
        rows = load(MOM, MC); n = 0
        for r in rows:
            if r['vid'] == vid(x.url) and abs(float(r['a']) - x.a) < .5 and x.short not in r['used_in']:
                r['used_in'] = (r['used_in'] + ' ' + x.short).strip(); n += 1
        save(MOM, MC, rows); print(f'RESULT: {"OK" if n else "FAIL 그 순간 없음"} {n}')
    elif x.cmd == 'get':
        r = subprocess.run(['yt-dlp', '--extractor-args', 'youtube:player_client=tv_embedded', '-f', '137+140/bv*[height<=1080]+ba',
                            '--download-sections', f'*{x.a}-{x.b}', '--force-keyframes-at-cuts', '--merge-output-format', 'mp4', '-o', x.out, x.url])
        print(f'RESULT: {"OK" if r.returncode == 0 and os.path.exists(x.out) else "FAIL"} {x.out}')
    elif x.cmd == 'check':
        r = check_fail(json.load(open(x.ep)))
        print(f'RESULT: FAIL {r}' if r else 'RESULT: OK'); sys.exit(1 if r else 0)


if __name__ == '__main__':
    main()
