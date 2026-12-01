"""참고 영상 자막을 잰 크기(w,h) 그대로 그린다. 글꼴·색·테두리·박스는 참고 프레임을 확대해 보고 정한 값.
style 종류(동물사전 채널에서 확인, 2026-12-02 앵무새 편):
- box      : 검정 박스 + 흰 고딕(프리텐다드 SemiBold). color로 글자색(빨강·노랑) 바꿈
- stroke   : 박스 없음, 굵은 고딕(프리텐다드 ExtraBold) + 두꺼운 검정 테두리(높이의 8.5%)
- yellowhand: 연성체 손글씨, 연노랑 + 검정 테두리
- pinkhand : 연성체, 위 흰색→아래 분홍 그라데이션, 얇은 검붉은 테두리, 검은 그림자
- boxhand  : 검정 박스 + 연성체 하늘색
- pinkglow : 얇은 고딕, 연분홍 글자 + 진분홍 번짐
- starpink : 분홍 글자 + 흰 테두리 + 분홍 번짐
"""
import os
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FD = os.path.expanduser('~/Library/Fonts/')
CAND = os.path.expanduser('~/programming/vibecoding/쇼츠/assets/fonts_cand/')
FONTS = {
    'semibold': FD + 'Pretendard-SemiBold.otf', 'xbold': FD + 'Pretendard-ExtraBold.otf',
    'medium': FD + 'Pretendard-Medium.otf', 'yeonsung': CAND + 'YeonSung-Regular.ttf',
    'gmarket': CAND + 'GmarketSansTTFBold.ttf', 'bold': FD + 'Pretendard-Bold.otf', 'black': FD + 'Pretendard-Black.otf',
    'jua': FD + 'Jua-Regular.ttf', 'blackhan': CAND + 'BlackHanSans-Regular.ttf',
}
STYLE = {
    'box': dict(font='semibold', color='#ffffff', box=True, ink=0.62),
    'stroke': dict(font='xbold', color='#ffffff', sw=0.085, ink=0.83),
    'yellowhand': dict(font='yeonsung', color='#faf6a2', sw=0.08, ink=0.84),
    'pinkhand': dict(font='yeonsung', color='grad:#ffffff:#ff8fb2', sw=0.035, swc='#5a1a1a', shadow=0.07, ink=0.8),
    'boxhand': dict(font='yeonsung', color='#91fbfa', box=True, ink=0.66),
    'pinkglow': dict(font='medium', color='#ffe6ee', sw=0.03, swc='#c8184d', glow=('#d01850', 0.12), ink=0.74),
    'boxt': dict(font='semibold', color='#ffffff', box=True, boxa=175, ink=0.62),  # 반투명 검정 박스(동물사전 '물어!!!')
    'sub': dict(font='bold', color='#ffffff', sw=0.07, ink=0.8, shadow=0.05),  # 동물사전 해설 자막: 흰 굵은 고딕+얇은 검정 테두리+부드러운 그림자(박스 없음)
    'subpink': dict(font='xbold', color='grad:#ffffff:#ff8fb2', sw=0.07, swc='#8a1e3a', shadow=0.05, ink=0.8),
    'starpink': dict(font='semibold', color='#ff6fa8', sw=0.05, swc='#ffffff', glow=('#ff4a90', 0.12), ink=0.8),
}


def _font(path, text, ink_h, max_w):
    d = ImageDraw.Draw(Image.new('L', (8, 8)))
    size = max(8, int(ink_h * 1.4))
    while size > 8:
        f = ImageFont.truetype(path, size)
        b = d.textbbox((0, 0), text, font=f)
        if b[3] - b[1] <= ink_h and b[2] - b[0] <= max_w:
            return f, b
        size -= 1
    f = ImageFont.truetype(path, size)
    return f, d.textbbox((0, 0), text, font=f)


def render(text, style, w, h, color=None):
    """크기 w×h RGBA 그림. 글자는 가운데."""
    st = dict(STYLE[style])
    if color:
        st['color'] = color
    img = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    sw = int(round(st.get('sw', 0) * h))
    if st.get('box'):
        ImageDraw.Draw(img).rectangle([0, 0, w - 1, h - 1], fill=(0, 0, 0, 255))
        f, b = _font(FONTS[st['font']], text, int(h * st['ink']), w - int(h * 0.3))
    else:
        f, b = _font(FONTS[st['font']], text, h - 2 * sw - 2, w - 2 * sw - 2)
    tx = (w - (b[2] - b[0])) // 2 - b[0]
    ty = (h - (b[3] - b[1])) // 2 - b[1]
    if st.get('glow'):
        gc, gr = st['glow']
        g = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(g).text((tx, ty), text, font=f, fill=gc, stroke_width=sw + 3, stroke_fill=gc)
        img = Image.alpha_composite(img, g.filter(ImageFilter.GaussianBlur(gr * h)))
    if st.get('shadow'):
        g = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(g).text((tx, ty), text, font=f, fill=(0, 0, 0, 200), stroke_width=sw + 3, stroke_fill=(0, 0, 0, 200))
        img = Image.alpha_composite(img, g.filter(ImageFilter.GaussianBlur(st['shadow'] * h)))
    swc = st.get('swc', '#000000')
    if not st.get('box') and style == 'stroke':  # 테두리 바깥 회색 번짐 1~2px
        g = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(g).text((tx, ty), text, font=f, fill=(40, 40, 40, 160), stroke_width=sw + 1, stroke_fill=(40, 40, 40, 160))
        img = Image.alpha_composite(img, g.filter(ImageFilter.GaussianBlur(1.5)))
    col = st['color']
    if col.startswith('grad:'):
        _, c0, c1 = col.split(':')
        lay = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(lay).text((tx, ty), text, font=f, fill=swc, stroke_width=sw, stroke_fill=swc)
        img = Image.alpha_composite(img, lay)
        m = Image.new('L', (w, h), 0)
        ImageDraw.Draw(m).text((tx, ty), text, font=f, fill=255)
        a0 = tuple(int(c0[i:i + 2], 16) for i in (1, 3, 5)); a1 = tuple(int(c1[i:i + 2], 16) for i in (1, 3, 5))
        top, bot = ty + b[1], ty + b[3]
        grad = Image.new('RGBA', (w, h))
        gd = ImageDraw.Draw(grad)
        for yy in range(h):
            k = min(1, max(0, (yy - top) / max(1, bot - top)))
            gd.line([(0, yy), (w, yy)], fill=tuple(int(a0[i] + (a1[i] - a0[i]) * k) for i in range(3)) + (255,))
        img.paste(grad, (0, 0), m)
    else:
        ImageDraw.Draw(img).text((tx, ty), text, font=f, fill=col, stroke_width=sw, stroke_fill=swc)
    return img


