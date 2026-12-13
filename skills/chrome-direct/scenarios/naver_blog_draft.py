#!/usr/bin/env python3
"""[네이버 블로그] 표기(markup) 글을 SmartEditor ONE에 꾸밈 그대로 넣고 '저장'(임시저장)만 한다. 발행 버튼은 절대 누르지 않는다.
네이버 에디터에 이미 있는 스티커를 고르기만 한다 — 스티커 그림 만들기·부품 조립은 하지 않는다.

  naver_blog_draft.py --profile "Profile 5" --file draft.txt --photos <사진 폴더> [--save] [--shot s.png]

- draft.txt: 첫 줄 '제목: …', '---' 뒤 표기 본문(네이버블로그/style/markup.py 꼴: [가운데] [사진N] 설명 [사진N,M,K] 설명 [스티커 팩/original_N] [인용 모양] 글 [구분선] **굵게**).
- 사진 폴더의 파일은 이름 숫자 순서가 1,2,3… 번호다.
- 글 넣기는 키보드(⌘V) 대신 에디터 입력 iframe에 paste 이벤트(DataTransfer text/html)를 보낸다. 12/12부터 System Events 키 입력이 에디터에 안 먹음.
  굵게(<b>)·가운데(text-align:center)가 그대로 들어간다.
- 인용구·구분선은 뒤에 글 칸을 안 만들어서, 글 끝에 빈 줄을 하나 더 넣고 그 앞 줄에 커서를 둔 채 넣는다(글 칸이 갈라져 뒤 칸이 생김).
- 사진·스티커는 넣으면 뒤에 빈 글 칸이 생긴다. 묶음 사진([사진3,4])은 파일을 한꺼번에 주고 '사진 첨부 방식' 창에서 콜라주를 고른다.
- 사진 설명(캡션)은 사진을 누르면 나오는 '사진 설명을 입력하세요' 칸에 붙여 넣는다.
Exit 0 = OK/SAVED, 1 = 실패, 2 = BLOCKED.
"""
import base64, glob, json, mimetypes, os, re, sys, time
from pathlib import Path

from _common import NO_UNLOAD, Blocked, emit, js, parser, poll, run, tab
import chromectl as c

sys.path.insert(0, "/Users/ram/programming/vibecoding/네이버블로그/style")
from markup import markup_to_blocks  # noqa: E402

ap = parser(__doc__)
ap.add_argument("--file", required=True)
ap.add_argument("--photos", required=True)
ap.add_argument("--save", action="store_true")
ap.add_argument("--expect-blog", help="이 블로그 아이디가 아니면 아무것도 쓰지 않고 멈춘다(계정 착각 방지)")
ap.add_argument("--shot")
a = ap.parse_args()
a.no_fallback = True

PASTE = """const dt=new DataTransfer(); dt.setData('text/html', __HTML__); dt.setData('text/plain', __PLAIN__);
const ev=new ClipboardEvent('paste',{clipboardData:dt,bubbles:true,cancelable:true});
let tg=document.activeElement; if(tg&&tg.tagName==='IFRAME'&&tg.contentDocument){ const d=tg.contentDocument; tg=d.activeElement||d.body; }
tg.dispatchEvent(ev); return ev.defaultPrevented ? 'OK' : 'NOT_HANDLED'"""
CARET = """const e=[...document.querySelectorAll(__SEL__)].filter(x=>x.getClientRects().length).pop(); if(!e) return 'NF';
e.scrollIntoView({block:'center'}); const b=e.getBoundingClientRect(); const x=b.right-2, y=b.top+b.height/2;
for (const t of ['mousedown','mouseup','click']) e.dispatchEvent(new MouseEvent(t,{bubbles:true,cancelable:true,clientX:x,clientY:y,view:window}));
return 'OK'"""
LAST_TEXT = "const cs=[...document.querySelectorAll('.se-component.se-text')]; cs.forEach(e=>e.removeAttribute('data-nb-last')); const l=cs[cs.length-1]; if(!l) return 0; l.setAttribute('data-nb-last','1'); return l.querySelectorAll('p').length"
COMPS = "return [...document.querySelectorAll('.se-component')].map(e=>e.className.split(' ')[1].replace('se-',''))"


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def paste(tid, html, plain):
    r = js(tid, PASTE.replace("__HTML__", json.dumps(html)).replace("__PLAIN__", json.dumps(plain)))
    if r != "OK":
        raise RuntimeError(f"paste: {r}")
    time.sleep(0.8)


