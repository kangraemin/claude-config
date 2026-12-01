"""claude.ai/settings/usage 글자를 읽는다. 사용: claude_usage.py --profile "Profile 1" """
import sys, time
sys.path.insert(0, "/Users/ram/.claude/skills/chrome-direct/scenarios")
from _common import js, parser, tab
a = parser("claude_usage").parse_args()
with tab("https://claude.ai/settings/usage", a) as tid:
    time.sleep(8)
    t = js(tid, "return location.href + '\\n' + document.body.innerText")
    i = t.find("사용")
    print(t[:60]); print(t[max(0,i):i+1800] if i >= 0 else t[:1800])
