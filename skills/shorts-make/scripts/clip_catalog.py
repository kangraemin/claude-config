#!/usr/bin/env python3
"""본 영상은 전부 목록에 남긴다(사용자 12/01 "본 김에 뭔지·어떤 주제인지 정리하고 링크 적어 두면 다음에 바로 쓰면 되잖아").

종류(kind): animal 동물, kpop K팝(--who 그룹·--animal 칸 대신 --subject 멤버), drama 드라마(--subject 작품명), food 음식.
목록: ~/programming/vibecoding/쇼츠/clips/catalog.csv (링크 기준 중복 없음, 다시 보면 칸을 덮어씀)
  clip_catalog.py add --url U --kind animal|kpop|drama|food --src tiktok --who @acc --animal dog --what "문 열어 주니 도망감" \
      --topics "탈출,배신" --why 웃김 --funny 12.3-15.0 --views 1200000 --dur 18 --dl yes --note ".."
  clip_catalog.py find dog 탈출        # 모든 낱말이 들어간 줄(조회수 순)
  clip_catalog.py topics               # 주제별 개수 → 5개 넘는 주제는 바로 TOP5 가능
  clip_catalog.py used --url U --short an-en-xxx   # 쓴 쇼츠 표시(같은 클립 반복 방지)
"""
import argparse, csv, sys
from collections import Counter
from datetime import date
from pathlib import Path

CAT = Path.home() / "programming/vibecoding/쇼츠/clips/catalog.csv"
COLS = ["url", "kind", "src", "who", "subject", "animal", "what", "topics", "funny", "views", "dur", "dl", "license", "used_in", "seen", "note", "why"]


def load():
    if not CAT.exists():
        return []
    return list(csv.DictReader(CAT.open(encoding="utf-8")))


def save(rows):
    CAT.parent.mkdir(parents=True, exist_ok=True)
    with CAT.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, COLS); w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in COLS})


ap = argparse.ArgumentParser()
sub = ap.add_subparsers(dest="cmd", required=True)
a = sub.add_parser("add")
for c in COLS:
    if c not in ("seen", "used_in"):
        a.add_argument("--" + c, default="", required=(c in ("url", "what", "topics", "why")))  # why = 인기 이유(웃김·감동·슬픔·놀라움…, 사용자 12/02)
f = sub.add_parser("find"); f.add_argument("words", nargs="+")
tp = sub.add_parser("topics"); tp.add_argument("--kind", default="")
u = sub.add_parser("used"); u.add_argument("--url", required=True); u.add_argument("--short", required=True)
o = ap.parse_args()
rows = load()
by = {r["url"]: r for r in rows}

if o.cmd == "add":
    r = by.get(o.url, {"used_in": ""})
    for c in COLS:
        v = getattr(o, c, None)
        if v:
            r[c] = v
    r["seen"] = str(date.today())
    if o.url not in by:
        rows.append(r)
    save(rows); print("OK", len(rows))
elif o.cmd == "find":
    ws = [w.lower() for w in o.words]
    hit = [r for r in rows if all(w in " ".join(r.values()).lower() for w in ws)]
    def _views(v):  # 12/11 '650만'·'조회수 1,301만'·'370K'가 섞여 find가 죽던 것
        import re as _re
        s = str(v or "").replace(",", "").replace("조회수", "").strip()
        m = _re.match(r"([\d.]+)\s*(억|만|천|[KkMmBb])?", s)
        if not m:
            return 0
        return float(m.group(1)) * {"억": 1e8, "만": 1e4, "천": 1e3, "k": 1e3, "m": 1e6, "b": 1e9}.get((m.group(2) or "").lower(), 1)
    hit.sort(key=lambda r: -_views(r.get("views")))
    for r in hit:
        print(f'{r["views"] or "-":>10} | {r.get("kind","")} | {r.get("subject") or r["animal"]} | {r["what"]} | {r["topics"]} | {r.get("why","")} {r["funny"]} | dl={r["dl"]} | used={r["used_in"] or "-"} | {r["url"]}')
    print(f"{len(hit)}개")
elif o.cmd == "topics":
    c = Counter(t.strip() for r in rows if not o.kind or r.get("kind") == o.kind for t in r["topics"].split(",") if t.strip())
    for t, n in c.most_common():
        print(f"{n:>3} {t}")
elif o.cmd == "used":
    if o.url not in by:
        sys.exit("목록에 없는 링크")
    r = by[o.url]; r["used_in"] = ",".join(x for x in [r.get("used_in", ""), o.short] if x)
    save(rows); print("OK")
