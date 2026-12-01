#!/bin/bash
# 일본 크롬 수집을 끝까지 돌리고(DONE 줄이 나오고 로봇 확인이 없을 때만) 국내로 넘어간다. 한 번에 하나만 돈다(같은 탭 이름을 써서 동시에 돌면 서로 화면을 읽는다).
cd "$(dirname "$0")"
python3 - <<'PY'
import json,glob
for f in glob.glob('jp-test/y2/shops_*.json'):
    S=json.load(open(f)); ch=0
    for s in S:
        if s.get('place_far_chrome',0)>100000: s.pop('place_far_chrome'); ch=1
    if ch: json.dump(S,open(f,'w'),ensure_ascii=False,indent=1)
PY
(cd jp-test && python3 places_chrome.py 5000 > places_chrome_run.log 2>&1)
tail -1 jp-test/places_chrome_run.log | grep -q '^DONE' || { echo "JP not done"; exit 1; }
grep -qE "BOT_CHECK|STALL_STOP" jp-test/places_chrome_run.log && { echo "JP BOT stop"; exit 1; }
cd kr-places && python3 kr_places_chrome.py >> kr_places_chrome.log 2>&1
