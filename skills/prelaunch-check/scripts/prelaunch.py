#!/usr/bin/env python3
"""Usage: prelaunch.py <config.json> [--skip tests,store,images] [--out dir]
스토어 제출 직전 확인 파이프라인. 단계마다 PASS/FAIL을 찍고 마지막 줄에 RESULT: OK | FAIL <단계들>.
1. tests  : config "tests" 명령을 차례로 돌린다(종료 코드 0이어야 PASS). 로그는 out/tests-<n>.log.
2. store  : iOS면 validate_all.sh <asc_app_id>, privacy_manifest_check.py <ios_dir>. Android면 aab 존재·versionCode 출력.
3. images : "screenshots"·"share_images"(glob) 파일을 잰다 — 너비 1080 이상, 거의 까만/하얀 화면 아님,
            공유 이미지는 9:16(스토리)·4:5·1:1 중 하나, 파일명에 실존 인물 이름 금지("banned_names").
            공유 이미지는 out/share_sheet.png 한 장으로 붙여 인스타그래머블 블라인드 검사(SKILL.md 3단계)에 넘긴다.
config 예: configs/hue-match.json. 값 출력에 비밀은 없다(.env를 읽지 않는다).
"""
import argparse, glob, json, os, subprocess, sys, time
from PIL import Image, ImageStat

ap = argparse.ArgumentParser(); ap.add_argument('config'); ap.add_argument('--skip', default='')
ap.add_argument('--out', default=None); a = ap.parse_args()
cfg = json.load(open(a.config)); skip = set(filter(None, a.skip.split(',')))
repo = os.path.expanduser(cfg['repo'])
out = a.out or os.path.join('/tmp', 'prelaunch-' + cfg['name'] + time.strftime('-%m%d%H%M'))
os.makedirs(out, exist_ok=True)
fails, report = [], {}

def stage(name, ok, detail=''):
    print(f"[{'PASS' if ok else 'FAIL'}] {name} {detail}".rstrip(), flush=True)
    report[name] = {'ok': ok, 'detail': detail}
    if not ok: fails.append(name)

# 1. tests
if 'tests' not in skip:
    for i, t in enumerate(cfg.get('tests', [])):
        log = os.path.join(out, f'tests-{i}.log'); t0 = time.time()
        r = subprocess.run(t['cmd'], shell=True, cwd=os.path.join(repo, t.get('cwd', '.')),
                           stdout=open(log, 'w'), stderr=subprocess.STDOUT, timeout=t.get('timeout', 1800))
        tail = open(log, errors='ignore').read().strip().splitlines()[-1:] or ['']
        stage(f"test:{t['name']}", r.returncode == 0, f"{int(time.time()-t0)}s {tail[0][:120]} log={log}")

