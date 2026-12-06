#!/usr/bin/env python3
"""GA 아침 리포트를 웹 한 장으로 만든다(사용자 11/10 "캘린더처럼 별개의 웹으로", "좀 보기 편하게 제발").

사용: python3 build.py [--out DIR]
- 읽는 것: ~/.cache/ga-daily/<날짜>.txt(ga_daily_report.py가 쓰는 텔레그램 본문), live.txt·live.json(갱신 버튼 판).
- 하루 = 0시~다음 날 0시. 아침 리포트는 어제 하루치, '지금' 판은 오늘 0시~갱신 누른 시각.
- 쓰는 것: DIR/index.html, DIR/live.json. 배포는 sync.sh.
"""
import argparse
import datetime as dt
import html
import json
import re
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import ga_daily_report as G  # short()·channel(): 리포트와 같은 이름·같은 길 구분

SRC = Path.home() / '.cache/ga-daily'
KW = SRC / 'gsc-kw.json'
TAIL = {'전부 0인 곳', '참고', '거의 안 들어온 곳'}


def parse(text):
    """본문을 {title, top:[{t,items}], svcs:[{name, blocks:[{t,items}]}], tail:[{t,items}]}로."""
    L = text.split('\n')
    doc = {'title': L[0].strip(), 'top': [], 'svcs': [], 'tail': [], 'shorts': []}
    cur, where = None, 'top'
    for l in L[1:]:
        s = l.rstrip()
        if not s:
            continue
        if s.startswith('[') and s.endswith(']'):
            where = 'svc'
            doc['svcs'].append({'name': s[1:-1], 'blocks': []})
            cur = None
        elif s.startswith('- '):
            if cur is None:
                cur = {'t': '', 'items': []}
                (doc['svcs'][-1]['blocks'] if where == 'svc' else doc[where]).append(cur)
            cur['items'].append(s[2:])
        elif s.startswith('쇼츠 '):  # 쇼츠 채널별 통계(12/05 사용자 "ga-report ㅇㄷ" — 웹에 안 보였음)
            where = 'shorts'
            cur = {'t': s[3:], 'items': []}
            doc['shorts'].append(cur)
            continue
        else:
            if s in TAIL:
                where = 'tail'
            cur = {'t': s, 'items': []}
            (doc['svcs'][-1]['blocks'] if where == 'svc' else doc[where]).append(cur)
    return doc


def num(s):
    m = re.search(r'([\d,]+)', s or '')
    return int(m.group(1).replace(',', '')) if m else None


def summary(svc):
    """카드 앞면 숫자: 웹 어제·평소·머문 방문·30일, 토스 어제·30일."""
    b = {x['t']: x['items'] for x in svc['blocks']}
    web, toss = b.get('웹', []), b.get('토스', [])
    out = {}
    for it in web:
        if it.startswith('어제'):
            out['web'] = num(it)
            m = re.search(r'평소 ([\d,]+)', it)
            out['web_usual'] = num(m.group(1)) if m else None
        elif it.startswith('실제로 머문'):
            out['eng'] = num(it)
            m = re.search(r'평소 ([\d,]+)', it)
            out['eng_usual'] = num(m.group(1)) if m else None
        elif it.startswith('최근 30일'):
            out['web30'] = num(it.split('일', 1)[1])
    for it in toss:
        if it.startswith('어제'):
            out['toss'] = num(it)
        elif it.startswith('최근 30일'):
            out['toss30'] = num(it.split('일', 1)[1])
    return out


def sources(key):
    """<날짜>-detail.txt의 '유입:' 줄 → {서비스: {길: 방문수}}. 적힌 것 밖은 '그 밖'(세션 합 - 적힌 합)."""
    f = SRC / f'{key}-detail.txt'
    if not f.exists():
        return {}
    out = {}
    for sec in f.read_text().split('\n\n'):
        L = sec.strip().split('\n')
        if not L or not L[0].startswith('📊 '):
            continue
        name = G.short(L[0][2:].strip())
        tot = next((num(m.group(1)) for l in L if (m := re.search(r'세션 ([\d,]+)', l))), None)
        line = next((l[4:] for l in L if l.startswith('유입: ')), '')
        by = {}
        for part in line.split(', '):
            m = re.match(r'(.+) (\d+)$', part.strip())
            if m:
                c = G.channel(m.group(1))
                by[c] = by.get(c, 0) + int(m.group(2))
        if tot and tot > sum(by.values()):
            by['그 밖'] = tot - sum(by.values())
        if by:
            out[name] = by
    return out


def gsc():
    """모든 <날짜>-detail.txt의 '🔎 <서비스> 구글 검색' 칸 → {서비스: {날짜: 구글 노출}}. 서치콘솔은 2~3일 늦어 리포트 날짜가 아니라 적힌 날짜로 둔다."""
    out = {}
    for f in sorted(SRC.glob('20[0-9][0-9]-[0-9][0-9]-[0-9][0-9]-detail.txt')):
        fy, fm = int(f.stem[:4]), int(f.stem[5:7])
        for sec in f.read_text().split('\n\n'):
            L = sec.strip().split('\n')
            if not L or not L[0].startswith('🔎 ') or ' 구글 검색' not in L[0]:
                continue
            name = G.short(L[0][2:].split(' 구글 검색')[0].strip())
            for l in L:
                m = re.search(r'구글 검색 (\d+)/(\d+) 하루: 노출 ([\d,]+)(?: \(전날 ([\d,]+)\))?', l)
                if not m:
                    continue
                d = dt.date(fy - (int(m.group(1)) > fm), int(m.group(1)), int(m.group(2)))
                o = out.setdefault(name, {})
                o[d.isoformat()] = num(m.group(3))  # 나중 리포트 값이 더 정확하다
                if m.group(4) is not None:
                    o.setdefault((d - dt.timedelta(days=1)).isoformat(), num(m.group(4)))
    return out


def load():
    days = []
    for f in sorted(SRC.glob('20[0-9][0-9]-[0-9][0-9]-[0-9][0-9].txt'), reverse=True):
        d = dt.date.fromisoformat(f.stem)
        if d >= dt.date.today():  # 오늘 날짜 파일은 갱신 판이 쓴 하루 중간 값이라 '지금'으로만 보인다
            continue
        doc = parse(f.read_text())
        days.append({'key': f.stem, 'label': f'{d.month}/{d.day} ({"월화수목금토일"[d.weekday()]})',
                     'range': f'{d.month}/{d.day} 0시 ~ {(d + dt.timedelta(days=1)).month}/{(d + dt.timedelta(days=1)).day} 0시',
                     'doc': doc, 'sum': [summary(s) for s in doc['svcs']], 'src': sources(f.stem)})
    live = None
    lj, lt = SRC / 'live.json', SRC / 'live.txt'
    if lj.exists() and lt.exists():
        meta = json.loads(lj.read_text())
        at = dt.datetime.fromtimestamp(meta['at'] / 1000)
        if at.date() != dt.date.today():  # 어제 누른 판은 그날 날짜 칸(확정판)이 대신한다
            return days, None
        # 0시~아침판 전에 눌러도 오늘 0시~누른 시각 칸을 보인다. 어제 하루치는 sync.sh가 어제 날짜 칸에 따로 채운다
        # (사용자 11/13 "05:36에 눌렀으면 오늘 0시부터 5시간가량 데이터랑 목요일 거랑 있어야 하는 거 아냐").
        doc = parse(lt.read_text().replace('- 어제 ', '- 오늘 '))
        doc['top'] = [b for b in doc['top'] if b['t'] not in ('나빠진 것', '좋아진 것')]  # 하루가 안 끝나 평소와 견주면 다 나빠 보인다
        live = {'key': 'live', 'label': '지금', 'range': f'{at.month}/{at.day} 0시 ~ {at:%H:%M}', 'doc': doc,
                'sum': [summary({'blocks': [{'t': b['t'], 'items': [i.replace('오늘 ', '어제 ', 1) for i in b['items']]} for b in s['blocks']]}) for s in doc['svcs']],
                'at': meta['at'], 'rt': meta.get('rt')}
    return days, live


