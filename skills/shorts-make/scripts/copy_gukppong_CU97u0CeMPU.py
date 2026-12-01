"""대핫민국 CU97u0CeMPU 따라 만들기(원본을 못 찾아 참고 화면을 흑백으로 흐리게 깔고 제목 띠·구절 자막만 우리 것으로 얹는다).
글자 그림은 build_copy.py의 text_png·header_png를 그대로 쓴다(얇은 래퍼).
사용: python3 copy_gukppong_CU97u0CeMPU.py docs/ref-gukppong/sources/CU97u0CeMPU.json [--out media/out/copy_CU97u0CeMPU.mp4]
JSON 키: layout_schedule[](t0,t1,mode band|full), band(video_y0,video_y1), header.title[], texts[](t0,t1,text,cx,cy,color), subtitle_style(line_pitch, ink_h)
"""
import argparse, json, os, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_copy as bc

W, H, FPS = bc.W, bc.H, bc.FPS


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('json')
    ap.add_argument('--out')
    a = ap.parse_args()
    root = os.path.abspath(os.path.join(os.path.dirname(a.json), '..', '..', '..'))
    d = json.load(open(a.json))
    ref = os.path.join(root, d['ref_dir'], d['id'] + '_hd.mp4')
    out = a.out or os.path.join(root, 'media/out', f"copy_{d['id']}.mp4")
    total = d['dur']
    tmp = tempfile.mkdtemp(prefix='gk_')
    bands = [(s['t0'], s['t1']) for s in d['layout_schedule'] if s['mode'] == 'band']
    y0, y1 = d['band']['video_y0'], d['band']['video_y1']
    en = '+'.join(f'between(t,{a_},{b_})' for a_, b_ in bands)
    base = (f"scale={W}:{H}:flags=lanczos,hue=s=0,gblur=sigma=30,"
            f"drawbox=x=0:y=0:w={W}:h={y0}:color=black:t=fill:enable='{en}',"
            f"drawbox=x=0:y={y1}:w={W}:h={H - y1}:color=black:t=fill:enable='{en}',fps={FPS},format=yuv420p")
    st = d['subtitle_style']
    pitch, ink = st.get('line_pitch', 108), st.get('ink_h', 73)
    h_box = int(ink / 0.80) + 2
    items = []  # (png, t0, t1)
    hp = os.path.join(tmp, 'hd.png')
    bc.header_png({'band': {'y0': 0, 'y1': y0, 'fill': '#000000'},
                   'title': [{'text': l['text'], 'x': l['ink_x0'], 'y': l['ink_y0'], 'w': l['ink_x1'] - l['ink_x0'],
                              'h': l['ink_y1'] - l['ink_y0'], 'color': l['color']} for l in d['header']['title']]}, hp)
    for t0, t1 in bands:
        items.append((hp, t0, t1))
    for j, t in enumerate(d['texts']):
        lines = t['text'].split('\n')
        for i, s in enumerate(lines):
            cy = t['cy'] + (i - (len(lines) - 1) / 2) * pitch
            p = os.path.join(tmp, f'tx{j:02d}_{i}.png')
            bc.text_png({'text': s, 'y': int(cy - h_box / 2), 'h': h_box, 'color': t.get('color', '#ffffff'),
                         'stroke': '검정 ' + str(st.get('stroke_px', 6)) + 'px'}, p)
            items.append((p, t['t0'], t['t1']))
    inputs = ['-i', ref]
    fc = [f'[0:v]{base}[v0]']
    for k, (p, t0, t1) in enumerate(items):
        inputs += ['-i', p]
        fc.append(f"[v{k}][{k + 1}:v]overlay=0:0:enable='between(t,{t0:.3f},{t1 - 0.034:.3f})'[v{k + 1}]")
    script = os.path.join(tmp, 'fc.txt')
    open(script, 'w').write(';\n'.join(fc))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    r = subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', *inputs, '-/filter_complex', script,
                        '-map', f'[v{len(items)}]', '-map', '0:a', '-t', f'{total:.3f}', '-c:v', 'libx264', '-crf', '20',
                        '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k', out], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stderr[-1500:])
    print(out)


if __name__ == '__main__':
    main()
