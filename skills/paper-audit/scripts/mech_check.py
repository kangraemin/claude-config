#!/usr/bin/env python3
"""논문 기계 검사. 걸린 것만 출력한다.

python3 mech_check.py 원고.md [--min-pages 15 --max-pages 20] [--abstract-limit 500]
                     [--abstract-words 200] [--chars-per-page 1500] [--results-dir 분석결과폴더]
"""
import argparse, re, sys
from pathlib import Path

CLICHES = ["의 핵심은", "다양한", "효과적으로", "혁신적", "를 통해", "을 통해", "시너지", "패러다임",
           "지속 가능한", "지속가능한", "에 기여", "더 나아가", "결론적으로", "주목할 만한", "중요한 시사점",
           "하는 것이 중요하다", "에 있어서", "를 가지고 있다", "살펴보고자 한다", "다각적", "획기적",
           "중요한 역할", "필수적이다", "효율적인", "체계적인"]

REF_HEAD = re.compile(r"^\s*(#+\s*)?(참고\s*문헌|References|REFERENCES|참고문헌 목록)\s*$", re.M)


def split_refs(text):
    m = REF_HEAD.search(text)
    if not m:
        return text, ""
    return text[: m.start()], text[m.end():]


def body_citations(body):
    """(저자, 연도) 형태 괄호 인용을 (성/기관, 연도)로 뽑는다."""
    cites = set()
    for grp in re.findall(r"\(([^()]*?\d{4}[a-z]?[^()]*?)\)", body):
        for part in re.split(r";", grp):
            m = re.search(r"([가-힣A-Za-z][가-힣A-Za-z.&·\s]*?)(?:\s*(?:외|et al\.?))?[,\s]+(\d{4}[a-z]?)", part.strip())
            if m:
                who = m.group(1).strip().split()[0].rstrip(".,")
                cites.add((who, m.group(2)))
    # 서술형: 홍길동(2020), Anderson(1979)
    for who, yr in re.findall(r"([가-힣]{2,4}|[A-Z][a-z]+)\s*\((\d{4}[a-z]?)[):]", body):
        cites.add((who, yr))
    return cites


