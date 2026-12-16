"""스튜디오 '시청자가 YouTube를 이용하는 시간' 색칸 읽기. 쓰는 법: python3 yt_audience_heat.py <handle,handle> [저장 폴더]
칸 168개(요일 7열×시 24행, KST)의 배경색을 heat_<handle>.json에 저장한다. 어두운 화면이라 밝을수록 시청자가 많다."""
import sys,os,time,json
sys.path.insert(0, os.path.expanduser('~/.claude/skills/chrome-direct')); sys.path.insert(0, os.path.expanduser('~/.claude/skills/chrome-direct/scenarios'))
import chromectl as c, yt_audience as y
JS = """const out=[];const walk=r=>{for(const e of r.querySelectorAll('*')){if(e.shadowRoot)walk(e.shadowRoot);const t=e.tagName.toLowerCase();if(/heatmap|activity|viewers-online|online/.test(t))out.push(e)}};walk(document);
const h=out[0];if(!h)return {none:[...new Set([...document.querySelectorAll('*')].map(e=>e.tagName.toLowerCase()).filter(t=>t.startsWith('yta-')))]};
const all=[];const w2=r=>{for(const e of r.querySelectorAll('*')){all.push(e);if(e.shadowRoot)w2(e.shadowRoot)}};w2(h.shadowRoot||h);
return {tags:out.map(e=>e.tagName),n:all.length,cells:all.filter(e=>{const b=e.getBoundingClientRect();return b.width>2&&b.height>2&&!e.children.length}).map(e=>{const b=e.getBoundingClientRect(),s=getComputedStyle(e);return [e.tagName,Math.round(b.x),Math.round(b.y),Math.round(b.width),Math.round(b.height),s.backgroundColor,s.fill,s.opacity,e.getAttribute('class')]})}"""
def read(h):
    ch=y.CH[h]; prof=y.PROF.get(h,'Profile 1')
    t=c.new_tab('https://www.youtube.com/channel_switcher?next=%2Faccount',prof)
    try:
        time.sleep(8)
        if not c.js_json(t,"const e=[...document.querySelectorAll('ytd-account-item-renderer')].find(x=>x.innerText.toLowerCase().includes('@%s'));if(!e)return '';e.click();return 1"%h.lower()): return 'nochan'
        time.sleep(8); c.goto(t,f'https://studio.youtube.com/channel/{ch}/videos/short'); time.sleep(10)
        for k in range(3):
            c.goto(t,f'https://studio.youtube.com/channel/{ch}/analytics/hub_overview'); time.sleep(12)
            if '시청자층' in (c.js_json(t,"return document.body.innerText") or ''): break
        c.js_json(t,"const L=[...document.querySelectorAll('a,button,[role=button],ytcp-button')].filter(e=>/^(모두 보기|See all)$/.test(e.innerText.trim()));if(L.length)L[L.length-1].click();return L.length")
        time.sleep(12)
        return c.js_json(t,JS)
    finally: c.close_tab(t)
for h in sys.argv[1].split(','):
    try: r=read(h)
    except Exception as e: r={'err':str(e)}
    json.dump(r,open(os.path.join(sys.argv[2] if len(sys.argv)>2 else '.','heat_%s.json'%h),'w')); print(h,json.dumps(r)[:1500],flush=True)