# 2. store
if 'store' not in skip:
    SR = os.path.expanduser('~/.claude/skills/store-release/scripts')
    if cfg.get('asc_app_id'):
        r = subprocess.run(['bash', f'{SR}/validate_all.sh', str(cfg['asc_app_id'])], capture_output=True, text=True, timeout=600)
        last = (r.stdout.strip().splitlines() or [''])[-1]
        stage('store:asc_validate', 'RESULT: OK' in r.stdout, last[:150])
    if cfg.get('asc_app_id'):
        # 심사 이력 적은 계정은 2.1 Information Needed로 막힌다(store-release issues A2, Drape 12/06).
        # 제출 전에 심사 메모에 Apple이 묻는 항목과 실기기 녹화 영상(첨부)이 있어야 한다.
        ASC = ['bash', f'{SR}/asc.sh']
        def aj(*args):
            r = subprocess.run(ASC + list(args) + ['--output', 'json'], capture_output=True, text=True, timeout=120)
            try: return json.loads(r.stdout)
            except Exception: return {}
        vs = aj('versions', 'list', '--app', str(cfg['asc_app_id'])).get('data') or []
        probs = []
        if not vs: probs.append('버전 없음')
        else:
            det = (aj('review', 'details-for-version', '--version-id', vs[0]['id']).get('data') or {})
            notes = ((det.get('attributes') or {}).get('notes') or '').lower()
            need = {'목적·대상': ['purpose', 'audience'], '사용법': ['step', 'tap', 'how to', 'instruction'],
                    '외부 서비스': ['external', 'service', 'api'], '지역 차이': ['region'],
                    '규제 산업': ['regulated'], '결제 내용': ['purchase', 'unlock']}
            probs += [f'메모에 {k} 없음' for k, ws in need.items() if not any(w in notes for w in ws)]
            att = (aj('review', 'attachments-list', '--review-detail', det['id']).get('data') or []) if det.get('id') else []
            if not att and not any(w in notes for w in ('video', 'recording', 'youtu', '.mp4', '.mov')):
                probs.append('실기기 녹화 영상(첨부·링크) 없음')
        stage('store:review_notes', not probs, ', '.join(probs) or 'A2 항목·영상 있음')
    if cfg.get('ios_dir'):
        r = subprocess.run(['python3', f'{SR}/privacy_manifest_check.py', os.path.join(repo, cfg['ios_dir'])], capture_output=True, text=True)
        stage('store:privacy_manifest', 'RESULT: OK' in r.stdout, (r.stdout.strip().splitlines() or [''])[-1][:150])
    if cfg.get('aab'):
        p = os.path.join(repo, cfg['aab'])
        stage('store:aab', os.path.exists(p), f"{p} {os.path.getsize(p)//1024//1024}MB" if os.path.exists(p) else p)

# 3. images
def files(key):
    return sorted(f for g in cfg.get(key, []) for f in glob.glob(os.path.expanduser(g)))
if 'images' not in skip:
    banned = [n.lower() for n in cfg.get('banned_names', [])]
    shots, shares = files('screenshots'), files('share_images')
    if cfg.get('share_images') and not shares: stage('images:share_missing', False, 'share_images glob에 파일 없음')
    for kind, lst in (('shot', shots), ('share', shares)):
        for f in lst:
            im = Image.open(f).convert('RGB'); w, h = im.size
            mean = sum(ImageStat.Stat(im.convert('L')).mean)
            probs = []
            if w < 1080: probs.append(f'너비 {w}<1080')
            if mean < 12: probs.append(f'거의 까만 화면(밝기 {mean:.0f})')
            if mean > 250: probs.append(f'거의 빈 흰 화면(밝기 {mean:.0f})')
            if any(n in os.path.basename(f).lower() for n in banned): probs.append('실존 인물 이름 파일')
            if kind == 'share':
                r = w / h
                if not any(abs(r - x) < 0.02 for x in (9/16, 4/5, 1.0)): probs.append(f'비율 {w}x{h}(9:16·4:5·1:1 아님)')
            stage(f'images:{kind}:{os.path.basename(f)}', not probs, ', '.join(probs) or f'{w}x{h}')
    if shares:
        th = [Image.open(f).convert('RGB') for f in shares]
        H = 960; th = [i.resize((int(i.width * H / i.height), H)) for i in th]
        sheet = Image.new('RGB', (sum(i.width for i in th) + 20 * (len(th) + 1), H + 40), 'white')
        x = 20
        for i in th: sheet.paste(i, (x, 20)); x += i.width + 20
        sp = os.path.join(out, 'share_sheet.png'); sheet.save(sp)
        print(f'SHARE_SHEET {sp}  ← SKILL.md 3단계 블라인드 인스타 검사에 넘긴다')

json.dump(report, open(os.path.join(out, 'report.json'), 'w'), ensure_ascii=False, indent=1)
print(f'REPORT {out}/report.json')
print('RESULT: OK' if not fails else 'RESULT: FAIL ' + ','.join(fails))
