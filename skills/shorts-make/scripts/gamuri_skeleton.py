#!/usr/bin/env python3
"""가무리형 참고 영상 → 자막 뼈대 JSON(시각·위치·색)과 글자 읽기용 사진판을 만든다.
사용: gamuri_skeleton.py media/ref-gamuri/<ID>_hd.mp4 docs/ref-gamuri/sources/<ID>.texts.json  (원본 찾기 JSON과 따로 둔다. copy_gamuri.py가 <ID>.json 위에 .texts.json을 덮어 읽는다)
- measure_subs.py로 노랑·분홍(대사/해설)·청록(이름표) 덩어리를 프레임마다 잰다.
- 이름표(청록)와 시간이 겹치는 노랑·분홍 = 대사, 겹치지 않는 것 = 해설(**…**).
- JSON에 subs[], narr[] 를 쓴다(text는 빈칸 "" → 사진판(<ID>_subs.jpg)을 보고 채운다). 이미 있는 text는 보존한다.
"""
import sys, os, json, subprocess, tempfile
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
from measure_subs import frames, MASKS, bbox, segments, FPS, W, H
from fit_font import frame
from PIL import Image, ImageDraw


def main():
    ref, jp = sys.argv[1], sys.argv[2]
    d = json.load(open(jp)) if os.path.exists(jp) else {}
    prev = {s['t0']: s for s in d.get('subs', []) + d.get('narr', []) if s.get('text')}
    tmp = tempfile.mkdtemp(prefix='gsk_')
    mj = jp.replace('.texts.json', '.measure.json')
    if not os.path.exists(mj) or '--remeasure' in sys.argv:
        subprocess.run([sys.executable, os.path.join(os.path.dirname(__file__), 'measure_subs.py'), ref, '--out', mj], check=True, capture_output=True)
    seg = segments(mj)
    labels = [s for s in seg if s['kind'] == 'cyan']
    subs, narr = [], []
    for s in seg:
        if s['kind'] == 'cyan':
            continue
        tm = (s['t0'] + s['t1']) / 2
        fr = frame(ref, tm)
        r, g, b = (fr[:, :, c] for c in range(3))
        m = MASKS[s['kind']](r, g, b)
        x0, y0, x1, y1 = s['bbox']
        px = fr[y0:y1 + 1, x0:x1 + 1][m[y0:y1 + 1, x0:x1 + 1]]
        col = '#%02x%02x%02x' % tuple(int(v) for v in np.median(px, axis=0)) if len(px) else '#ecfa04'
        lab = next((l for l in labels if l['t0'] <= s['t1'] - 0.05 and l['t1'] >= s['t0'] + 0.05 and abs(l['bbox'][1] - y0) < 130), None)
        e = {'t0': s['t0'], 't1': s['t1'], 'bbox': s['bbox'], 'color': col, 'text': ''}
        if s.get('path'):
            e['path'] = s['path']
        o = next((v for k, v in prev.items() if abs(k - s['t0']) < 0.12), None)
        if o:
            e['text'] = o.get('text', ''); e['label'] = o.get('label', '')
        if lab:
            e['label'] = e.get('label', ''); e['label_bbox'] = lab['bbox']
            e['label_t0'] = lab['t0']; e['label_t1'] = lab['t1']
            subs.append(e)
        else:
            narr.append(e)
    d['subs'], d['narr'] = subs, narr
    json.dump(d, open(jp, 'w'), ensure_ascii=False, indent=1)
    # 사진판: 자막마다 가운데 프레임 한 장(글자 둘레 자름)
    items = [('s', i, e) for i, e in enumerate(subs)] + [('n', i, e) for i, e in enumerate(narr)]
    tiles = []
    for k, i, e in items:
        fr = frame(ref, (e['t0'] + e['t1']) / 2)
        x0, y0, x1, y1 = e['bbox']
        cy = (y0 + y1) // 2
        im = Image.fromarray(fr[max(0, cy - 100):cy + 80, 0:W].astype(np.uint8))
        ImageDraw.Draw(im).text((6, 4), f"{k}{i} {e['t0']}-{e['t1']}", fill=(255, 0, 0))
        tiles.append(im.resize((540, 90)))
    cols = 2
    rows = (len(tiles) + 1) // 2
    sheet = Image.new('RGB', (540 * cols, 90 * rows))
    for j, t in enumerate(tiles):
        sheet.paste(t, ((j % cols) * 540, (j // cols) * 90))
    out = jp.replace('.texts.json', '_subs.jpg').replace('.json', '_subs.jpg')
    sheet.save(out, quality=88)
    print(out, f'대사 {len(subs)} 해설 {len(narr)}')


if __name__ == '__main__':
    main()
