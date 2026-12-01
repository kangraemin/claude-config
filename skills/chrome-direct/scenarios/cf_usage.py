"""[읽기] Cloudflare 이번 청구기간 사용량을 서비스별로 본다(로그인된 대시보드 세션으로 GraphQL).

  cf_usage.py                 # 청구기간 시작~오늘, 워커 요청·KV 작업·D1 행 읽기/쓰기, 날짜별 최근 7일
  cf_usage.py --since 2026-11-10
요금 알림이 왔을 때 무엇이 늘었는지 찾는 용도. 2026-11-18 만듦.
"""
import json,time,sys,datetime
sys.path.insert(0,'/Users/ram/.claude/skills/chrome-direct/scenarios')
from _common import parser, run, tab
import chromectl as c
ap=parser(__doc__,submit=False); ap.add_argument("--since",default="2026-10-28"); a=ap.parse_args()
ACC="c023da92383ce204b357f6f18b86eb86"
def gql(tid,q,v):
    body=json.dumps(json.dumps({"query":q,"variables":v}))
    c.run_js(tid,f"""window.__r=null;fetch('/api/v4/graphql',{{method:'POST',credentials:'include',headers:{{'content-type':'application/json','x-cross-site-security':'dash'}},body:{body}}}).then(r=>r.text()).then(t=>window.__r=t).catch(e=>window.__r='ERR '+e)""")
    for _ in range(60):
        time.sleep(1); r=c.run_js(tid,"window.__r")
        if r and r not in("null","missing value"): return json.loads(r)
Q={
 "workers":"workersInvocationsAdaptive(limit:5000,filter:{date_geq:$s,date_leq:$e}){sum{requests cpuTimeUs} dimensions{scriptName date}}",
 "kv":"kvOperationsAdaptiveGroups(limit:5000,filter:{date_geq:$s,date_leq:$e}){sum{requests} dimensions{namespaceId actionType date}}",
 "d1":"d1AnalyticsAdaptiveGroups(limit:5000,filter:{date_geq:$s,date_leq:$e}){sum{rowsRead rowsWritten readQueries writeQueries} dimensions{databaseId date}}",
 "kvstore":"kvStorageAdaptiveGroups(limit:200,filter:{date_geq:$s,date_leq:$e},orderBy:[date_DESC]){max{byteCount keyCount} dimensions{namespaceId date}}",
 "r2store":"r2StorageAdaptiveGroups(limit:200,filter:{datetime_geq:$st,datetime_leq:$et},orderBy:[datetime_DESC]){max{payloadSize objectCount} dimensions{bucketName datetime}}",
 "r2":"r2OperationsAdaptiveGroups(limit:5000,filter:{datetime_geq:$st,datetime_leq:$et}){sum{requests} dimensions{bucketName actionType}}",
}
def main():
    e=datetime.date.today().isoformat()
    out={}
    with tab(f"https://dash.cloudflare.com/{ACC}/billing/billable-usage",a) as tid:
        time.sleep(8)
        for k,q in Q.items():
            full="query($a:String!,$s:Date!,$e:Date!,$st:Time!,$et:Time!){viewer{accounts(filter:{accountTag:$a}){x:"+q+"}}}"
            r=gql(tid,full,{"a":ACC,"s":a.since,"e":e,"st":a.since+"T00:00:00Z","et":e+"T23:59:59Z"})
            if r.get("errors"): out[k]={"error":r["errors"][0].get("message")}; continue
            out[k]=r["data"]["viewer"]["accounts"][0]["x"]
    print(json.dumps(out,ensure_ascii=False))
run(main,a,"Cloudflare 청구기간 사용량을 서비스별로 읽는다")
