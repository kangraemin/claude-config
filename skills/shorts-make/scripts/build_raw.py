"""참고 쇼츠를 만들 때 쓴 원본 클립만 참고와 같은 순서·구간으로 이어 붙인다(편집 없음).
비교 3종 중 2번: 1 참고 영상 / 2 원본만(이것) / 3 우리가 편집한 것. 1과 2의 차이가 편집자가 한 일이다.

사용: python3 build_raw.py docs/ref-<채널>/sources/<ID>.json (참고 영상은 JSON ref_dir 또는 media/ref-<채널>/) [--out media/out/raw_<ID>.mp4]
- clips[].src_file·src_in·src_out·speed를 쓴다. 원본 소리 그대로, 화면은 1080x1920 안에 맞춤(검은 여백).
- 못 찾은 컷(found=false)은 참고 영상의 그 구간을 흑백으로 넣고 소리를 끈다(빈자리가 어디인지 보이게).
"""
import argparse, json, os, shutil, subprocess, tempfile

W, H, FPS = 1080, 1920, 30


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stderr[-1500:])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('json')
    ap.add_argument('--out')
    a = ap.parse_args()
    root = os.path.abspath(os.path.join(os.path.dirname(a.json), '..', '..', '..'))
    d = json.load(open(a.json))
    vid = d['id']
    ref = next((os.path.join(root, d.get('ref_dir') or 'media/' + os.path.basename(os.path.dirname(os.path.dirname(os.path.abspath(a.json)))), vid + e) for e in ('_hd.mp4', '.mp4', '.webm')
                if os.path.exists(os.path.join(root, d.get('ref_dir') or 'media/' + os.path.basename(os.path.dirname(os.path.dirname(os.path.abspath(a.json)))), vid + e))), None)
    out = a.out or os.path.join(root, 'media/out', f'raw_{vid}.mp4')
    if shutil.disk_usage(root).free < 2 * 1024**3:
        raise SystemExit('디스크 여유 2GB 미만: ffmpeg가 조용히 깨진 파일을 낸다. 먼저 비운다')
    tmp = tempfile.mkdtemp(prefix='raw_')
    parts = []
    fit = (f'scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:black,'
           f'setsar=1,fps={FPS},format=yuv420p')
    for i, c in enumerate(sorted(d['clips'], key=lambda c: c['ref_in'])):
        p = os.path.join(tmp, f'{i:02d}.mp4')
        dur = c['ref_out'] - c['ref_in']
        src = c.get('src_file')
        if src and not os.path.isabs(src):
            src = os.path.join(root, src)
        if c.get('found') and src and os.path.exists(src):
            sp = float(c.get('speed') or 1)
            s_in = float(c['src_in'])
            s_len = float(c.get('src_out', s_in + dur * sp)) - s_in
            if c.get('freeze'):   # 정지화면+스포트라이트는 편집자 효과: 원본만 보기에서는 원본이 그대로 흐른다
                sp, s_len = 1.0, dur
            vf = f'setpts=PTS/{sp},' if sp != 1 else ''
            af = (f'atempo={sp},' if sp >= 0.5 else f'atempo=0.5,atempo={sp / 0.5:.3f},') if sp != 1 else ''
            run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-ss', str(s_in), '-t', str(s_len), '-i', src,
                 '-f', 'lavfi', '-t', str(s_len / sp), '-i', 'anullsrc=r=44100:cl=stereo',
                 '-filter_complex', f'[0:v]{vf}{fit}[v];[0:a]{af}aresample=44100,aformat=channel_layouts=stereo[a0];'
                 f'[a0][1:a]amix=inputs=2:duration=longest:normalize=0[a]',
                 '-map', '[v]', '-map', '[a]', '-t', str(s_len / sp), '-c:v', 'libx264', '-crf', '20',
                 '-c:a', 'aac', '-ar', '44100', p])
            if subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'a', '-show_entries', 'stream=index',
                               '-of', 'csv=p=0', p], capture_output=True, text=True).stdout.strip() == '':
                raise SystemExit(f'소리 없음: {p}')
        else:
            run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-ss', str(c['ref_in']), '-t', str(dur), '-i', ref,
                 '-f', 'lavfi', '-t', str(dur), '-i', 'anullsrc=r=44100:cl=stereo',
                 '-filter_complex', f'[0:v]hue=s=0,{fit}[v]', '-map', '[v]', '-map', '1:a', '-t', str(dur),
                 '-c:v', 'libx264', '-crf', '20', '-c:a', 'aac', '-ar', '44100', p])
        parts.append(p)
    lst = os.path.join(tmp, 'list.txt')
    open(lst, 'w').write(''.join(f"file '{p}'\n" for p in parts))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', lst,
         '-c:v', 'libx264', '-crf', '20', '-c:a', 'aac', '-ar', '44100', out])
    shutil.rmtree(tmp, ignore_errors=True)  # 컷 조각을 남기면 여러 편 돌릴 때 디스크가 찬다
    n_found = sum(1 for c in d['clips'] if c.get('found'))
    print(f'{out} 컷 {len(d["clips"])}개 중 원본 {n_found}개')


if __name__ == '__main__':
    main()
