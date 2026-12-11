#!/usr/bin/env python3
"""쿠팡 상품 페이지에서 제목·가격·상품 사진 주소를 읽는다(LLM 없이, chromectl 실제 크롬).
쓰기: python3 coupang_product.py <상품 URL> [URL ...]  → JSON {url: {url,title,prices,head,imgs}}
- 가격은 prices 앞쪽(판매가·할인가·와우가)을 head 글과 맞대 고른다. 검색 결과 페이지에는 가격이 안 보여 상품 페이지에서 읽는다(12/11 짐싸는 날 첫 편).
- 사진은 imgs의 thumbnail·coupangcdn 주소를 curl로 받는다(일부는 .jpg 이름에 PNG 내용).
- 파트너스 약관 읽기(https://partners.coupang.com/#help/terms)도 같은 방식(new_tab + document.body.innerText)으로 된다. 웹 가져오기는 403.
"""
import sys, json, time
sys.path.insert(0, '/Users/ram/.claude/skills/chrome-direct')
import chromectl as c
out = {}
for url in sys.argv[1:]:
    tab = c.new_tab(url)
    time.sleep(7)
    try:
        r = c.js_json(tab, r'''
window.scrollTo(0, 1200);
const t=document.body.innerText;
const title=(document.querySelector('h1, .prod-buy-header__title, [class*="ProductTitle"]')||{}).innerText;
const imgs=[...document.querySelectorAll('img')].map(i=>i.currentSrc||i.src||'').filter(s=>/thumbnail|image\d*\.coupangcdn/.test(s)&&!/icon|badge|logo/.test(s));
const prices=[...t.matchAll(/([0-9]{1,3}(?:,[0-9]{3})+|[0-9]{3,6})원/g)].slice(0,15).map(m=>m[0]);
const idx=t.indexOf('원'); 
return {url:location.href, title, prices, head:t.slice(0,2500), imgs:[...new Set(imgs)].slice(0,40)};
''')
    except Exception as e:
        r = {'err': str(e)}
    out[url] = r
    c.close_tab(tab)
    time.sleep(2)
print(json.dumps(out, ensure_ascii=False))