def caret(tid, sel):
    r = js(tid, CARET.replace("__SEL__", json.dumps(sel)))
    if r != "OK":
        raise RuntimeError(f"caret: {sel} {r}")
    time.sleep(0.4)


def caret_last_text(tid, second_last=False):
    n = js(tid, LAST_TEXT)
    if not n:
        raise RuntimeError("no text component")
    if second_last and n >= 2:
        caret(tid, f".se-component.se-text[data-nb-last] p:nth-of-type({n - 1})")
    else:
        caret(tid, ".se-component.se-text[data-nb-last] p")


def set_align(tid, align):
    # 현재 문단 정렬: 정렬 드롭다운 → 가운데/왼쪽/오른쪽
    js(tid, "const b=[...document.querySelectorAll('button.se-property-toolbar-drop-down-button')].find(b=>/정렬/.test(b.innerText)); if(b) b.click(); return !!b")
    time.sleep(0.5)
    ok = js(tid, f"const b=[...document.querySelectorAll('button')].find(b=>b.getClientRects().length && /align-{align}/.test(b.className) && /option|toolbar-option/.test(b.className)); if(!b) return false; b.click(); return true")
    time.sleep(0.4)
    return ok


def inline(s):
    # **굵게**, {#글자색:글}, {#글자색,#바탕색:글}
    h = esc(s)
    h = re.sub(r"\{(#[0-9a-fA-F]{6})(?:,(#[0-9a-fA-F]{6}))?:(.+?)\}",
               lambda m: f'<span style="color:{m.group(1)}' + (f';background-color:{m.group(2)}' if m.group(2) else "") + f'">{m.group(3)}</span>', h)
    h = re.sub(r"__(.+?)__", r"<u>\1</u>", h)
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", h)


def plain(s):
    s = re.sub(r"(?m)^\[크기\d+\] ?", "", s)
    return re.sub(r"\{#[0-9a-fA-F]{6}(?:,#[0-9a-fA-F]{6})?:(.+?)\}", r"\1", s).replace("**", "").replace("__", "")


def text_html(t, align):
    ps = []
    for ln in t.split("\n"):
        sz = re.match(r"\[크기(\d+)\] ?", ln)
        if sz:
            ln = ln[sz.end():]
        body = inline(ln) if ln.strip() else "<br>"
        if ln.strip():
            # 앞 문단의 글자색·크기가 뒤 문단으로 번지지 않게 줄마다 기본값을 박는다
            fs = sz.group(1) if sz else (FONT["fs"] or "fs15")[2:]
            body = f'<span style="color:#000000;background-color:#ffffff;font-size:{fs}px;font-weight:normal">{body}</span>'
        ps.append(f'<p style="text-align:{align}">{body}</p>')
    # 칸의 마지막 줄이 밑줄·굵게로 끝나면 커서가 그 꾸밈 안에 남아 뒤 칸들이 통째로 밑줄이 된다. 줄 끝에 꾸밈 없는 빈 글자를 둬서 커서를 꾸밈 밖에 둔다
    if ps and re.search(r"</(u|b|strong)>(</span>)*</p>$", ps[-1]):
        ps[-1] = ps[-1][:-4] + '<span style="color:#000000;background-color:#ffffff;font-weight:normal">\u200b</span></p>'
    return "".join(ps)


FONT = {"ff": None, "fs": None}


def pick_font(tid):
    # 붙여 넣기 전에 툴바에서 글꼴·크기를 고르면 붙인 글에 그대로 들어간다(인라인 font-family는 나눔스퀘어·바른고딕만 먹음)
    # 앞 문단의 굵게·밑줄이 켜진 채 남아 뒤 문단이 전부 굵어지는 것을 막는다
    js(tid, "for (const k of ['bold','underline','italic']) { const b=document.querySelector('button.se-'+k+'-toolbar-button'); if(b && /se-is-selected|se-is-on|se-is-active/.test(b.className)) b.click(); } return 1")
    for kind, key in (("font-family", FONT["ff"]), ("font-size-code", FONT["fs"])):
        if not key:
            continue
        js(tid, f"const b=document.querySelector('button.se-{kind}-toolbar-button'); if(b) b.click(); return !!b")
        time.sleep(0.4)
        js(tid, f"const b=document.querySelector('button.se-toolbar-option-{kind}-{key}-button'); if(b) b.click(); return !!b")
        time.sleep(0.3)