class _SpDraw(ImageDraw.ImageDraw):
    """글자 사이 간격(ls px)을 더하는 Draw. render_p(ls=...)용(새 키, 기존 동작 그대로)."""
    def __init__(self, im, ls):
        super().__init__(im)
        self.ls = ls

    def text(self, xy, text, font=None, **kw):
        x, y = xy
        for ch in text:
            super().text((x, y), ch, font=font, **kw)
            x += super().textlength(ch, font=font) + self.ls

    def textbbox(self, xy, text, font=None, **kw):
        b = super().textbbox(xy, text, font=font, **kw)
        return (b[0], b[1], int(round(b[2] + self.ls * (len(text) - 1))), b[3])


def render_p(text, style, size, sw, font=None, color=None, box=None, pad=None, ls=0):
    """크기를 직접 정해 그린다(fit_texts.py가 참고 프레임과 맞대어 고른 값).
    box=(w,h)면 그 크기 검정 박스 가운데에 글자. pad=(dx,dy)는 박스 안 글자 위치 보정."""
    Draw = (lambda im: _SpDraw(im, ls)) if ls else ImageDraw.Draw
    st = dict(STYLE[style])
    if color:
        st['color'] = color
    f = ImageFont.truetype(FONTS[font or st['font']], int(size))
    d = Draw(Image.new('L', (8, 8)))
    b = d.textbbox((0, 0), text, font=f, stroke_width=sw)
    m = int(st['glow'][1] * size * 2.5) if st.get('glow') else (int(st['shadow'] * size * 2.5) if st.get('shadow') else 2)
    if box:
        w, h = box
    else:
        w, h = b[2] - b[0] + 2 * m, b[3] - b[1] + 2 * m
    img = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    if box:
        Draw(img).rectangle([0, 0, w - 1, h - 1], fill=(0, 0, 0, st.get('boxa', 255)))
    tx = (w - (b[2] - b[0])) // 2 - b[0] + (pad[0] if pad else 0)
    ty = (h - (b[3] - b[1])) // 2 - b[1] + (pad[1] if pad else 0)
    if st.get('glow'):
        gc, gr = st['glow']
        g = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        Draw(g).text((tx, ty), text, font=f, fill=gc, stroke_width=sw + 3, stroke_fill=gc)
        img = Image.alpha_composite(img, g.filter(ImageFilter.GaussianBlur(gr * size)))
    if st.get('shadow'):
        g = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        Draw(g).text((tx, ty), text, font=f, fill=(0, 0, 0, 200), stroke_width=sw + 3, stroke_fill=(0, 0, 0, 200))
        img = Image.alpha_composite(img, g.filter(ImageFilter.GaussianBlur(st['shadow'] * size)))
    swc = st.get('swc', '#000000')
    if style in ('stroke', 'yellowhand') and sw:
        g = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        Draw(g).text((tx, ty), text, font=f, fill=(40, 40, 40, 150), stroke_width=sw + 1, stroke_fill=(40, 40, 40, 150))
        img = Image.alpha_composite(img, g.filter(ImageFilter.GaussianBlur(1.2)))
    col = st['color']
    if col.startswith('grad:'):
        _, c0, c1 = col.split(':')
        lay = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        Draw(lay).text((tx, ty), text, font=f, fill=swc, stroke_width=sw, stroke_fill=swc)
        img = Image.alpha_composite(img, lay)
        mk = Image.new('L', (w, h), 0)
        Draw(mk).text((tx, ty), text, font=f, fill=255)
        a0 = tuple(int(c0[i:i + 2], 16) for i in (1, 3, 5)); a1 = tuple(int(c1[i:i + 2], 16) for i in (1, 3, 5))
        bb = d.textbbox((0, 0), text, font=f)
        top, bot = ty + bb[1], ty + bb[3]
        grad = Image.new('RGBA', (w, h))
        gd = Draw(grad)
        for yy in range(h):
            k = min(1, max(0, (yy - top) / max(1, bot - top)))
            gd.line([(0, yy), (w, yy)], fill=tuple(int(a0[i] + (a1[i] - a0[i]) * k) for i in range(3)) + (255,))
        img.paste(grad, (0, 0), mk)
    else:
        Draw(img).text((tx, ty), text, font=f, fill=col, stroke_width=sw, stroke_fill=swc)
    return img
