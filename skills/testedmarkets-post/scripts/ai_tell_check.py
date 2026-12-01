#!/usr/bin/env python3
"""영어 글의 AI 티를 숫자로 잰다. 사용: ai_tell_check.py <글.md|mdx> [--json]
FAIL = 금지 표현이 하나라도 있거나 기준을 넘음. 종료 코드 1.
기준은 우리가 정한 값이다(통과 = 흔한 AI 표현이 없다는 뜻일 뿐, 잘 썼다는 뜻이 아니다)."""
import re, sys, json, statistics

PHRASES = [  # 흔한 AI 문구. 대소문자 무시, 단어 경계
    r"delve", r"tapestry", r"testament to", r"in today'?s (fast-paced|ever-changing)", r"navigat\w* the (complex|world)",
    r"it'?s worth noting", r"it is worth noting", r"it'?s important to note", r"notably,", r"importantly,",
    r"here'?s the (thing|catch|kicker)", r"the catch is", r"the (key|real) takeaway", r"the takeaway is",
    r"the difference is the useful", r"the useful part", r"hide how", r"the hard kind",
    r"let'?s (dive|unpack|break it down)", r"dive into", r"in conclusion", r"in summary,", r"at the end of the day",
    r"game[- ]changer", r"unlock", r"leverage (the|this|our)", r"robust", r"seamless", r"paradigm",
    r"a (stark|sobering) reminder", r"double-edged sword", r"buckle up", r"spoiler:", r"plot twist",
    r"not just .{1,40}, but", r"isn'?t just .{1,40}[,;—-] it'?s", r"when it comes to",
    r"the bottom line is", r"simply put", r"make no mistake", r"rest assured",
]
def body(s):
    s = re.sub(r'(?s)^---.*?---', '', s, count=1)          # frontmatter
    s = re.sub(r'(?m)^import .*$', '', s)
    s = re.sub(r'(?s)<\w+[^>]*?/>', '', s)           # 컴포넌트
    return s

def main(p):
    raw = open(p, encoding='utf-8').read()
    fm = re.search(r'(?s)^---(.*?)---', raw); fmt = fm.group(1) if fm else ''
    text = body(raw) + '\n' + fmt
    words = re.findall(r"[A-Za-z][A-Za-z'-]*", body(raw)); n = max(len(words), 1)
    hits = []
    for ph in PHRASES:
        for m in re.finditer(r'\b' + ph, text, re.I):
            line = text[:m.start()].count('\n') + 1
            hits.append((ph, text[max(0, m.start()-30):m.end()+30].replace('\n', ' ')))
    prose = [l for l in body(raw).splitlines() if l.strip() and not l.lstrip().startswith(('#', '-', '|', '<', '{'))]
    sents = [x for x in re.split(r'(?<=[.!?])\s+', ' '.join(prose)) if len(x.split()) > 2]
    lens = [len(x.split()) for x in sents]
    openers = {}
    for x in sents:
        k = ' '.join(x.split()[:2]).lower(); openers[k] = openers.get(k, 0) + 1
    top = max(openers.items(), key=lambda kv: kv[1]) if openers else ('', 0)
    m = dict(
        words=len(words),
        em_dash_per_1k=round(body(raw).count('—') / n * 1000, 2),
        colon_reveal=len(re.findall(r'(?m)^[A-Z][^:\n]{0,40}: [A-Z]', ' '.join(prose))),
        triplets_per_1k=round(len(re.findall(r'\b\w+, \w+,? and \w+\b', ' '.join(prose))) / n * 1000, 2),
        sent_len_sd=round(statistics.pstdev(lens), 1) if lens else 0,
        top_opener=f'{top[0]} x{top[1]}', top_opener_share=round(top[1] / max(len(sents), 1), 3),
        rhetorical_q=len(re.findall(r'\?\s', ' '.join(prose))),
        phrase_hits=len(hits),
    )
    rules = [('phrase_hits', m['phrase_hits'] == 0, '금지 표현 0개'),
             ('em_dash_per_1k', m['em_dash_per_1k'] <= 1.0, '줄표(—) 1,000단어당 1개 이하'),
             ('triplets_per_1k', m['triplets_per_1k'] <= 3.0, '"A, B and C" 3개 나열 1,000단어당 3개 이하'),
             ('sent_len_sd', m['sent_len_sd'] >= 4.0, '문장 길이 표준편차 4단어 이상(길이가 고르면 AI 같다)'),
             ('top_opener_share', m['top_opener_share'] <= 0.08, '같은 두 단어로 시작하는 문장 8% 이하'),
             ('rhetorical_q', m['rhetorical_q'] <= 3, '본문 수사 의문문 3개 이하')]
    bad = [r for r in rules if not r[1]]
    if '--json' in sys.argv: print(json.dumps(dict(metrics=m, fail=[r[0] for r in bad], hits=hits), ensure_ascii=False)); return 1 if bad else 0
    for k, v in m.items(): print(f'{k}: {v}')
    for ph, ctx in hits: print(f'  HIT {ph!r}: …{ctx}…')
    for r in rules: print(('PASS ' if r[1] else 'FAIL ') + r[2])
    print('결과:', 'FAIL' if bad else 'PASS')
    return 1 if bad else 0

if __name__ == '__main__':
    sys.exit(main(sys.argv[1]))
