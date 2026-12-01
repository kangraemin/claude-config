"""감동안테나(k_antenna) 형식 복제: build_copy.py로 화면(위 제목 띠 + 자막 + 줌 컷)을 만들고
소리는 새로 짠다(build_copy가 못 하는 것: 해설 구간에서 원본 소리 끄기 + 여성 목소리 해설 + 상시 배경음악).
사용: python3 docs/ref-krabroad/copy_krabroad.py docs/ref-krabroad/sources/<ID>.json [--out media/out/copy_<ID>.mp4]
JSON 새 키: narration[] {t0,t1,text}  = 해설 구간(원본 소리 끔 + TTS), bgm.gain_db = 배경음악 음량
"""
import argparse, json, os, subprocess, sys, tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
BC = os.path.expanduser('~/.claude/skills/shorts-make/scripts/build_copy.py')
VOICE = 'Yuna'


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(' '.join(map(str, cmd))[:300] + '\n' + r.stderr[-1500:])
    return r.stdout


def dur(p):
    return float(run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', p]).strip())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('json')
    ap.add_argument('--out')
    ap.add_argument('--video-only', help='이미 만든 build_copy 결과(소리 갈아끼우기용)')
    a = ap.parse_args()
    d = json.load(open(a.json))
    vid = d['id']
    out = a.out or os.path.join(ROOT, 'media/out', f'copy_{vid}.mp4')
    tmp = tempfile.mkdtemp(prefix='krab_')
    base = a.video_only or os.path.join(tmp, 'video.mp4')
    if not a.video_only:
        run([sys.executable, BC, a.json, '--out', base])
    total = d['dur']
    # 1) 원본 소리를 컷 순서대로 이어 붙인다
    ins, fc, lab = [], [], []
    clips = sorted(d['clips'], key=lambda c: c['ref_in'])
    for i, c in enumerate(clips):
        src = os.path.join(ROOT, c['src_file'])
        ins += ['-ss', str(c.get('aud_src_in', c['src_in'])), '-t', str(c['ref_out'] - c['ref_in']), '-i', src]
        fc.append(f'[{i + 1}:a]aresample=44100,aformat=channel_layouts=stereo,asetpts=PTS-STARTPTS[a{i}]')
        lab.append(f'[a{i}]')
    sg = float(d.get('source_gain_db', 6))
    mute = '+'.join(f"between(t,{n['t0']},{n['t1']})" for n in d.get('narration', []))
    vol = f"volume={sg}dB" + (f",volume=0.02:enable='{mute}'" if mute else '')
    fc.append(f"{''.join(lab)}concat=n={len(clips)}:v=0:a=1,{vol}[src]")
    mix = ['[src]']
    n = len(clips) + 1
    # 2) 해설 목소리: 줄마다 say → 구간 길이에 맞춰 속도 조절
    for j, nr in enumerate(d.get('narration', [])):
        aiff = os.path.join(tmp, f'n{j}.aiff')
        run(['say', '-v', VOICE, '-o', aiff, nr['text']])
        want = nr['t1'] - nr['t0'] - 0.06
        have = dur(aiff)
        tempo = min(1.9, max(1.0, have / want)) if have > want else 1.0
        ins += ['-i', aiff]
        ms = int(nr['t0'] * 1000)
        fc.append(f"[{n}:a]silenceremove=start_periods=1:start_threshold=-45dB,aresample=44100,aformat=channel_layouts=stereo,"
                  f"atempo={tempo:.3f},volume={d.get('narr_gain_db', 6)}dB,adelay={ms}|{ms}[n{j}]")
        mix.append(f'[n{j}]')
        n += 1
    # 3) 배경음악 상시
    bg = d.get('bgm') or {}
    if bg.get('file'):
        ins += ['-stream_loop', '-1', '-i', os.path.join(ROOT, bg['file'])]
        fc.append(f"[{n}:a]aresample=44100,aformat=channel_layouts=stereo,atrim=0:{total},asetpts=PTS-STARTPTS,"
                  f"volume={bg.get('gain_db', -20)}dB[bgm]")
        mix.append('[bgm]')
    fc.append(f"{''.join(mix)}amix=inputs={len(mix)}:duration=longest:normalize=0,atrim=0:{total},alimiter=limit=0.95[aout]")
    fp = os.path.join(tmp, 'fc.txt')
    open(fp, 'w').write(';\n'.join(fc))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-i', base, *ins, '-/filter_complex', fp,
         '-map', '0:v', '-map', '[aout]', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-t', f'{total}', out])
    print(out)


if __name__ == '__main__':
    main()