PAGE = r'''<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1">
<title>방문 리포트</title>
<style>
:root{--bg:#fff;--ink:#16181d;--sub:#555b66;--line:#eceef1;--soft:#f4f5f7;--bar:#c9ced6;--up:#d6302a;--down:#2860d8;--avg:#e5322d}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#121417;--ink:#eef0f3;--sub:#9aa2ad;--line:#262a30;--soft:#1c1f24;--bar:#454b55;--up:#ff6b5f;--down:#6d97ff;--avg:#ff6b5f}}
:root[data-theme=dark]{--bg:#121417;--ink:#eef0f3;--sub:#9aa2ad;--line:#262a30;--soft:#1c1f24;--bar:#454b55;--up:#ff6b5f;--down:#6d97ff;--avg:#ff6b5f}
*{box-sizing:border-box}html{touch-action:manipulation;-webkit-text-size-adjust:100%}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.45 -apple-system,BlinkMacSystemFont,"Apple SD Gothic Neo","Pretendard",sans-serif;-webkit-font-smoothing:antialiased}
.wrap{max-width:640px;margin:0 auto;padding:12px 16px 48px}
button{font:inherit;color:inherit;background:none;border:0;cursor:pointer;min-height:44px}
.head{display:flex;justify-content:space-between;align-items:center}
h1{font-size:20px;font-weight:700;margin:0}
.ref{border:1px solid var(--line);border-radius:10px;padding:0 12px;font-size:13px;color:var(--sub)}
.ref:disabled{opacity:.5}
.seg{display:flex;background:var(--soft);border-radius:10px;padding:3px;margin:10px 0 4px}
.seg button{flex:1;min-height:38px;border-radius:8px;font-size:13px;color:var(--sub)}
.seg button.on{background:var(--bg);color:var(--ink);font-weight:600;box-shadow:0 0 0 1px var(--line)}
.nav{display:flex;align-items:center;justify-content:space-between}
.nav button{width:44px;font-size:20px;color:var(--sub)}.nav button:disabled{opacity:.25}
.nav span{font-size:15px;font-weight:600;text-align:center}
.pk{position:relative;flex:1;display:flex;justify-content:center;cursor:pointer}.pk span{border-bottom:1px dashed var(--sub)}.pk input{font-size:16px;position:absolute;inset:0;width:100%;height:100%;opacity:0;cursor:pointer;border:0;padding:0}
.msg{font-size:13px;color:var(--sub);margin:0;min-height:0}
.sum{padding:8px 0 4px}
.sum .lb{font-size:13px;color:var(--sub)}
.sum .big{font-size:28px;font-weight:700;line-height:1.2}
.chg{font-size:13px;color:var(--sub)}.up{color:var(--up)}.down{color:var(--down)}
.chart{display:block;width:100%;height:auto;margin:8px 0 0}
.chart text{font-size:13px;fill:var(--sub)}
.leg{display:flex;align-items:center;justify-content:flex-end;gap:6px;font-size:13px;font-weight:600;color:var(--avg);margin:10px 0 -2px}
.src{margin:18px 0 4px}.src h2{font-size:15px;font-weight:600;margin:0 0 2px}.src .lb{font-size:13px;color:var(--sub);margin-bottom:6px}
.sr{display:grid;grid-template-columns:96px 1fr 92px;align-items:center;gap:10px;min-height:30px}
.sr .k{font-size:14px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.sr .b{height:12px;border-radius:3px;background:var(--soft)}
.sr .b i{display:block;height:100%;border-radius:3px;background:var(--ink)}.sr .n{text-align:right;font-size:14px;white-space:nowrap}.sr .n b{font-weight:600}.sr .n span{color:var(--sub);font-size:13px;margin-left:4px}
.sort{display:flex;gap:6px;margin:18px 0 10px}.sort[hidden]{display:none}
.sort button{min-height:34px;padding:0 12px;border-radius:17px;border:1px solid var(--line);font-size:13px;color:var(--sub)}
.sort button.on{border-color:var(--ink);color:var(--ink);font-weight:600}
.list{margin:0;padding:0;list-style:none}
.row{display:grid;grid-template-columns:1fr 12px;align-items:center;gap:10px;min-height:56px;padding:6px 8px;margin:0 -8px;border-bottom:1px solid var(--line);border-radius:10px;cursor:pointer;-webkit-tap-highlight-color:transparent}
.row:hover,.row:active{background:var(--soft)}
.row .ln{display:grid;grid-template-columns:1fr 64px 120px;align-items:center;gap:10px;min-height:40px}
.row .ln+.ln{margin-top:10px;padding-top:10px;border-top:1px dashed var(--line)}  /* 사용자 11/11 "구글 검색 노출이랑 방문자 수 너무 딱 붙어 있어서 패딩 좀" */
.yr{grid-template-columns:1fr auto 12px}
.yr .yv{text-align:right}
.yr .yv .ds{text-align:right}
#cap,#tip{display:none!important}  /* 12/06 사용자 "이런 텍스트 빼라": 목록 위 설명 문장 전부 숨김 */
.row .go{color:var(--sub);font-size:20px;line-height:1;text-align:right}
.cw{position:relative;padding-top:30px}.cw,.cw .chart{touch-action:manipulation;cursor:crosshair;-webkit-user-select:none;user-select:none;-webkit-tap-highlight-color:transparent}.chart .cur{stroke:var(--sub);stroke-width:1;stroke-dasharray:2 2}
.tt{position:absolute;top:0;background:var(--ink);color:var(--bg);font-size:14px;font-weight:600;padding:4px 10px;border-radius:8px;white-space:nowrap;pointer-events:none}
.tip{font-size:13px;color:var(--sub);margin:0 0 12px}
.cap{font-size:15px;font-weight:600;margin:0 0 6px}
.gh{list-style:none;font-size:13px;font-weight:700;color:#334155;background:#eef1f5;padding:5px 10px;margin:22px -8px 2px;border-radius:6px}  /* 12/06 "색깔이 똑같으니까 구분이 안 됨": 구분 줄은 옅은 회색 얇은 띠(12/06 "너무 두껍고 못생김") */
.row .nm{font-size:15px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.row .ds{font-size:13px;color:var(--sub);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.row .v{text-align:right;font-size:17px;font-weight:600;line-height:1.2}
.row .c{text-align:right;font-size:13px}
.spark{width:64px;height:24px;display:block}
.spark polyline{fill:none;stroke:var(--sub);stroke-width:1.5}
.spark circle{fill:var(--ink)}
.notes{margin:16px 0 0}
.notes h2,.det h2{font-size:15px;font-weight:600;margin:16px 0 4px}
.notes ul,.det ul{margin:0;padding-left:18px;font-size:15px}.notes li,.det li{margin:2px 0}
details{margin:12px 0 0;border-top:1px solid var(--line);padding-top:8px}
summary{cursor:pointer;font-size:15px;font-weight:600;min-height:32px;padding-top:6px}
details ul{margin:6px 0;padding-left:18px}
.back{font-size:15px;color:var(--sub);padding:0}
table{width:100%;border-collapse:collapse;font-size:13px;margin-top:4px}
.kwtab{display:flex;gap:6px;margin:6px 0}.kwtab button{border:1px solid var(--line);background:none;color:var(--sub);border-radius:14px;padding:3px 10px;font-size:13px}.kwtab button.on{background:var(--ink);color:var(--bg);border-color:var(--ink)}
.kwt td:first-child{word-break:break-all}.kwt td:not(:first-child),.kwt th:not(:first-child){text-align:right;white-space:nowrap}
.kwr{display:grid;grid-template-columns:1fr 64px 92px;gap:8px;align-items:center;padding:7px 0;border-bottom:1px solid var(--line)}.kwr .q{font-size:14px;word-break:break-all}.kwr .n{text-align:right;font-size:13px}.kwr .n span{display:block;color:var(--sub);font-size:12px;white-space:nowrap}.kwr .n span.up{color:var(--up)}.kwr .n span.down{color:var(--down)}
td,th{text-align:right;padding:7px 2px;border-bottom:1px solid var(--line)}td:first-child,th:first-child{text-align:left}th{color:var(--sub);font-weight:400}
.vtab th{white-space:nowrap}.vtab td:first-child{white-space:nowrap}.vtab td.vt{text-align:left;word-break:break-all}.vtab td.vt a{color:inherit;text-decoration:none}.vtab .s{display:block;color:var(--sub);font-size:12px}
</style></head><body><div class="wrap">
<div class="head"><h1>방문 리포트</h1><button class="ref" id="refresh">지금 숫자로 갱신</button></div>
<p class="msg" id="msg"></p>
<div id="main">
<div class="seg" id="tab"><button data-t="web" class="on">웹</button><button data-t="yt">유튜브</button></div>
<div class="seg" id="mode"><button data-m="d" class="on">하루</button><button data-m="7">7일</button><button data-m="30">30일</button></div>
<div class="nav" id="nav"><button id="prev" aria-label="이전">‹</button><label class="pk"><span id="when"></span><input type="date" id="pick" aria-label="날짜 고르기"></label><button id="next" aria-label="다음">›</button></div>
<div class="sum" id="sum"></div>
<div class="sort" id="sort"><button data-s="v" class="on">방문 많은 순</button><button data-s="up">늘어난 순</button><button data-s="down">줄어든 순</button></div>
<p class="cap" id="cap" hidden></p><p class="tip" id="tip" hidden></p>
<ul class="list" id="list"></ul>
<div id="notes" class="notes"></div><div id="zero"></div>
</div>
<div id="det" class="det" hidden></div>
</div>
<script>
const D=__DATA__;const TIP0=document.getElementById('tip').innerHTML;const LIVE_AT=__LIVEAT__;
const $=s=>document.getElementById(s);const esc=s=>String(s).replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'})[c]);
const f=n=>n==null?'-':Math.round(n).toLocaleString('ko-KR');
const fa=n=>n!=null&&n<10&&n%1?(Math.round(n*10)/10).toString():f(n);
const days=(D.live?[D.live]:[]).concat(D.days);           // 최근 → 예전, 하루 탐색용
const full=D.days.slice().reverse();
const today=(()=>{const t=new Date(Date.now()+9*3600e3);return t.toISOString().slice(0,10)})();  // 한국 날짜                       // 예전 → 최근, 하루가 다 끝난 날만
const S={},order=[];
days.slice().reverse().forEach(k=>k.doc.svcs.forEach((sv,j)=>{const m=k.sum[j];if(!S[sv.name]){S[sv.name]={};order.push(sv.name)}S[sv.name][k.key]={web:m.web||0,eng:m.eng,toss:m.toss||0}}));
const useWeb={};order.forEach(n=>useWeb[n]=Object.values(S[n]).some(v=>v.web>0));
const val=(n,key)=>{const v=S[n][key];return v?(useWeb[n]?v.web:v.toss):null};
const webTot=key=>order.reduce((t,n)=>t+(useWeb[n]?(val(n,key)||0):0),0);
const sum=a=>{a=a.filter(x=>x!=null);return a.length?a.reduce((x,y)=>x+y,0):null};
const avg=a=>{a=a.filter(x=>x!=null);return a.length?a.reduce((x,y)=>x+y,0)/a.length:null};
function pc(a,b){if(a==null||b==null)return{t:'-',c:'',r:0};if(!b)return a?{t:'새로',c:'up',r:1e9}:{t:'-',c:'',r:0};const r=Math.round((a-b)/b*100);return{t:(r>0?'▲ ':r<0?'▼ ':'')+Math.abs(r)+'%',c:r>0?'up':r<0?'down':'',r}}
function spark(vs){const w=64,h=24,m=Math.max(...vs.map(v=>v||0),1),n=vs.length;if(n<2)return'';const pt=(v,i)=>[(i/(n-1)*(w-4)+2).toFixed(1),(h-3-(v||0)/m*(h-6)).toFixed(1)];
  const p=vs.map((v,i)=>pt(v,i).join(',')).join(' ');const [x,y]=pt(vs[n-1],n-1);return`<svg class="spark" viewBox="0 0 ${w} ${h}" aria-hidden="true"><polyline points="${p}"/><circle cx="${x}" cy="${y}" r="2"/></svg>`}
function chart(keys,vals,hi,u='명'){const W=340,H=150,B=20,n=vals.length,m=Math.max(...vals.map(v=>v||0),1);const top=Math.ceil(m/(m>100?50:10))*(m>100?50:10),L=Math.max(34,f(top).length*8+8);  // 노출처럼 네 자리면 왼쪽 숫자가 잘려서 칸을 넓힌다
  const bw=(W-L)/n;let g='',leg='';[0,.5,1].forEach(t=>{const y=(H-B)-(H-B-6)*t;g+=`<line x1="${L}" x2="${W}" y1="${y}" y2="${y}" stroke="var(--line)"/><text x="${L-6}" y="${y+4}" text-anchor="end">${f(top*t)}</text>`});
  vals.forEach((v,i)=>{const bh=Math.max((v||0)/top*(H-B-6),v?2:0);g+=`<rect x="${(L+i*bw+bw*.15).toFixed(1)}" y="${(H-B-bh).toFixed(1)}" width="${(bw*.7).toFixed(1)}" height="${bh.toFixed(1)}" rx="1.5" fill="${hi.includes(i)?'var(--ink)':'var(--bar)'}"/>`});
  {const ok=vals.filter((v,i)=>v!=null&&keys[i]!='live');if(ok.length>1){const av=ok.reduce((a,b)=>a+b,0)/ok.length,y=((H-B)-av/top*(H-B-6)).toFixed(1);  // 사용자 11/10 "평균 빨간선 가로로"
    g+=`<line x1="${L}" x2="${W}" y1="${y}" y2="${y}" stroke="var(--avg)" stroke-width="1.5" stroke-dasharray="5 3"/>`;leg=`<div class="leg"><svg width="22" height="8"><line x1="0" x2="22" y1="4" y2="4" stroke="var(--avg)" stroke-width="2" stroke-dasharray="5 3"/></svg>평균 ${f(Math.round(av))}${u}</div>`}}  // 11/10 "글자가 안 보여": 막대 위에 겹치던 글자를 차트 위 범례로
  [0,Math.floor((n-1)/2),n-1].filter((x,i,a)=>a.indexOf(x)==i).forEach(i=>{g+=`<text x="${(i==0?L:i==n-1?W:L+i*bw+bw/2).toFixed(1)}" y="${H-4}" text-anchor="${i==0?'start':i==n-1?'end':'middle'}">${esc(lab(keys[i]))}</text>`});
  const c=CH.push({k:keys,v:vals,u,L})-1;  // 사용자 11/11 "봉을 클릭하면 몇명인지 주식차트처럼"
  return`${leg}<div class="cw" data-c="${c}"><svg class="chart" viewBox="0 0 ${W} ${H}" role="img">${g}<line class="cur" y1="0" y2="${H-B}" style="display:none"/></svg><div class="tt" hidden></div></div>`}
const CH=[];
function chTap(e){const w=e.target.closest&&e.target.closest('.cw');if(!w)return;const c=CH[w.dataset.c],sv=w.querySelector('svg'),r=sv.getBoundingClientRect();
  const n=c.v.length,bw=(340-c.L)/n,x=(e.clientX-r.left)/r.width*340;const i=Math.max(0,Math.min(n-1,Math.floor((x-c.L)/bw)));
  const cx=c.L+i*bw+bw/2,cur=w.querySelector('.cur'),t=w.querySelector('.tt');cur.setAttribute('x1',cx);cur.setAttribute('x2',cx);cur.style.display='';
  t.hidden=false;t.textContent=`${lab(c.k[i])}  ${c.v[i]==null?'기록 없음':f(c.v[i])+c.u}`;const px=cx/340*r.width;t.style.left=Math.max(0,Math.min(r.width-t.offsetWidth,px-t.offsetWidth/2))+'px'}
document.addEventListener('pointerdown',chTap);document.addEventListener('pointermove',e=>{if(e.pointerType=='mouse'||e.buttons)chTap(e)});
const GS=D.gsc||{};  // 사용자 11/11 "리스트 아이템에 방문자랑 서치콘솔 수치 두 개 표시"
// 구글 줄: 구글은 2~3일 늦게 알려 줘서, 보는 날까지 나온 마지막 날(하루) 또는 마지막 N일(7일·30일) 숫자를 쓴다
function gRow(n,C){const g=GS[n];if(!g)return null;const end=C.keys[C.keys.length-1]=='live'?today:C.keys[C.keys.length-1];
  const ks=Object.keys(g).filter(k=>k<=end).sort();if(!ks.length)return null;const w=MODE=='d'?1:+MODE;
  const cur=ks.slice(-w),pre=ks.slice(-2*w,-w);const v=sum(cur.map(k=>g[k])),pv=pre.length==w?sum(pre.map(k=>g[k])):null;
  return{v,p:pc(v,pv),sv:ks.slice(-Math.max(14,w)).map(k=>g[k]),last:ks[ks.length-1]}}
const byKey={};days.forEach(k=>byKey[k.key]=k);
const lab=key=>key=='live'?'지금':(d=>`${+d[1]}/${+d[2]}`)(key.split('-'));
let MODE='d',IDX=0,SORT='v',OPEN=null,SH=0,TAB='web',YIDX=0;
try{TAB=localStorage.getItem('ga-tab')||'web'}catch(e){}
// 사용자 12/05 "방문많은순 줄어든순 탭 빼고 유튜브/웹 탭으로, 유튜브 누르면 같은 양식으로 쇼츠 통계, 채널 누르면 상세(업로드 날짜·영상별 조회수)"
const Y=D.yt||{snaps:[],names:{},lang:{}},YS=Y.snaps,ytName=h=>Y.names[h]||h,YL=Y.lang||{},YG=['한국','영어','일본','기타'];
const YH=[...new Set(YS.flatMap(s=>Object.keys(s.ch)))];
const ytTot=(i,h)=>{const c=YS[i]&&YS[i].ch[h];return c?Object.values(c).reduce((t,x)=>t+(x[0]||0),0):null};
// 그날 늘어난 조회수 = 그날 끝(다음 날 첫 수집, 없으면 그날 마지막 수집) - 그날 시작(그날 첫 수집, 없으면 전날 마지막 수집). 시작에 없던 영상은 조회수 전부
const ytS=(i,h)=>YS[i].first?(YS[i].first[h]||{}):i>0?(YS[i-1].ch[h]||{}):null;
const ytE=(i,h)=>YS[i+1]&&YS[i+1].first&&YS[i+1].first[h]?YS[i+1].first[h]:YS[i].ch[h];
const ytWin=i=>{const a=YS[i].first?YS[i].fat:i>0?YS[i-1].at:'',b=YS[i+1]&&YS[i+1].first?YS[i+1].fat:YS[i].at,t=x=>{const d=x.split(/[-T:]/);return`${+d[1]}/${+d[2]} ${+d[3]}시`};return a?t(a)+' ~ '+t(b):''};
function ytGain(i,h){const c=ytE(i,h),p=ytS(i,h);if(!c||!p)return null;return Object.entries(c).reduce((t,[id,x])=>t+Math.max(0,(x[0]||0)-((p[id]||[0])[0]||0)),0)}
const ylab=i=>{const k=YS[i].key,d=k.split('-');return`${+d[1]}/${+d[2]} (${'일월화수목금토'[new Date(k+'T12:00:00').getDay()]})`};
const rng=(a,b)=>{const r=[];for(let i=a;i<b;i++)r.push(i);return r};
function yctx(){const L=YS.length;if(!L)return null;
  if(MODE=='d'){YIDX=Math.max(0,Math.min(YIDX,L-1));const pos=L-1-YIDX,st=Math.max(0,pos>=L-14?L-14:pos-13),idx=rng(st,Math.min(L,st+14));
    return{idx,hi:[pos-st],pos,when:ylab(pos),cur:h=>ytGain(pos,h),prev:h=>pos>1?ytGain(pos-1,h):null,cmp:'전날 대비',days:1}}
  const n=+MODE;SH=Math.max(0,Math.min(SH,L-1));const e=L-SH,s0=Math.max(0,e-n),idx=rng(s0,e),pidx=rng(Math.max(0,s0-n),s0);
  return{idx,hi:idx.map((x,i)=>i),pos:e-1,when:ylab(s0)+' ~ '+ylab(e-1),cur:h=>sum(idx.map(i=>ytGain(i,h))),prev:h=>pidx.length==n?sum(pidx.map(i=>ytGain(i,h))):null,cmp:`앞 ${n}일 대비`,days:idx.length}}
function renderYT(){const C=yctx();$('sort').hidden=true;$('cap').textContent=MODE=='d'?'이날 조회수가 많이 늘어난 채널부터':'조회수가 많이 늘어난 채널부터';
  $('tip').innerHTML='';$('notes').innerHTML='';$('zero').innerHTML='';
  if(!C){$('sum').innerHTML='<div class="lb">아직 쇼츠 수집 기록이 없어요</div>';$('list').innerHTML='';return}
  const L=YS.length;$('when').textContent=C.when;$('prev').disabled=MODE=='d'?YIDX>=L-1:SH>=L-+MODE;$('next').disabled=MODE=='d'?YIDX<=0:SH<=0;
  const pk=$('pick');pk.min=YS[0].key;pk.max=YS[L-1].key;pk.value=YS[C.pos].key;
  const tot=sum(YH.map(C.cur)),ptot=sum(YH.map(C.prev)),tp=pc(tot,ptot),keys=C.idx.map(i=>YS[i].key),vals=C.idx.map(i=>sum(YH.map(h=>ytGain(i,h))));
  // 12/06 "번잡함": 하루가 안 끝난 오늘은 전날과 견주지 않는다(반나절과 하루를 비교하면 늘 ▼). 설명 줄은 하나만
  const today=MODE=='d'&&C.pos==L-1&&!YS[C.pos+1],win=MODE=='d'&&ytWin(C.pos)?ytWin(C.pos):'';
  $('sum').innerHTML=`<div class="lb">${MODE=='d'?(win?esc(win)+' 늘어난 조회수':'늘어난 조회수'):MODE+'일 동안 늘어난 조회수'}</div><div class="big">${f(tot)}회</div><div class="chg ${tp.c}">${ptot==null?'비교할 앞 기간 없음':C.cmp+' '+tp.t+' ('+(tot-ptot>0?'+':'')+f(tot-ptot)+'회)'}</div><div class="lb">전체 누적 ${f(sum(YH.map(h=>ytTot(C.pos,h))))}회</div>${chart(keys,vals,C.hi,'회')}`;
  // 12/06 사용자 "차트는 냅두고 퍼센트도 냅두고 어제 대비 증감 수치는 적어": 작은 그래프·%·증감 숫자 모두 보임. 수집 전 채널도 보임
  const HS=[...new Set([...YH,...Object.keys(Y.lang||{})])];
  const rows=HS.map(h=>{const c=YS[C.pos].ch[h];if(!c)return{v:-1,h:`<li class="row"><div><div class="nm">${esc(ytName(h))}</div><div class="ln"><div class="ds">아직 수집 전</div></div></div><div class="go"></div></li>`,g:YL[h]||'기타'};
    const v=C.cur(h),pv=C.prev(h),p=pc(v,pv),nv=Object.keys(c).length,dd=v!=null&&pv!=null?v-pv:null;
    return{v:v||0,h:`<li class="row" data-h="${esc(h)}"><div><div class="nm">${esc(ytName(h))}</div><div class="ln"><div class="ds">쇼츠 ${nv}편 · 누적 ${f(ytTot(C.pos,h))}회</div>${spark(C.idx.map(i=>ytGain(i,h)))}<div><div class="v">${f(v)}회</div><div class="c ${p.c}">${p.t}${dd!=null?` (${dd>0?'+':''}${f(dd)})`:''}</div></div></div></div><div class="go" aria-hidden="true">›</div></li>`,g:YL[h]||'기타'}}).sort((a,b)=>b.v-a.v);
  $('list').innerHTML=YG.map(g=>{const rs=rows.filter(r=>r.g==g);return rs.length?`<li class="gh">${g} 채널</li>`+rs.map(r=>r.h).join(''):''}).join('');  // 12/06 사용자 "한국채널 영어채널 일본채널 구분해서"
  document.querySelectorAll('#list .row[data-h]').forEach(r=>r.onclick=()=>ytDetail(r.dataset.h))}
function ytDetail(h){OPEN='yt:'+h;const C=yctx(),L=YS.length,f0=YS.findIndex(s=>s.ch[h]),ki=rng(Math.max(0,Math.min(f0,L-14),L-30),L);  // 새 채널도 14칸은 그려 막대 하나가 화면을 다 덮지 않게
  const keys=ki.map(i=>YS[i].key),vs=ki.map(i=>ytGain(i,h)),hi=ki.map((i,j)=>C.idx.includes(i)?j:-1).filter(j=>j>=0);
  const v=C.cur(h),pv=C.prev(h),p=pc(v,pv),c=YS[C.pos].ch[h]||{},pr=ytS(C.pos,h),ce=ytE(C.pos,h)||{};
  const vids=Object.entries(c).sort((a,b)=>(b[1][3]||'').localeCompare(a[1][3]||'')||b[1][0]-a[1][0]);
  const rows=vids.map(([id,x])=>{const d=x[3]?x[3].split('-'):null,g=pr?((ce[id]||x)[0]||0)-((pr[id]||[0])[0]||0):null;
    return`<tr><td>${d?`${+d[1]}/${+d[2]}`:'-'}</td><td class="vt"><a href="https://youtube.com/shorts/${esc(id)}" target="_blank" rel="noopener">${esc(x[4]||id)}</a></td><td>${f(x[0])}</td><td class="${g>0?'up':''}">${g==null?'-':(g>0?'+':'')+f(g)}</td></tr>`}).join('');
  $('det').innerHTML=`<button class="back" id="back">‹ 목록으로</button><div class="sum"><div class="lb">${esc(ytName(h))} · ${esc(C.when)} 늘어난 조회수</div><div class="big">${f(v)}회</div>
    <div class="chg ${p.c}">${pv==null?'비교할 앞 기간 없음':C.cmp+' '+p.t}</div><div class="lb">쇼츠 ${vids.length}편 · 누적 ${f(ytTot(C.pos,h))}회</div>${chart(keys,vs,hi,'회')}</div>
    <h2>영상별 조회수</h2><table class="vtab"><tr><th>업로드</th><th>영상</th><th>조회</th><th>늘어남</th></tr>${rows}</table>`;
  if(!(history.state&&history.state.det)){LY=window.scrollY;history.pushState({det:'yt:'+h},'')}else history.replaceState({det:'yt:'+h},'');
  $('main').hidden=true;$('det').hidden=false;window.scrollTo(0,0);$('back').onclick=()=>history.back()}
try{MODE=localStorage.getItem('ga-mode')||'d';const j=days.findIndex(k=>k.key==localStorage.getItem('ga-day'));if(j>=0)IDX=j}catch(e){}
function ctx(){ // 지금 보는 기간: keys(차트·스파크라인 줄), 값, 비교값
  if(MODE=='d'){const k=days[IDX],live=k.key=='live';const fi=live?full.length:full.findIndex(x=>x.key==k.key);
    // 사용자 11/11 "날짜가 바뀌면 미래 값이 왜 없어져, 하이라이트만 바뀌면 되잖아" — 차트 칸은 최근 14칸 고정, 고른 날만 진하게
    const all=full.map(x=>x.key).concat(D.live?['live']:[]),pos=live?all.length-1:fi;
    const st=Math.max(0,pos>=all.length-14?all.length-14:pos-13),keys=all.slice(st,st+14).filter(x=>x!='live'||live);  // 사용자 11/11 "그래프가 좀 이상한데" — 지난 날을 볼 땐 반나절짜리 '지금' 칸을 그래프 끝에 붙이지 않는다
    const prev=full[fi-1]||null;
    return{keys,hi:[pos-st],when:k.label+(live?' '+k.range.split('~ ')[1]+'까지':''),live,
      cur:n=>val(n,k.key),prev:n=>prev?val(n,prev.key):null,cmp:live?'어제 하루':'전날 대비',lbl:live?'오늘 지금까지 웹 방문':'웹 방문 합계',
      tot:webTot(k.key),ptot:prev?webTot(prev.key):null,doc:k.doc}}
  // 사용자 11/11 "7일·30일은 왜 전후 클릭이 안 돼" — SH일만큼 끝을 앞당긴 기간
  const n=+MODE;SH=Math.max(0,Math.min(SH,full.length-n));const e=full.length-SH,c=full.slice(Math.max(0,e-n),e),p=full.slice(Math.max(0,e-2*n),e-n);const pv=p.length==n?p:null;
  return{keys:c.map(x=>x.key),hi:c.map((x,i)=>i),when:`${c[0].label} ~ ${c[c.length-1].label}`,live:false,
    cur:nm=>sum(c.map(x=>val(nm,x.key))),prev:nm=>pv?sum(pv.map(x=>val(nm,x.key))):null,cmp:`앞 ${n}일 대비`,lbl:`${n}일 동안 웹 방문 합계`,
    tot:sum(c.map(x=>webTot(x.key))),ptot:pv?sum(pv.map(x=>webTot(x.key))):null,days:c.length,doc:null}}
function srcBox(keys,names){ // 사용자 11/10 "방문 경로별로 비율도 숫자도, 한눈에" — 방문 횟수 기준, 많은 순 6개 + 나머지
  const by={};keys.forEach(k=>{const d=byKey[k];if(!d||!d.src)return;names.forEach(n=>{const x=d.src[n];if(x)Object.entries(x).forEach(([c,v])=>by[c]=(by[c]||0)+v)})});
  let e=Object.entries(by).filter(x=>x[1]>0).sort((a,b)=>(a[0]=='그 밖')-(b[0]=='그 밖')||b[1]-a[1]);const tot=e.reduce((t,x)=>t+x[1],0);if(!tot)return'';
  if(e.length>7){const r=e.slice(6).reduce((t,x)=>t+x[1],0);e=e.slice(0,6).concat([['그 밖',r]])}
  const mx=Math.max(...e.map(x=>x[1]));
  return`<div class="src"><h2>어디서 들어왔나</h2><div class="lb">방문 ${f(tot)}번 기준</div>${e.map(([c,v])=>`<div class="sr"><div class="k">${esc(c)}</div><div class="b"><i style="width:${(v/mx*100).toFixed(1)}%${c=='그 밖'?';background:var(--bar)':''}"></i></div><div class="n"><b>${f(v)}번</b><span>${Math.round(v/tot*100)}%</span></div></div>`).join('')}</div>`}
function render(){
  try{localStorage.setItem('ga-mode',MODE);localStorage.setItem('ga-day',days[IDX].key)}catch(e){}
  document.querySelectorAll('#mode button').forEach(b=>b.classList.toggle('on',b.dataset.m==MODE));
  document.querySelectorAll('#tab button').forEach(b=>b.classList.toggle('on',b.dataset.t==TAB));
  if(TAB=='yt'){renderYT();return}
  $('tip').innerHTML=TIP0;$('sort').hidden=false;document.querySelectorAll('#sort button').forEach(x=>x.classList.toggle('on',x.dataset.s==SORT));
  const C=ctx();$('when').textContent=C.when;$('prev').disabled=MODE=='d'?IDX>=days.length-1:SH>=full.length-+MODE;$('next').disabled=MODE=='d'?IDX<=0:SH<=0;
  const pk=$('pick');pk.min=full[0].key;pk.max=days[0].key=='live'?today:full[full.length-1].key;pk.value=MODE=='d'?(days[IDX].key=='live'?today:days[IDX].key):C.keys[C.keys.length-1];
  const tp=C.live?{t:'',c:''}:pc(C.tot,C.ptot);
  $('sum').innerHTML=`<div class="lb">${C.lbl}</div><div class="big">${f(C.tot)}명</div>${MODE!='d'?`<div class="lb">하루 평균 ${f(C.tot/C.days)}명</div>`:''}<div class="chg ${tp.c}">${C.live?`어제 하루 ${f(C.ptot)}명`+(D.live&&D.live.rt!=null?`<br>갱신한 때 최근 30분 접속 ${f(D.live.rt)}명 · GA는 오늘 숫자를 몇 시간 늦게 채워요`:''):(C.ptot==null?'비교할 앞 기간 없음':`${C.cmp} ${tp.t}`)}</div>${chart(C.keys,C.keys.map(webTot),C.hi)}`+srcBox(C.keys.filter((k,i)=>C.hi.includes(i)),order.filter(n=>useWeb[n]));
  const rows=[],zero=[];
  order.forEach(n=>{const v=C.cur(n);if(v==null)return;const sv=C.keys.map(k=>val(n,k));if(!v&&!sv.some(x=>x)){zero.push(n);return}
    const p=pc(v,C.prev(n)),pv=C.prev(n),dd=C.live||pv==null?null:v-pv;const e=MODE=='d'&&S[n][days[IDX].key]?S[n][days[IDX].key].eng:null;
    const g=gRow(n,C);  // 사용자 11/11 "아이템마다 두 줄로, 한 줄은 지금처럼 손님, 한 줄은 서치콘솔, 그래프도 두 개"
    rows.push({n,v,p,dd,h:`<li class="row" data-n="${esc(n)}"><div><div class="nm">${esc(n)}</div>
      <div class="ln"><div class="ds">${useWeb[n]?'웹':'토스'} 손님${MODE!='d'?` · 하루 평균 ${fa(v/C.days)}`:''}</div>${spark(sv)}<div><div class="v">${f(v)}명</div><div class="c ${C.live?'':p.c}">${C.live?(C.prev(n)==null?'-':'어제 '+f(C.prev(n))):SORT!='v'&&dd!=null?(dd>0?'+':'')+f(dd)+'명':p.t}</div></div></div>
      ${g?`<div class="ln"><div class="ds">구글 검색 노출</div>${spark(g.sv)}<div><div class="v">${f(g.v)}회</div><div class="c ${g.p.c}">${g.p.t}</div></div></div>`:''}
      </div><div class="go" aria-hidden="true">›</div></li>`})});
  // 사용자 11/11 "늘어난 순 줄어든 순 클릭했을 때 이 리스트 뭐고 싶음" — 무엇을 견준 순서인지 제목으로, 퍼센트 대신 늘어난·줄어든 사람 수로 줄 세운다(0→1명이 '새로'로 맨 위에 오던 것)
  const vs=C.live?'어제 하루':MODE=='d'?'전날':`앞 ${MODE}일`,S2=C.live?'v':SORT;
  $('cap').textContent=S2=='v'?(C.live&&SORT!='v'?'오늘은 하루가 안 끝나서 늘어남·줄어듦을 못 견줘요. 손님 많은 순이에요':'웹 손님이 많은 곳부터'):S2=='up'?`${vs}보다 손님이 많이 늘어난 곳부터`:`${vs}보다 손님이 많이 줄어든 곳부터`;
  const dk=(r,sg)=>r.dd==null?-1e9:sg*r.dd;
  rows.sort(S2=='v'?(a,b)=>b.v-a.v:S2=='up'?(a,b)=>dk(b,1)-dk(a,1)||b.v-a.v:(a,b)=>dk(b,-1)-dk(a,-1)||b.v-a.v);
  $('list').innerHTML=rows.map(r=>r.h).join('');
  document.querySelectorAll('#list .row').forEach(r=>r.onclick=()=>detail(r.dataset.n));
  const top=C.doc?C.doc.top.filter(b=>b.t&&b.items.length&&!(b.items.length==1&&b.items[0]=='없음')):[];
  $('notes').innerHTML=top.length?`<details><summary>리포트 메모 ${top.reduce((t,b)=>t+b.items.length,0)}개</summary>${top.map(b=>`<h2>${esc(b.t)}</h2><ul>${b.items.map(x=>`<li>${esc(x)}</li>`).join('')}</ul>`).join('')}</details>`:'';
  $('zero').innerHTML=zero.length?`<details><summary>방문 0인 곳 ${zero.length}개</summary><ul>${zero.map(z=>`<li>${esc(z)}</li>`).join('')}</ul></details>`:'';
}
// 사용자 12/2 "상세페이지에서도 구글검색 키워드 볼 수 있게, 상위 몇 개라던가 키워드 추이라던가"
const KW=D.kw||{};let KWP='28';
function kwBox(n){const k=KW[n];if(!k)return'';const L=k.top[KWP]||[];const ld=k.last.split('-');
  const tabs=['7','28','90'].map(p=>`<button data-p="${p}" class="${p==KWP?'on':''}">${p}일</button>`).join('');
  const tb=L.length?`<table class="kwt"><tr><th>검색어</th><th>노출</th><th>클릭</th><th>평균 순위</th></tr>${L.map(r=>`<tr><td>${esc(r[0])}</td><td>${f(r[1])}</td><td>${f(r[2])}</td><td>${r[3]==null?'-':r[3].toFixed(1)+'위'}</td></tr>`).join('')}</table>`:'<div class="ds">이 기간엔 검색어가 없어요</div>';
  const w=k.weeks.map(x=>x.split('-')),wl=`${+w[0][1]}/${+w[0][2]}주 ~ ${+w[w.length-1][1]}/${+w[w.length-1][2]}주`;
  const tr=k.trend.length?`<h2>검색어 추이</h2><div class="ds">노출 많은 검색어 ${k.trend.length}개의 주별 노출 · ${wl}</div>${k.trend.map(t=>{const lp=[...t.pos].reverse().find(x=>x!=null);const s=t.imp.slice(-4).reduce((a,b)=>a+b,0),p=t.imp.slice(-8,-4).reduce((a,b)=>a+b,0),c=pc(s,p);
    return`<div class="kwr"><div class="q">${esc(t.q)}</div>${spark(t.imp)}<div class="n">${f(s)}회<span class="${c.c}">${p?c.t:(s?'새로':'-')}</span>${lp!=null?`<span>${lp.toFixed(0)}위</span>`:''}</div></div>`}).join('')}<div class="ds">숫자는 최근 4주 노출이에요. 그 아래는 앞 4주 대비와 마지막으로 나온 주의 평균 순위예요</div>`:'';
  return`<div id="kw"><h2>구글 검색어</h2><div class="ds">${+ld[1]}/${+ld[2]}까지 ${KWP}일 · 노출 많은 순 ${L.length}개</div><div class="kwtab">${tabs}</div>${tb}${tr}</div>`}
document.addEventListener('click',e=>{const b=e.target.closest&&e.target.closest('.kwtab button');if(!b)return;KWP=b.dataset.p;const box=$('kw');if(box&&OPEN!=null)box.outerHTML=kwBox(OPEN)});
function detail(n){OPEN=n;const C=ctx();const keys=full.slice(-30).map(x=>x.key).concat(D.live?['live']:[]);const vs=keys.map(k=>val(n,k));
  const hi=keys.map((k,i)=>C.keys.includes(k)?i:-1).filter(i=>i>=0);const v=C.cur(n),pv=C.prev(n),p=pc(v,pv);
  const rows=keys.map((k,i)=>{const x=vs[i],b=i?vs[i-1]:null,d=x!=null&&b!=null&&k!='live'?x-b:null;const e=S[n][k]?S[n][k].eng:null;
    return`<tr><td>${esc(byKey[k]?byKey[k].label:k)}</td><td>${f(x)}</td><td class="${d>0?'up':d<0?'down':''}">${d==null?'-':(d>0?'+':'')+f(d)}</td><td>${useWeb[n]&&e!=null?f(e):'-'}</td></tr>`}).reverse().join('');
  const k=MODE=='d'?days[IDX]:null;const svc=k?k.doc.svcs.find(s=>s.name==n):null;
  const raw=svc?svc.blocks.filter(b=>!(b.items.length==1&&b.items[0]=='없음')):[];
  $('det').innerHTML=`<button class="back" id="back">‹ 목록으로</button><div class="sum"><div class="lb">${esc(n)} · ${MODE=='d'?esc(C.when):esc(C.when)+' 합계, 하루 평균 '+fa(v/C.days)+'명'}</div><div class="big">${f(v)}명</div>
    <div class="chg ${C.live?'':p.c}">${C.live?`어제 하루 ${f(pv)}명`:(pv==null?'비교할 앞 기간 없음':`${C.cmp} ${p.t}, ${MODE=='d'?'전날':'앞 기간'} ${f(pv)}명`)}</div>
    ${chart(keys,vs,hi)}</div>${srcBox(C.keys.filter((k,i)=>C.hi.includes(i)),[n])}${(()=>{const g=GS[n];if(!g)return'';const gk=full.slice(-30).map(x=>x.key),gv=gk.map(k=>g[k]==null?null:g[k]);if(gv.every(x=>x==null))return'';
      const end=C.keys[C.keys.length-1]=='live'?today:C.keys[C.keys.length-1],gh=gk.map((k,i)=>k<=end&&C.keys.includes(k)?i:-1).filter(i=>i>=0);
      return`<h2>구글 검색 노출</h2><div class="sum">${chart(gk,gv,gh,'회')}<div class="ds">서치콘솔은 2~3일 늦게 들어와서 최근 며칠은 비어 있어요</div></div>`})()}${kwBox(n)}<h2>날짜별 ${useWeb[n]?'웹':'토스'} 방문</h2><table><tr><th>날짜</th><th>방문</th><th>전날 대비</th><th>10초 넘게 본 방문</th></tr>${rows}</table>
    ${raw.length?`<details><summary>그날 리포트 원문</summary>${raw.map(b=>`${b.t?`<h2>${esc(b.t)}</h2>`:''}<ul>${b.items.map(x=>`<li>${esc(x)}</li>`).join('')}</ul>`).join('')}</details>`:''}`;
  // 사용자 11/11 "상세갓다가 뒤로가기 스와이프로 뒤로가기가 안되네" — 상세를 열 때 방문 기록을 남겨 브라우저 뒤로가기·스와이프로 목록에 돌아온다
  if(!(history.state&&history.state.det)){LY=window.scrollY;history.pushState({det:n},'')}else history.replaceState({det:n},'');
  $('main').hidden=true;$('det').hidden=false;window.scrollTo(0,0);$('back').onclick=()=>history.back()}
let LY=0;function closeDet(){OPEN=null;$('det').hidden=true;$('main').hidden=false;window.scrollTo(0,LY)}
window.addEventListener('popstate',e=>{if(e.state&&e.state.det){const d=String(e.state.det);d.startsWith('yt:')?ytDetail(d.slice(3)):detail(d)}else if(OPEN!=null||!$('det').hidden)closeDet()});
document.querySelectorAll('#mode button').forEach(b=>b.onclick=()=>{MODE=b.dataset.m;SH=0;BK.length=0;render()});
document.querySelectorAll('#sort button').forEach(b=>b.onclick=()=>{SORT=b.dataset.s;render()});
document.querySelectorAll('#tab button').forEach(b=>b.onclick=()=>{TAB=b.dataset.t;SH=0;BK.length=0;try{localStorage.setItem('ga-tab',TAB)}catch(e){};render()});
const BK=[];  // 30일 끝에서 덜 밀린 경우에도 › 가 원래 자리로 돌아오게
$('prev').onclick=()=>{if(MODE=='d'){if(TAB=='yt')YIDX++;else IDX++}else{BK.push(SH);SH+=+MODE}render()};$('next').onclick=()=>{if(MODE=='d'){if(TAB=='yt')YIDX--;else IDX--}else SH=BK.length?BK.pop():Math.max(0,SH-MODE);render()};
// 사용자 11/11 "가운데 날짜 누르면 캘린더" — 하루는 그날로, 7일·30일은 그날로 끝나는 기간으로
$('pick').onclick=e=>{try{e.target.showPicker()}catch(_){}};
$('pick').onchange=e=>{const v=e.target.value;if(!v)return;
  if(TAB=='yt'){const j=YS.findIndex(x=>x.key==v);if(j>=0){if(MODE=='d')YIDX=YS.length-1-j;else{SH=YS.length-1-j;BK.length=0}}render();return}if(MODE=='d'){const j=days.findIndex(k=>(k.key=='live'?today:k.key)==v);if(j>=0)IDX=j}
  else{const j=full.findIndex(x=>x.key==v);SH=j<0?0:full.length-1-j;BK.length=0}render()};
render();
async function poll(req){for(let n=0;n<60;n++){await new Promise(r=>setTimeout(r,10000));
  try{const l=await (await fetch('live.json?'+Date.now(),{cache:'no-store'})).json();if(l.at>=req){try{localStorage.setItem('ga-day','live');localStorage.setItem('ga-mode','d')}catch(e){};location.reload();return}}catch(e){}
  $('msg').textContent=`갱신 중이에요. 보통 4~5분 걸려요 (${(n+1)*10}초 지남)`}
  $('msg').textContent='10분이 지나도 안 끝났어요. 맥이 꺼져 있거나 막혔을 수 있어요';$('refresh').disabled=false}
$('refresh').onclick=async()=>{$('refresh').disabled=true;$('msg').textContent='갱신을 요청했어요';
  try{const r=await (await fetch('api/refresh',{method:'POST'})).json();poll(r.req)}catch(e){$('msg').textContent='요청 실패: '+e;$('refresh').disabled=false}};
(async()=>{try{const s=await (await fetch('api/state',{cache:'no-store'})).json();if(s.req>LIVE_AT&&Date.now()-s.req<600000){$('refresh').disabled=true;$('msg').textContent='갱신 중이에요';poll(s.req)}}catch(e){}})();
</script></body></html>'''


