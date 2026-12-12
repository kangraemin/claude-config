---
name: mibent-blog-write
description: 네이버 블로그 mibent(MIB엔터테이먼트, 마술공연·진로교육) 꼴로 사진을 보고 글(제목+본문, 스티커·인용구·굵은 줄·가운데 정렬·묶음 사진·해시태그 포함)을 쓴다. "mibent 글 써", "MIB 블로그 글", "이 사진들로 미벤트 블로그 글", "마술공연 후기 블로그 글", 네이버블로그 사이트 초안 만들기에 사용.
---

# mibent 블로그 글쓰기

위치
- 코드: /Users/ram/programming/vibecoding/네이버블로그/style/
- 규칙: guide.md (손으로 쓴 규칙) + guide_auto.md (학습 글 70개 숫자 범위·스티커 목록, learn.py stats가 만듦)
- 종류별 배운 점: learned/*.md, learned.py (글 종류 가르기 kind_of).
- 글마다 달라지는 것: gen.py habits·plan 이 같은 종류 최근 글에서 분량·소제목·사진 설명·끝 칸 버릇과 이번 글 스티커·첫머리 본보기를 뽑아 프롬프트에 넣는다.
- 쓴 뒤 확인: `python3 count.py <글 파일>` 이 글자 수와 틀 문장(banned.txt)을 찍는다.
- 학습 기록: ROUNDS.md (r11 까지).
- 꼴 정답률 99.6%는 숫자 범위 검사일 뿐이다. 원글 유사도는 62 안팎이고 주인 글끼리도 평균 65라 95는 나올 수 없다.
- 꼼꼼한 판별자는 생성 글을 전부 가려낸다. 남은 단서는 사진 장면 묘사, 오타 없음, 반듯한 짜임이다.

글 쓰기 (한 편)
- `cd /Users/ram/programming/vibecoding/네이버블로그/style`
- `python3 gen.py --photos <사진 폴더 또는 파일들> --memo "행사·장소·날짜·학교 등 사실" --out draft.txt`
- 사진은 파일 이름 숫자 순서가 글 순서다.
- 메모에 쓴 사실만 글에 들어간다. 날짜·기관 이름·인원은 메모로 꼭 준다.
- claude -p(sonnet) 1회를 쓴다. 상한 CLAUDE_P_MAX=90 (카운터 data/.claude_p_count).

결과 꼴 (markup.py)
- 첫 줄 `제목: …`, `---` 뒤 본문 표기.
- `[가운데]` 정렬, `[사진N]`·`[사진N,M]` 묶음, `[스티커 cafe_004/original_21]`, `[인용 quotation_line] 소제목`, `[구분선]`, `**굵은 줄**`.
- 글꼴·강조색은 `python3 deco.py draft.txt > deco.txt`로 입힌다.

네이버에 넣기 (임시저장까지만, 발행 금지)
- 주인 계정: `python3 owner_draft.py` (사이트 설정의 아이디·비번으로 로그인 → 사이트 초안을 임시저장).
- 아이디·비번이 아직 없으면 `owner_draft.py --wait 43200`이 기다렸다가 진행한다.
- 로그인된 블로그가 mibent가 아니면 아무것도 쓰지 않고 멈춘다.
- 다른 계정 시험: chrome-direct scenarios/naver_blog_draft.py --save.

다시 학습
- `python3 scrape.py --n 100` → `python3 learn.py stats` → `python3 evaluate.py --round rN` → `python3 blind_pairs.py rN <dir>` 후 서브에이전트 판별.
- 평가 글은 claude -p 대신 서브에이전트(fable)로 쓰면 상한을 안 쓴다. 같은 프롬프트에서 fable 이 sonnet 보다 2점 높았다.
- 결과는 ROUNDS.md에 회차마다 한 줄씩 적는다.
