#!/usr/bin/env python3
"""realtime.py <live.json> — GA 실시간(최근 30분 접속자) 합계를 live.json에 'rt'로 더한다.
GA4 일별 표는 오늘 숫자를 몇 시간 늦게 채운다(12/06 02:55 갱신: 일별 전부 0, 실시간 9명).
그래서 '지금' 판이 0이어도 실제 접속이 있는지 같이 보인다(사용자 12/06 "지금숫자로갱신눌럿는데 전부 0인데맞아 ?")."""
import json, sys
sys.path.insert(0, '/Users/ram/.claude/scripts')
import ga_daily_report as g
from google.oauth2 import service_account
from google.analytics.data_v1beta import BetaAnalyticsDataClient
from google.analytics.data_v1beta.types import RunRealtimeReportRequest, Metric

p = sys.argv[1]
meta = json.load(open(p))
cred = service_account.Credentials.from_service_account_file(str(g.SA), scopes=['https://www.googleapis.com/auth/analytics.readonly'])
cl = BetaAnalyticsDataClient(credentials=cred)
tot = 0
for pid, _ in g.properties(cred):
    try:
        rt = cl.run_realtime_report(RunRealtimeReportRequest(property=f'properties/{pid}', metrics=[Metric(name='activeUsers')]))
        tot += sum(int(float(x.metric_values[0].value)) for x in rt.rows)
    except Exception:
        pass
meta['rt'] = tot
json.dump(meta, open(p, 'w'))
print('RESULT: OK rt', tot)
