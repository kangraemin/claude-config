"""어썸월드(awesome_world) 형식 복제: 위 검정 띠(로고+이탤릭 제목) + 가로 원본 크롭 칸 + 검정 둥근 박스 자막.
build_copy.py로 컷별 확대 크롭 화면을 만들고(place 고정값 사용, 원본 번인 자막은 JSON copy_src의 지운 파일 사용),
그 위에 띠·자막을 얹는다. 효과음·음악은 JSON sfx/bgm이 비면 원본 소리 그대로.
사용: python3 docs/ref-krabroad/copy_krabroad_aw.py docs/ref-krabroad/sources/<ID>.json [--out media/out/copy_<ID>.mp4]
JSON 키: copy_src[{min,max,file,base}] 원본 시각 범위별 지운 원본 파일, header.title[0], texts[{t0,t1,text,box_y0,box_y1,pad_x,corner,ink_h_first}]
"""
import argparse, copy, json, os, subprocess, sys, tempfile
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
BC = os.path.expanduser('~/.claude/skills/shorts-make/scripts/build_copy.py')
W, H = 1080, 1920
FONT = os.path.expanduser('~/Library/Fonts/Pretendard-SemiBold.otf')
if not os.path.exists(FONT):
    FONT = os.path.expanduser('~/Library/Fonts/Pretendard-SemiBold.otf')
SHEAR = 0.21


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(' '.join(map(str, cmd))[:300] + '\n' + r.stderr[-1500:])
    return r.stdout


def italic_text(txt, size, color=(255, 255, 255, 255)):
    f = ImageFont.truetype(FONT, size)
    d0 = ImageDraw.Draw(Image.new('L', (4, 4)))
    b = d0.textbbox((0, 0), txt, font=f)
    w, h = b[2] - b[0] + 40, b[3] - b[1] + 20
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((20 - b[0], 10 - b[1]), txt, font=f, fill=color)
    im = im.transform((w + int(h * SHEAR), h), Image.AFFINE, (1, SHEAR, -SHEAR * h, 0, 1, 0), Image.BICUBIC)
    bb = im.getbbox()
    return im.crop(bb)  # 잉크 범위만


def fit_size(txt, ink_w):
    lo, hi = 20, 200
    while lo < hi:
        mid = (lo + hi) // 2
        if italic_text(txt, mid).width < ink_w:
            lo = mid + 1
        else:
            hi = mid
    return lo


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('json')
    ap.add_argument('--out')
    ap.add_argument('--size', type=int, help='자막 글자 크기(기본: 첫 자막 잉크 폭 555에 맞춤)')
    a = ap.parse_args()
    d = json.load(open(a.json))
    vid = d['id']
    out = a.out or os.path.join(ROOT, 'media/out', f'copy_{vid}.mp4')
    tmp = tempfile.mkdtemp(prefix='awcopy_')
    # 1) 원본 번인 자막을 지운 파일로 갈아끼운 임시 JSON → build_copy
    t = copy.deepcopy(d)
    for c in t['clips']:
        for m in d.get('copy_src', []):
            if m['min'] <= c['src_in'] < m['max']:
                c['src_file'] = m['file']
                c['src_in'] = round(c['src_in'] - m['base'], 3)
                c['src_out'] = round(c['src_out'] - m['base'], 3)
                break
    for k in ('header', 'texts', 'list'):
        t.pop(k, None)
    t['source_gain_db'] = d.get('source_gain_db', 0)
    tj = os.path.join(os.path.dirname(os.path.abspath(a.json)), f'_tmp_{vid}_copy.json')
    json.dump(t, open(tj, 'w'), ensure_ascii=False)
    base = os.path.join(tmp, 'base.mp4')
    try:
        run([sys.executable, BC, tj, '--out', base])
    finally:
        os.replace(tj, os.path.join(tmp, 'tmp.json'))
    # 2) 띠(검정 + 로고 + 제목)
    hd = d['header']
    band = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(band).rectangle([0, 0, W, hd['band']['y1']], fill=(0, 0, 0, 255))
    lg = hd['logo']
    ref = os.path.join(ROOT, d['ref_dir'], vid + '_hd.mp4')
    run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-ss', '3', '-i', ref, '-frames:v', '1', os.path.join(tmp, 'rf.png')])
    rf = Image.open(os.path.join(tmp, 'rf.png')).convert('RGB')
    k = rf.width / 360
    crop = rf.crop((int(163 * k), int(11 * k), int(197 * k), int(64 * k)))
    crop = crop.resize((crop.width * 3, crop.height * 3), Image.LANCZOS)  # 360px 기준 ×3
    lum = crop.convert('L').point(lambda v: min(255, max(0, (v - 40) * 255 // 150)))  # 검정 바탕 위 흰 로고만 남김
    logo = Image.new('RGBA', crop.size, (255, 255, 255, 0))
    logo.putalpha(lum)
    band.alpha_composite(logo, (int(163 * 3), int(11 * 3)))
    tt = hd['title'][0]
    size = fit_size(tt['text'], tt['ink_x1'] - tt['ink_x0'])
    ti = italic_text(tt['text'], size)
    band.alpha_composite(ti, (tt['ink_x0'], tt['ink_y0']))
    band.save(os.path.join(tmp, 'band.png'))
    # 3) 자막 박스
    texts = d['texts']
    fs = a.size or fit_size(texts[0]['text'], 555)
    ins, fc, last = ['-i', base, '-i', os.path.join(tmp, 'band.png')], ['[0:v][1:v]overlay=0:0[v0]'], '[v0]'
    for j, x in enumerate(texts):
        ti = italic_text(x['text'], fs)
        pad = x.get('pad_x', 27)
        bw, bh = ti.width + 2 * pad, x['box_y1'] - x['box_y0']
        im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        dr = ImageDraw.Draw(im)
        bx0 = (W - bw) // 2
        dr.rounded_rectangle([bx0, x['box_y0'], bx0 + bw, x['box_y1']], radius=x.get('corner', 18), fill=(0, 0, 0, 255))
        im.alpha_composite(ti, (bx0 + pad, x['box_y0'] + (bh - ti.height) // 2 + x.get('dy', 0)))
        p = os.path.join(tmp, f'tx{j}.png')
        im.save(p)
        ins += ['-i', p]
        fc.append(f"{last}[{j + 2}:v]overlay=0:0:enable='between(t,{x['t0']:.3f},{x['t1']:.3f})'[v{j + 1}]")
        last = f'[v{j + 1}]'
    fp = os.path.join(tmp, 'fc.txt')
    open(fp, 'w').write(';\n'.join(fc))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    run(['ffmpeg', '-nostdin', '-v', 'error', '-y', *ins, '-/filter_complex', fp, '-map', last, '-map', '0:a',
         '-c:v', 'libx264', '-crf', '18', '-pix_fmt', 'yuv420p', '-c:a', 'copy', '-t', str(d['dur']), out])
    print(out, '글자 크기', fs)


if __name__ == '__main__':
    main()
