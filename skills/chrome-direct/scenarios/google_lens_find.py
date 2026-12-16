#!/usr/bin/env python3
"""화면 캡처를 구글 렌즈에 올려 틱톡·유튜브 등 원본 후보 링크를 뽑는다(읽기 전용).
쓰는 법: python3 google_lens_find.py 캡처.jpg [...] [--profile "Profile 1"]
"""
import argparse, json, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import chromectl as c

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('images', nargs='+'); p.add_argument('--profile', default='Profile 1')
a = p.parse_args()
found = 0
for img in a.images:
    t = c.new_tab('https://www.google.com/imghp?hl=en', profile=a.profile)
    try:
        time.sleep(3)
        c.run_js(t, "(()=>{const b=document.querySelector('[aria-label*=\"Search by image\"]'); if(b){b.click(); return 1} return 0})()")
        time.sleep(2)
        c.upload_file(t, img, 'input[type=file]', 0, mime='image/jpeg')
        time.sleep(10)
        r = c.js_json(t, "return [...document.querySelectorAll('a[href]')].map(a=>[a.href,(a.innerText||a.getAttribute('aria-label')||'').slice(0,90)]).filter(h=>/tiktok|youtube|instagram|facebook|kwai|reddit|douyin/.test(h[0])&&!/google\\.com\\//.test(h[0])).slice(0,30)")
        print('##', img)
        print(json.dumps(r, ensure_ascii=False))
        found += len(r or [])
    finally:
        c.close_tab(t)
print('RESULT: OK %d' % found if found else 'RESULT: NOT_FOUND')