YT_SRC = Path.home() / '.cache/sns-stats'
GONE = {'yojeum-geotdeul'}  # 접은 채널. 새 채널은 요즘 뭐봄(mwobom-kr)
YT_NAMES = dict(G.SHORTS, thetinywildones='Tiny Wild Ones', idolunscripted='Idol Unscripted', **{'kankoku-choineta': '韓国ちょいネタ'}, eodi_sseot='어디썼', mukmap_kr='먹맵')  # 12/06 "번잡함": 웹엔 실제 채널 이름


def yt():
    """my-sns sns_stats.py가 날마다 남기는 ~/.cache/sns-stats/<날짜>.json에서 유튜브 쇼츠만.
    리포트 본문이 아니라 수집 파일을 바로 읽는다: 아침 리포트(07:06)가 수집(07:3x)보다 먼저 돌아도 웹은 최신 숫자다(사용자 12/05 "왜 오늘은 안 됐음").
    반환 {snaps:[{key, at, ch:{handle:{id:[조회, 좋아요, 댓글, 업로드일, 제목]}}}], names}"""
    snaps = []
    for f in sorted(YT_SRC.glob('20[0-9][0-9]-[0-9][0-9]-[0-9][0-9].json')):
        try:
            d = json.loads(f.read_text())
        except Exception:
            continue
        ch = {}
        for x in d.get('items', []):
            if x.get('site') != 'yt' or not x.get('id'):
                continue
            if x['handle'] in GONE: continue  # 12/06 접은 채널(요즘것들)은 웹에서 '기타'로 따로 뜸(사용자 "요즘 것들 한국채널 아님? 왜 기타로")
            ch.setdefault(x['handle'], {})[x['id']] = [x.get('views') or 0, x.get('likes'), x.get('comments'), x.get('date'), html.unescape(x.get('title') or '').replace(' #shorts', '')]
        if ch:
            s = {'key': f.stem, 'at': d.get('at', ''), 'ch': ch}
            ff = f.with_name(f.stem + '-first.json')  # 그날 첫 수집(sns_stats.py가 남김). 하루 = 그날 첫 수집 ~ 다음 날 첫 수집(12/06 "전날이랑 비교하는거맞지")
            if ff.exists():
                try:
                    fd = json.loads(ff.read_text())
                    fc = {}
                    for x in fd.get('items', []):
                        if x.get('site') == 'yt' and x.get('id') and x['handle'] not in GONE:
                            fc.setdefault(x['handle'], {})[x['id']] = [x.get('views') or 0]
                    s['first'], s['fat'] = fc, fd.get('at', '')
                except Exception:
                    pass
            snaps.append(s)
    return {'snaps': snaps, 'names': YT_NAMES, 'lang': G.SHORTS_LANG}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=str(Path.home() / '.cache/ga-site'))
    a = ap.parse_args()
    days, live = load()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    at = live['at'] if live else 0
    kw = json.loads(KW.read_text()) if KW.exists() else {}  # gsc_keywords.py가 만든 구글 검색어(사용자 12/2)
    data = json.dumps({'days': days, 'live': live, 'gsc': gsc(), 'kw': kw, 'yt': yt()}, ensure_ascii=False).replace('</', '<\\/')
    page = PAGE.replace('__DATA__', data).replace('__LIVEAT__', str(at))
    (out / 'index.html').write_text(page)
    (out / 'live.json').write_text(json.dumps({'at': at}))
    print(f'RESULT: OK days={len(days)} live={"yes" if live else "no"}')


if __name__ == '__main__':
    main()
