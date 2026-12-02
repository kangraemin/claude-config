#!/usr/bin/env python3
"""GA 리포트 웹 상세 화면용 구글 검색어(사용자 12/2 "상세페이지에서도 구글 검색 키워드, 상위 몇 개라던가 키워드 추이라던가").

사용: python3 gsc_keywords.py [--force]
- 서비스마다 서치콘솔 최근 90일 [날짜, 검색어]를 받아
  기간별(7·28·90일) 상위 검색어(노출·클릭·평균 순위)와 상위 검색어 주별 추이를 만든다.
- 쓰는 것: ~/.cache/ga-daily/gsc-kw.json. 서치콘솔은 하루 한 번 바뀌어서 6시간 안에 만든 게 있으면 건너뛴다.
- 사이트·서비스 이름 표는 ga_daily_report.py의 GSC·GSC_SKIP을 그대로 쓴다.
"""
import datetime as dt
import json
import sys
import time
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import ga_daily_report as G

OUT = Path.home() / '.cache/ga-daily/gsc-kw.json'
WEEKS = 12
TOP = 20
TREND = 6


def fetch():
    from google.auth.transport.requests import AuthorizedSession
    from google.oauth2 import service_account
    s = AuthorizedSession(service_account.Credentials.from_service_account_file(str(G.SA), scopes=['https://www.googleapis.com/auth/webmasters.readonly']))
    have = {x['siteUrl'] for x in s.get('https://www.googleapis.com/webmasters/v3/sites', timeout=30).json().get('siteEntry', [])}
    end = dt.date.today()
    start = end - dt.timedelta(days=95)
    acc = {}  # 서비스 → {(날짜, 검색어): [노출, 클릭, 순위×노출]}
    for site, svc in G.GSC.items():
        if site not in have:
            continue
        url = f'https://www.googleapis.com/webmasters/v3/sites/{urllib.parse.quote(site, safe="")}/searchAnalytics/query'
        flt = [{'filters': [{'dimension': 'page', 'operator': 'notContains', 'expression': p} for p in G.GSC_SKIP[site]]}] if site in G.GSC_SKIP else []
        rows, off = [], 0
        while True:
            r = s.post(url, json={'startDate': str(start), 'endDate': str(end), 'dimensions': ['date', 'query'], 'rowLimit': 25000, 'startRow': off,
                                  'dimensionFilterGroups': flt}, timeout=60).json().get('rows', [])
            rows += r
            if len(r) < 25000:
                break
            off += 25000
        a = acc.setdefault(G.short(svc), {})
        for r in rows:
            v = a.setdefault(tuple(r['keys']), [0, 0, 0])
            v[0] += r['impressions']; v[1] += r['clicks']; v[2] += r['position'] * r['impressions']
    return acc


def summarize(rows):
    """{(날짜, 검색어): [노출, 클릭, 순위×노출]} → 상세 화면 데이터. 기간은 서치콘솔 마지막 날 기준(2~3일 늦음)."""
    if not rows:
        return None
    last = max(dt.date.fromisoformat(d) for d, _ in rows)

    def top(days):
        lo = last - dt.timedelta(days=days - 1)
        by = {}
        for (d, q), v in rows.items():
            if dt.date.fromisoformat(d) >= lo:
                b = by.setdefault(q, [0, 0, 0])
                b[0] += v[0]; b[1] += v[1]; b[2] += v[2]
        e = sorted(by.items(), key=lambda kv: (-kv[1][0], -kv[1][1], kv[0]))[:TOP]
        return [[q, round(v[0]), round(v[1]), round(v[2] / v[0], 1) if v[0] else None] for q, v in e]

    # 주별 추이: 마지막 날로 끝나는 7일 묶음 12개. 하루치는 1~2회라 들쭉날쭉해서 주 단위로 본다.
    wk = [last - dt.timedelta(days=7 * (WEEKS - 1 - i)) for i in range(WEEKS)]  # 각 주의 끝날

    def week(d):
        n = (last - d).days // 7
        return WEEKS - 1 - n if n < WEEKS else None

    t90 = top(90)
    trend = []
    for q, *_ in t90[:TREND]:
        imp, pos = [0] * WEEKS, [0] * WEEKS
        for (d, qq), v in rows.items():
            if qq != q:
                continue
            i = week(dt.date.fromisoformat(d))
            if i is not None:
                imp[i] += v[0]; pos[i] += v[2]
        trend.append({'q': q, 'imp': [round(x) for x in imp], 'pos': [round(p / i, 1) if i else None for p, i in zip(pos, imp)]})
    return {'last': str(last), 'weeks': [str(w) for w in wk], 'top': {'7': top(7), '28': top(28), '90': t90}, 'trend': trend}


def main():
    if OUT.exists() and time.time() - OUT.stat().st_mtime < 6 * 3600 and '--force' not in sys.argv:
        print('RESULT: SKIP fresh')
        return
    data = {k: v for k, v in ((k, summarize(r)) for k, r in fetch().items()) if v}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    tmp = OUT.with_suffix('.tmp')
    tmp.write_text(json.dumps(data, ensure_ascii=False))
    tmp.replace(OUT)
    print(f'RESULT: OK services={len(data)}')


if __name__ == '__main__':
    main()
