"""Figma get_design_context 결과에서 텍스트 노드를 뽑아 design/texts/<name>.json 으로 저장한다.

usage: extract-texts.py <design_context 저장 파일(.txt 또는 MCP 결과 JSON)> <out.json> [node_id]

MCP 결과가 너무 커서 파일로 저장된 경우(JSON 배열 [{type,text}])와 코드 텍스트를 그대로 저장한 경우 모두 읽는다.
<p>/<li> 안 문구를 순서대로 모은다. 같은 문구는 한 번만 남긴다.
"""
import html
import json
import re
import sys

src, out = sys.argv[1], sys.argv[2]
node = sys.argv[3] if len(sys.argv) > 3 else None
raw = open(src, encoding='utf-8').read()
try:
    raw = ''.join(x.get('text', '') for x in json.loads(raw))
except (ValueError, AttributeError, TypeError):
    pass

texts = []
# <p> 외에 <li>(번호 목록 <ol><li><span>…) 안 문구도 모은다. <br aria-hidden /> 같은 속성 있는 br도 줄바꿈.
for m in re.finditer(r'<(p|li)\b[^>]*>(.*?)</\1>', raw, re.S):
    inner = re.sub(r'>\s+<', '><', m.group(2))  # 줄바꿈된 <span>…</span> 사이 공백이 글자 사이로 끼지 않게
    inner = re.sub(r'<br\b[^>]*>', '\n', inner)
    inner = re.sub(r'<[^>]+>', '', inner)  # <span> 등 강조 태그는 글자만
    inner = re.sub(r'\{["\'`](.*?)["\'`]\}', r'\1', inner)  # {"..."} JSX 문자열
    t = html.unescape(' '.join(inner.split()))
    if t and t not in texts:
        texts.append(t)
json.dump({'node': node, 'texts': texts}, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(f'{out}: 문구 {len(texts)}개')