N_IMG = "return document.querySelectorAll('.se-component.se-image img, .se-component.se-imageGroup img, .se-component.se-imageStrip img').length"
BUSY = "return !!document.querySelector('.se-image-loading, .se-loading, .se-component [class*=loading]')"


def add_photos(tid, paths, caption=""):
    """사진 한 장 또는 묶음(콜라주)을 넣고, 설명이 있으면 사진 바로 아래 설명 칸에 쓴다."""
    before = js(tid, N_IMG) or 0
    js(tid, """if(!window.__nbPick){window.__nbPick=1;const o=HTMLInputElement.prototype.click;
      HTMLInputElement.prototype.click=function(){if(this.type==='file'){window.__nbFile=this;return;}return o.call(this);};}
      window.__nbFile=null;return 1""")
    c.press(tid, sel="button.se-image-toolbar-button")
    time.sleep(1.2)
    c.run_js(tid, "window.__nbF=[];1")
    for path in paths:
        b64 = base64.b64encode(Path(path).read_bytes()).decode()
        mime = mimetypes.guess_type(path)[0] or "image/jpeg"
        c.run_js(tid, "window.__nbCu=[];1")
        for i in range(0, len(b64), 300000):
            c.run_js(tid, f"window.__nbCu.push({c.q(b64[i:i+300000])});1", 60)
        js(tid, f"""const s=atob(window.__nbCu.join('')); window.__nbCu=null; const u=new Uint8Array(s.length);
          for(let i=0;i<s.length;i++) u[i]=s.charCodeAt(i);
          window.__nbF.push(new File([u],{c.q(Path(path).name)},{{type:{c.q(mime)}}})); return 1""", 120)
    r = js(tid, """const inp=window.__nbFile||document.querySelector('input[type=file]'); if(!inp) return 'NO_INPUT';
      const dt=new DataTransfer(); window.__nbF.forEach(f=>dt.items.add(f)); window.__nbF=null;
      inp.files=dt.files; inp.dispatchEvent(new Event('change',{bubbles:true})); return 'SET'""", 120)
    if r != "SET":
        raise RuntimeError(f"photo input: {r}")
    if len(paths) > 1:
        # '사진 첨부 방식' 창에서 콜라주
        poll(tid, "const b=[...document.querySelectorAll('li.se-image-type-item')].find(e=>e.getClientRects().length&&/콜라주/.test(e.innerText)); if(!b) return null; b.click(); return 1", 20)
    end = time.time() + 60 + 30 * len(paths)
    while time.time() < end:
        if (js(tid, N_IMG) or 0) >= before + len(paths) and not js(tid, BUSY):
            time.sleep(0.8)
            break
        time.sleep(1.5)
    else:
        c.shot(tid, "/tmp/nb_photo_fail.png")
        raise RuntimeError(f"사진이 안 들어감: {[Path(p).name for p in paths]} n={js(tid, N_IMG)} before={before} comps={js(tid, COMPS)}")
    if caption:
        add_caption(tid, caption)


LAST_CAP = "[data-nb-img] .se-caption"


def add_caption(tid, caption):
    # 설명 칸은 사진을 눌러야 보인다
    js(tid, """const cs=[...document.querySelectorAll('.se-component.se-image,.se-component.se-imageGroup,.se-component.se-imageStrip')];
      cs.forEach(e=>e.removeAttribute('data-nb-img')); const l=cs[cs.length-1]; l.setAttribute('data-nb-img','1'); return 1""")
    caret(tid, "[data-nb-img] img")
    time.sleep(0.4)
    caret(tid, LAST_CAP + " p")
    paste(tid, f"<p>{esc(caption)}</p>", caption)
    got = js(tid, f"const e=document.querySelector({json.dumps(LAST_CAP)}); return e ? [...e.querySelectorAll('.se-text-paragraph')].map(p=>p.innerText).join(' ').replace(/\\u200b/g,'').trim() : null")
    if re.sub(r"\s+", "", got or "") != re.sub(r"\s+", "", caption):
        raise RuntimeError(f"caption: {got!r} != {caption!r}")