def ref_entries(refs):
    entries = [l.strip() for l in refs.splitlines() if l.strip() and re.search(r"\d{4}", l)]
    keys = []
    for e in entries:
        m = re.match(r"^\s*[-*\d.\[\]]*\s*([가-힣A-Za-z][^.,(]*)[^()]{0,60}?\(?(\d{4}[a-z]?)", e)
        if m:
            keys.append((m.group(1).strip().split()[0].rstrip(".,"), m.group(2), e))
    return keys


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--min-pages", type=float)
    ap.add_argument("--max-pages", type=float)
    ap.add_argument("--abstract-limit", type=int)
    ap.add_argument("--abstract-words", type=int)
    ap.add_argument("--keywords", type=int, help="주제어 요구 개수")
    ap.add_argument("--chars-per-page", type=int, default=1500,
                    help="공백 포함 글자수/쪽 추정치 (신명조 10.5pt 160%% ≈ 1500)")
    ap.add_argument("--results-dir")
    a = ap.parse_args()
    text = Path(a.file).read_text(encoding="utf-8", errors="ignore")
    body, refs = split_refs(text)
    out = []

    # 1. 인용 ↔ 참고문헌
    cites = body_citations(body)
    rkeys = ref_entries(refs)
    if not refs:
        out.append("[치명] 참고문헌 절을 못 찾음 (제목 '참고문헌'/'References')")
    else:
        rset = {(w, y) for w, y, _ in rkeys}
        rnames = {(w[:2] if re.match('[가-힣]', w) else w.lower(), y) for w, y in rset}
        def norm(w, y): return (w[:2] if re.match('[가-힣]', w) else w.lower(), y)
        missing = sorted(c for c in cites if norm(*c) not in rnames)
        unused = sorted((w, y) for w, y in rset if norm(w, y) not in {norm(*c) for c in cites})
        for w, y in missing:
            out.append(f"[치명] 본문 인용이 참고문헌에 없음: {w}, {y}")
        for w, y in unused:
            out.append(f"[중대] 참고문헌에 있으나 본문 인용 없음: {w}, {y}")
        # 정렬: 국내 먼저 가나다, 외국 알파벳
        names = [w for w, _, _ in rkeys]
        ko = [n for n in names if re.match('[가-힣]', n)]
        en = [n for n in names if re.match('[A-Za-z]', n)]
        if ko and en and names.index(en[0]) < names.index(ko[-1]):
            out.append("[경미] 참고문헌: 국내 문헌이 외국 문헌 뒤에 섞여 있음")
        if ko != sorted(ko):
            out.append("[경미] 참고문헌: 국내 문헌 가나다순 아님")
        if [x.lower() for x in en] != sorted(x.lower() for x in en):
            out.append("[경미] 참고문헌: 외국 문헌 알파벳순 아님")

    # 2. 초록
    m = re.search(r"(국문\s*초록|요\s*약|초\s*록)\s*\n(.+?)(\n\s*(주제어|핵심어|Key ?words|#|Ⅰ|I\.))", text, re.S)
    if m:
        n = len(re.sub(r"\s+", " ", m.group(2)).strip())
        line = f"국문초록 {n}자(공백 포함)"
        if a.abstract_limit and n > a.abstract_limit:
            out.append(f"[치명] {line} > 한도 {a.abstract_limit}")
        else:
            out.append(f"[정보] {line}")
    elif a.abstract_limit:
        out.append("[중대] 국문초록 절을 못 찾음")
    m = re.search(r"(Abstract|ABSTRACT)\s*\n(.+?)(\n\s*(Key ?words|KEY ?WORDS|#))", text, re.S)
    if m:
        w = len(m.group(2).split())
        if a.abstract_words and w > a.abstract_words:
            out.append(f"[치명] 영문초록 {w}단어 > 한도 {a.abstract_words}")
        else:
            out.append(f"[정보] 영문초록 {w}단어")
    elif a.abstract_words:
        out.append("[중대] 영문 Abstract 절을 못 찾음")
    for lab in [r"주제어|핵심어", r"Key ?words|KEY ?WORDS"]:
        mm = re.search(rf"({lab})\s*[:：]?\s*(.+)", text)
        if mm:
            k = [x for x in re.split(r"[,，;·]", mm.group(2)) if x.strip()]
            tag = "중대" if a.keywords and len(k) != a.keywords else "정보"
            out.append(f"[{tag}] {mm.group(1)} {len(k)}개" + (f" (요구 {a.keywords}개)" if tag == "중대" else ""))

    # 3. 분량
    pages = len(text) / a.chars_per_page
    tag = "정보"
    if (a.min_pages and pages < a.min_pages) or (a.max_pages and pages > a.max_pages):
        tag = "중대"
    out.append(f"[{tag}] 추정 분량 {pages:.1f}쪽 (전체 {len(text)}자 ÷ {a.chars_per_page}). 표·그림 공간 미반영 — 최종은 렌더본 쪽수로 확인")

    # 4. 표·그림 번호
    for kind in ["표", "그림"]:
        nums = re.findall(rf"<\s*{kind}\s*(\d+(?:-\d+)?)\s*>|\[\s*{kind}\s*(\d+(?:-\d+)?)\s*\]|{kind}\s*(\d+)\s*[.:]", body)
        seen = []
        for t in nums:
            v = next(x for x in t if x)
            if v not in seen:
                seen.append(v)
        simple = [int(x) for x in seen if x.isdigit()]
        if simple and simple != list(range(1, max(simple) + 1)):
            out.append(f"[경미] {kind} 번호 순서/누락: {seen}")
        for v in seen:
            if len(re.findall(rf"{kind}\s*<?\s*{re.escape(v)}\b", body)) < 2:
                out.append(f"[경미] {kind} {v}: 본문 언급이 캡션 외에 없을 수 있음")

    # 5. 상투어
    hits = {c: len(re.findall(re.escape(c), body)) for c in CLICHES}
    hits = {k: v for k, v in hits.items() if v}
    total = sum(hits.values())
    if hits:
        tag = "중대" if total >= 5 else "경미"
        out.append(f"[{tag}] AI 상투어·번역투 {total}건: " + ", ".join(f"{k}×{v}" for k, v in sorted(hits.items(), key=lambda x: -x[1])))
    dash = body.count("—")
    if dash > 5:
        out.append(f"[경미] 대시(—) {dash}회")
    bold = len(re.findall(r"\*\*[^*]+\*\*", body))
    if bold > 10:
        out.append(f"[경미] 굵게 표시 {bold}회")

    # 6. 숫자 대조
    nums = sorted(set(re.findall(r"(?<![\w.])\d{1,3}(?:,\d{3})+(?:\.\d+)?|(?<![\w.])\d+\.\d+|(?<![\w.])\d+(?=\s*(?:%|배|명|건|원|천|만))", text.split("\n참고문헌")[0])))
    nums = [n for n in nums if not re.fullmatch(r"(19|20)\d\d", n)]
    if a.results_dir:
        blob = ""
        for f in Path(a.results_dir).rglob("*"):
            if f.is_file() and f.suffix.lower() in (".csv", ".txt", ".md", ".json", ".log", ".tsv") and f.stat().st_size < 20_000_000:
                blob += f.read_text(encoding="utf-8", errors="ignore") + "\n"
        blob_n = blob.replace(",", "")
        notfound = [n for n in nums if n.replace(",", "") not in blob_n]
        out.append(f"[정보] 본문 수치(소수·큰수·%·단위 붙은 수) {len(nums)}개 중 결과 파일에서 못 찾은 것 {len(notfound)}개")
        if notfound:
            out.append("[중대] 결과 파일에 없는 수치(인용·공개통계인지 사람이 확인): " + ", ".join(notfound[:60]))
    else:
        out.append(f"[정보] 본문 수치(소수·큰수·%·단위 붙은 수) {len(nums)}개 — --results-dir 없이 대조 안 함")

    print("\n".join(out) if out else "걸린 것 없음")


if __name__ == "__main__":
    main()
