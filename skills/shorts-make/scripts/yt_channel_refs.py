#!/usr/bin/env python3
"""새 채널 만들기 전 참고 채널 프사·배너·설명·키워드 모으기 (모델·크롬 없음, 12/09 きょうのどうぶつ).

  yt_channel_refs.py --out DIR 이름=UC... 이름=UC... ...
DIR/ref.json(제목·설명·키워드·구독자), DIR/ref/<이름>_av.jpg·_bn.jpg, DIR/avs.jpg·bns.jpg(한 장에 모은 판) → Read로 본다.
채널 ID는 yt-dlp --print "%(channel)s|%(channel_id)s" ytsearch40:<검색어> 로 찾는다.
"""
import argparse, json, os, re, subprocess
ap = argparse.ArgumentParser(); ap.add_argument('--out', required=True); ap.add_argument('chans', nargs='+'); a = ap.parse_args()
os.makedirs(a.out + '/ref', exist_ok=True); out = {}
for kv in a.chans:
    n, i = kv.split('=', 1)
    t = subprocess.run(['curl', '-sL', 'https://www.youtube.com/channel/' + i, '-H', 'Accept-Language: ja'], capture_output=True, text=True).stdout
    m = re.search(r'var ytInitialData = (\{.*?\});</script>', t); d = {}
    if m:
        j = json.loads(m.group(1)); md = j.get('metadata', {}).get('channelMetadataRenderer', {})
        d = {'title': md.get('title'), 'desc': md.get('description', '')[:400], 'keywords': md.get('keywords', '')[:300],
             'subs': re.findall(r'"content": ?"([^"]*(?:登録者|구독자|subscribers)[^"]*)"', json.dumps(j.get('header', {}), ensure_ascii=False))[:1]}
        av = (md.get('avatar', {}).get('thumbnails') or [{}])[0].get('url')
        if av: subprocess.run(['curl', '-sL', '-o', f'{a.out}/ref/{n}_av.jpg', av])
    b = re.search(r'"banner":\{"imageBannerViewModel":\{"image":\{"sources":\[\{"url":"([^"]+)"', t)
    if b: subprocess.run(['curl', '-sL', '-o', f'{a.out}/ref/{n}_bn.jpg', b.group(1).split('=')[0] + '=w1707'])
    out[n] = d
json.dump(out, open(a.out + '/ref.json', 'w'), ensure_ascii=False, indent=1)
sh = lambda c: subprocess.run(c, shell=True, cwd=a.out + '/ref')
sh(f"magick montage *_av.jpg -tile 6x -geometry 200x200+6+6 '{a.out}/avs.jpg'")
sh(f"ls *_bn.jpg >/dev/null 2>&1 && magick montage *_bn.jpg -tile 2x -geometry 800x450+6+6 '{a.out}/bns.jpg'")
print(json.dumps(out, ensure_ascii=False, indent=1)); print('RESULT: OK', a.out)