def add_sticker(tid, src):
    m = re.match(r"([^/]+)/original_(\d+)", src or "")
    if not m:
        return False
    pack, n = m.group(1), m.group(2)
    if not js(tid, "return !!document.querySelector('.se-sidebar-element-sticker')"):
        c.press(tid, sel="button.se-sticker-toolbar-button")
        time.sleep(2)
    if not js(tid, f"const t=[...document.querySelectorAll('.se-tab-button')].find(b=>b.innerHTML.includes({json.dumps(pack)})); if(!t) return false; t.click(); return true"):
        return False
    time.sleep(1.5)
    ok = js(tid, f"const b=[...document.querySelectorAll('.se-sidebar-element-sticker')].find(b=>(b.querySelector('.se-blind')||{{}}).innerText==={json.dumps(pack + '-' + n)}); if(!b) return false; b.click(); return true")
    time.sleep(1.2)
    js(tid, "const b=document.querySelector('.se-sidebar-close-button'); if(b) b.click(); return 1")
    time.sleep(0.5)
    return ok


def split_point(tid):
    """인용구·구분선 앞: 마지막 글 칸 끝에 빈 줄을 더하고 그 앞 줄에 커서."""
    caret_last_text(tid)
    # 빈 문단만 붙이면 무시돼서 보이지 않는 글자(ZWSP) 두 문단을 붙여 줄을 확실히 하나 늘린다
    paste(tid, "<p>\u200b</p><p>\u200b</p>", "\u200b\n\u200b")
    if (js(tid, LAST_TEXT) or 0) < 2:
        raise RuntimeError("split point: 문단이 안 늘어남")
    caret_last_text(tid, second_last=True)


def add_quote(tid, style, text):
    split_point(tid)
    js(tid, "[...document.querySelectorAll('button.se-document-toolbar-select-option-button')].find(b=>/인용구/.test(b.innerText)).click(); return 1")
    time.sleep(0.7)
    if not js(tid, f"const b=document.querySelector('.se-toolbar-option-insert-quotation-{style}-button')||document.querySelector('.se-toolbar-option-insert-quotation-default-button'); b.click(); return true"):
        raise RuntimeError("quote button")
    time.sleep(1.2)
    lines = text.split("\n")
    pick_font(tid)
    paste(tid, "".join(f"<p>{inline(l)}</p>" for l in lines), plain(text))


def add_line(tid):
    split_point(tid)
    c.press(tid, sel="button.se-insert-horizontal-line-default-toolbar-button")
    time.sleep(1)


def main():
    raw = Path(a.file).read_text()
    m = re.match(r"제목\s*:\s*(.+)", raw.strip())
    title = m.group(1).strip()
    body = raw.split("---", 1)[1].strip("\n")
    fm = re.match(r"\[글꼴\s+(\w+)(?:\s+(\d+))?\]\s*\n", body)
    if fm:
        FONT["ff"], FONT["fs"] = fm.group(1), ("fs" + fm.group(2)) if fm.group(2) else None
        body = body[fm.end():]
    blocks = markup_to_blocks(body)
    photos = sorted(glob.glob(os.path.join(a.photos, "*")), key=lambda x: int(re.sub(r"\D", "", Path(x).stem) or 0))
    out = {"title": title, "blocks": len(blocks), "photos": len(photos)}
    with tab("https://blog.naver.com/GoBlogWrite.naver", a) as tid:
        c.goto(tid, "https://blog.naver.com/GoBlogWrite.naver")
        u = poll(tid, "const u=location.href; return /nid\\.naver\\.com/.test(u)||/Redirect=Write/.test(u) ? u : null", 30)
        if "nid.naver.com" in u:
            raise Blocked("LOGGED_OUT naver_login.py 먼저")
        bid = re.search(r"blog\.naver\.com/([A-Za-z0-9_-]+)\?Redirect=Write", u).group(1)
        out["blogId"] = bid
        if a.expect_blog and bid != a.expect_blog:
            raise Blocked(f"WRONG_ACCOUNT 지금 로그인된 블로그는 {bid}, 기대한 블로그는 {a.expect_blog}")
        c.goto(tid, f"https://blog.naver.com/PostWriteForm.naver?blogId={bid}&Redirect=Write&redirect=Write&widgetTypeCall=true&noTrackingCode=true&directAccess=false")
        poll(tid, "return document.querySelector('.se-documentTitle .se-text-paragraph') ? 1 : null", 40)
        time.sleep(2)
        js(tid, NO_UNLOAD)
        js(tid, "const b=[...document.querySelectorAll('.se-popup-button-cancel')].find(e=>e.getClientRects().length); if(b) b.click(); return !!b")
        time.sleep(1)
        js(tid, "const b=document.querySelector('.se-help-panel-close-button'); if(b&&b.getClientRects().length) b.click(); return 1")
        caret(tid, ".se-documentTitle .se-text-paragraph")
        paste(tid, esc(title), title)
        caret_last_text(tid)
        miss = []
        for k, b in enumerate(blocks):
            t = b["t"]
            if t == "text":
                caret_last_text(tid)
                set_align(tid, b.get("align", "left"))
                pick_font(tid)
                paste(tid, text_html(b["text"], b.get("align", "left")), plain(b["text"]))
            elif t == "img":
                if not b.get("first", True):
                    continue  # 묶음의 둘째 장부터는 첫 장에서 같이 넣었다
                ids = [b["i"]]
                for n in blocks[k + 1:]:
                    if n["t"] != "img" or n.get("first", True):
                        break
                    ids.append(n["i"])
                miss += [f"사진{i + 1}" for i in ids if not 0 <= i < len(photos)]
                ids = [i for i in ids if 0 <= i < len(photos)]
                if ids:
                    caret_last_text(tid)
                    add_photos(tid, [photos[i] for i in ids], b.get("caption") or "")
            elif t == "sticker":
                caret_last_text(tid)
                if not add_sticker(tid, b.get("src")):
                    miss.append("스티커 " + str(b.get("src")))
            elif t == "quote":
                add_quote(tid, b.get("style") or "default", b.get("text", ""))
            elif t == "line":
                add_line(tid)
        out["missing"] = miss
        out["components"] = js(tid, COMPS)
        out["imgs"] = js(tid, N_IMG)
        out["captions"] = js(tid, "return [...document.querySelectorAll('.se-component .se-caption:not(.se-is-empty)')].map(e=>[...e.querySelectorAll('.se-text-paragraph')].map(p=>p.innerText.trim()).join(' '))")
        out["fonts"] = js(tid, "const c={}; document.querySelectorAll('.se-component.se-text span[class*=se-ff-]').forEach(s=>{const k=(s.className.match(/se-ff-\\w+/)||[''])[0]+' '+(s.className.match(/se-fs\\d+/)||[''])[0]; c[k]=(c[k]||0)+1}); return c")
        out["colored"] = js(tid, "return [...document.querySelectorAll('.se-component.se-text span[style*=color]')].filter(s=>!/rgb\\(0, 0, 0\\)/.test(s.style.color)).map(s=>s.style.color+'|'+s.innerText.slice(0,20))")
        out["title_in_editor"] = js(tid, "return document.querySelector('.se-documentTitle').innerText.trim()")
        if a.save:
            before = js(tid, "const b=document.querySelector('button[class*=save_count_btn]'); return b? b.innerText.trim():''")
            c.press(tid, sel="button[class*=save_btn]")
            time.sleep(3)
            out["saved_count"] = [before, js(tid, "const b=document.querySelector('button[class*=save_count_btn]'); return b? b.innerText.trim():''")]
        if a.shot:
            js(tid, "window.scrollTo(0,0); return 1")
            out["shot"] = c.shot(tid, a.shot)
            # 글 전체를 위에서 끝까지 화면 높이만큼 내려가며 찍는다(원문과 한 칸씩 맞대 보려고)
            # 에디터는 창이 아니라 안쪽 칸이 내려간다. 내려갈 수 있는 가장 긴 칸을 찾아 그 칸을 내린다
            FIND = ("const E=[...document.querySelectorAll('*')].filter(e=>e.scrollHeight>e.clientHeight+300 && e.clientHeight>300"
                    " && /auto|scroll/.test(getComputedStyle(e).overflowY)).sort((x,y)=>y.scrollHeight-x.scrollHeight)[0]"
                    " || document.scrollingElement;")
            H = js(tid, FIND + " return [E.scrollHeight, E.clientHeight]")
            out["scroll"] = H
            for k in range(min(30, int(H[0] / (H[1] * 0.9)) + 1)):
                js(tid, FIND + f" E.scrollTop={int(k * H[1] * 0.9)}; return 1"); time.sleep(0.8)
                c.shot(tid, a.shot.replace(".png", f"_{k:02d}.png"))
        out["editor"] = f"https://blog.naver.com/{bid}?Redirect=Write"
        emit(out, "SAVED" if a.save else "OK", "임시저장까지 (발행 안 함)" if a.save else "에디터 입력까지 (저장·발행 안 함)")


if __name__ == "__main__":
    run(main, a, "네이버 블로그 임시저장 글 쓰기")
