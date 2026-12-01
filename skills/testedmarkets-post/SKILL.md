---
name: testedmarkets-post
description: testedmarkets.com(영어 투자 백테스트 블로그, 레포 ~/programming/vibecoding/수익형블로그)에 글을 쓰거나 고칠 때 반드시 쓴다. 쓰기 전에 library 백테스트 기록을 원본 실행 결과(stock-bot·coinbot goal100_runs 등)와 다시 대조하고, 숫자 대조 스크립트와 독립 에이전트 퇴고를 거친 뒤 개발 서버에 올린다. "testedmarkets 글", "백테스트 글 써", "수익형 블로그 글", "다음 글 써", "글 늘려", "퇴고해" 같은 말에 트리거.
---

# testedmarkets 글쓰기

왜 이 스킬이 있나
- 2026-11-11 Sell in May 글이 480단어로 너무 짧았다("야 너무짧지않아").
- 글의 숫자는 library 노트에서 왔는데, library 노트는 원본을 요약한 것이라 과장·누락이 생긴다.
- 실제로 원본과 맞춰 보니 "9월은 모든 시대 최하위"(원본: 1872~1927은 10위), "효과가 사라진다"(원본: +0.12로 줄어듦)가 과장이었다.
- library에는 "챔피언 전략이 재검증에서 붕괴" 사례도 있다(`library/finance/equity/overfitting-validation/library-champion-collapses-under-selection-bonferroni.md`).

## 1. 주제와 원본 찾기

1. `library_search`로 주제를 찾고 노트 전문을 읽는다.
2. 노트 frontmatter `sources`에서 원본을 찾는다.
   - 보통 `stock-bot/goal100_runs/iters/iter_NNN/`(report.md, run*.py, run*_output.md)
   - 또는 `coinbot/goal100_runs/iters/iter_NNN/`
   - 레포 위치: `~/programming/vibecoding/stock-bot`, `~/programming/vibecoding/coinbot`
3. 후속 검증 iter(노트 '후속 검증' 절)도 같이 찾는다.
   - 글감·원본은 goal100만이 아니다(2026-11-11 "100번밖에안했다고 ????"). stock-bot은 `book/`(전체 실험 역사, 약 50,000 스윙 백테스트·2,590 재정량화), `ralph-x-runs/*`(반복 실험 약 4,200회), `goal1500_runs/`, `hypothesis/*`(42개), `analysis/`도 본다. coinbot은 `ralph-x-runs/`, `hypothesis/`, `experiments/`, `docs/`, `verifications/`.
4. 원본이 없으면 그 숫자는 쓰지 않는다. 노트만 근거로 쓰지 않는다.

## 2. 기록 재검증 (쓰기 전에 반드시)

A. 원본 대조
- 쓸 숫자마다 원본 `report.md`·`*_output.md`의 줄을 찾아 메모한다(파일:줄).
- 노트와 원본이 다르면 원본을 따른다. 노트도 고친다(library 커밋).
- 원본의 단서를 같이 적는다: 거래 부족, 가격지수 vs 총수익, 상위 k년 제거 결과, 다중비교, 표본 이전 결과.

B. 다시 돌리기
- 원본 스크립트가 있고 데이터가 캐시돼 있으면 다시 돌려 핵심 숫자 3~5개가 같은지 본다.
- 10분 넘게 걸리거나 데이터 다운로드가 필요하면 건너뛰고, 건너뛴 이유를 보고에 쓴다.
- 결과가 다르면 글을 쓰지 않고 원인부터 찾는다. library 노트에 재검증 결과를 남긴다.
- 실행법(stock-bot): iter 폴더에서 `../../../.venv/bin/python run.py > <scratchpad>/rerun.txt`, 그다음 `diff <(grep -v '^[[:space:]]*$' run_output.md) <(grep -v '^[[:space:]]*$' <scratchpad>/rerun.txt)`.
- Shiller xls를 읽는 iter는 xlrd가 없어 멈춘다. 남의 venv를 건드리지 말고 `pip install --target <scratchpad>/pylib xlrd` 후 `PYTHONPATH=<scratchpad>/pylib`로 돌린다.
- 데이터 캐시가 같으면 재실행 일치는 "코드·캐시가 그대로"라는 뜻일 뿐이다. 새 데이터로 다시 받은 검증은 아니다.
- 예: iter 24(Halloween)는 2026-11-11 재실행 결과 run·run2 숫자가 원본과 똑같았다(pandas 경고만 다름).

B2. 스크립트 버그 감사 (재실행 일치와 별개로 반드시)
- 재실행이 같은 숫자를 내도 코드에 버그가 있으면 같은 틀린 숫자가 나온다. 그래서 코드 자체를 본다.
- 독립 에이전트(model opus)에게 원본 스크립트와 그 스크립트가 부르는 공용 함수를 감사시킨다. 레포 파일은 수정 금지이고, 테스트는 scratchpad에서만 돌린다.
- 볼 것:
  - 룩어헤드: 같은 날 종가로 신호를 내고 그날 체결하는지, 200일선 지연, 달·반기 경계 교체일, walk-forward가 적용 연도 자료를 쓰는지
  - 수익 계산: 로그·단순 수익 혼용, 레버 일복리, 차입비·보수의 일할, 현금 금리 단위, 교체마다 비용
  - 데이터: 총수익 합성·SPY 이음매 점프, ffill로 생긴 가짜 수익, 시작·끝 부분 연도, 통화와 가격지수
  - 통계: 겹치는 창의 t값, 상위 k년 제거, 부트스트랩·위약, CAGR·MDD 공식
- 확인 테스트:
  - 항상 1x 전략이 B&H와 같은지
  - 신호를 하루 늦춰도 결과가 크게 안 변하는지
  - 글에 쓸 핵심 숫자 3~5개를 독립 코드로 다시 계산
- 결과는 '확인된 버그 / 의심 / 문제없음'으로 받는다. 버그가 글 숫자를 바꾸면 원본 결과 대신 고친 계산을 쓰고, library 노트를 정정한다.

C. 결론 과장 점검
- "사라진다", "모든", "항상", "증명" 같은 단어는 원본 숫자로 정말 그런지 본다.
- 통계 유의성이 약하면(p > .05, 상위 몇 년 빼면 0) 글에서도 "not reliable"로 쓴다.

## 3. 글 쓰기

파일: `src/content/tests/<slug>.mdx`(차트 컴포넌트를 쓰려고 mdx). 처음엔 `draft: true`.

frontmatter (src/content.config.ts 스키마)
- title, description, verdict(한 문장 답), pubDate, markets, period
- description은 40~170자(검색 점검 기준). 쓴 뒤 글자 수를 잰다.
- dataThrough: 데이터 마지막 달(예: "October 2026"). 글 위에 "Data through"로 뜨고 AI가 신선도로 본다.
- faq: 검색하는 사람이 실제로 칠 질문 3~4개(q, a). 답은 본문 숫자만 쓰고 첫 문장에 바로 답한다. 글 아래 질문·답과 FAQPage 구조화 데이터로 나간다.
- 내용을 크게 고치면 updatedDate를 넣는다(dateModified·sitemap lastmod).
- 발행 배포 뒤 `python3 ~/.claude/skills/seo-geo-audit/scripts/audit.py https://testedmarkets.com`으로 FAIL·WARN 0을 확인하고, site-launch `gsc_request_index.py`로 새 글 색인을 요청한다.
- keyResults 최대 3개, chart(rows: label, value, highlight)
- image(src, alt, credit) 필수: 메인 목록·글 상단·공유 미리보기(og:image)에 쓴다(2026-11-11 "메인에 미리보기없으니까 봄 휑함").
  - 무료 사진은 Openverse API `https://api.openverse.org/v1/images/?q=<주제>&license=cc0,pdm&aspect_ratio=wide` 에서 고른다(키 불필요). 위키미디어 원본은 Commons API extmetadata로 라이선스를 다시 확인한다.
  - 1200×630으로 잘라 `public/images/tests/<slug>.jpg`(품질 82)에 둔다. 잘린 그림을 직접 보고 주제(해변·차트 등)가 보이는지 확인한다.
  - credit은 "Photo: <작가>, CC0, via <출처>".
- 숫자는 전부 원본에 있어야 한다

분량과 구성
- 본문 1,200~2,000단어. 480단어는 짧다고 지적받았다.
- 첫 문단에 규칙 설명, 바로 뒤에 우리가 물은 질문.
- 순서: How we tested → 패턴이 살아남았나 → 표본 이전 → 실제 돈(표) → 변형(레버리지 등) → 다른 시장 → 독자가 할 일 → Bottom line.
- 표 하나에 전략 비교(Growth / yr, Worst drop).

'How we tested' 절 (2026-11-11 "테스트 어케햇는지 좀 더 자세히안적어도되나" → 보강 후 "앞으로저렇게 적도록")
- 소제목 4개로 나눈다. 내용은 전부 원본 report.md의 데이터·타임프레임·표본 구분 줄에서 가져온다.
- `### The rule`
  - 규칙을 정확히 쓴다: 무엇을 언제 사고파는지, 어느 날 어느 가격(예: 4월·10월 마지막 거래일 종가)에 바꾸는지
  - 그날 미리 알 수 있는 정보만 썼는지 쓴다(미래 정보를 안 썼다는 설명)
  - 1년에 몇 번 거래하는지
  - 거래 비용, 현금 이자, 레버리지 차입비·보수, 세금 포함 여부
- `### The data`
  - 시장·지수, 배당 포함 여부, 일봉·월봉, 시작·끝 날짜
  - 데이터를 이어 붙인 지점(예: 1993년부터 SPY)
  - 현금 이자 출처를 시기별로
  - 데이터의 약점(가격지수라 배당 빠짐, 월평균가라 흐림, 통화)
- `### Three periods`
  - 기간을 나눈 이유를 기간마다 한 줄씩, 목록으로 쓴다(논문 이전, 논문 기간, 논문 이후 등)
  - 논문 이후가 왜 깨끗한 검사인지 쓴다
- `### How we checked for luck`
  - 실제로 돌린 검사만 목록으로 쓴다: 가장 좋은 해 빼기, 시장 대신 연도 세기, 달력 옮기기(위약 검사), 같은 평균 노출 비교, 연도를 무작위로 다시 뽑기
  - 검사마다 무엇을 했는지 한 문장, 왜 하는지 한 문장
- 폰 390px에서 표는 글자가 잘린다. 이 절의 설명은 표 대신 목록으로 쓴다.
- 목록 앞머리만 굵게 쓰지 않는다(한 문장 안에 굵기 섞기 금지).
- 원본에서 돌리지 않은 검사는 쓰지 않는다. 결과를 모든 항목에 다 돌린 게 아니면 "the main results"처럼 범위를 맞춘다.

본문 차트 (2026-11-11 "숫자가 막 적혀있는데 너무 읽기 힘든데", "막대 차트 뿐 아니라 다른것들도, 경제학 보고서처럼")
- 글 파일은 `.mdx`. 숫자 2개 이상을 비교하는 절마다 차트 하나를 붙인다.
- 컴포넌트(`src/components/`), 무엇에 쓰나:
  - `BarChart`: 몇 개 항목 크기 비교(전략별 연 성장률 등)
  - `LineChart`: 시간 흐름($10,000이 얼마가 됐나). `area`를 주면 고점 대비 하락폭(회색 면 + 초록 선)
  - `ColumnChart`: 0 위아래로 오르내리는 연도별·월별 값(해마다 겨울−여름, 달마다 평균 수익). 강조 막대에만 값이 적힌다
  - `ScatterChart`: 전략별 성장률과 최대 하락을 한 번에(위·오른쪽이 좋음). 라벨이 겹치면 `side: "left"`
- 강조(초록)는 차트마다 본문이 말하는 것 하나만. 나머지는 회색.
- 데이터는 원본 스크립트를 scratchpad에 복사해 다시 계산한다. 글 숫자와 같은지(예: 최종 금액·최대 하락·평균 차이) 맞춰 본 뒤에 넣는다.
- 제목에 시장·기간을, 출처 줄에 데이터·비용 가정을 쓴다.
- 확인: Playwright로 chromium·webkit 둘 다, 390px·1280px로 `figure.chart`를 하나씩 찍어 직접 본다. 잘림·겹침(축 끝 눈금, 음수 막대 값과 x 라벨)이 자주 나왔다.
- t값·p값·OOS 같은 말은 쓰지 않거나 한 번 풀어 쓴다("not statistically reliable").

문체
- 쉬운 영어, 짧은 문장. 한 문단 2~4문장.
- 금지: "It's worth noting", "In conclusion", "Let's dive in", 세 개 나열 습관, 근거 없는 조언.
- 투자 권유 금지. 사이트 푸터에 Not investment advice가 있다.
- 이름 붙인 연구·인물은 실제 있는 것만(예: Bouman and Jacobsen 2002).

## 4. 검사

1. 숫자 대조 스크립트 (FAIL이면 고친다)
   ```bash
   python3 ~/.claude/skills/testedmarkets-post/scripts/claims_check.py src/content/tests/<slug>.md <원본 report.md> <원본 *_output.md ...>
   ```
   - 글의 숫자를 원본 숫자와 반올림 허용으로 맞춘다. 연도와 0~12 정수는 대조하지 않는다.
   - PASS는 "숫자가 원본 어딘가에 있다"일 뿐이다. 맞는 맥락인지는 다음 단계가 본다.
2. 독립 에이전트 퇴고 (Agent, model opus, 글 수정 금지·보고만)
   - 우리 결론을 알려 주지 않는다. 글 경로와 원본 경로만 준다.
   - 두 패스를 나눈다: ① 원본 대조 사실 검사(파일:줄 근거) ② 처음 검색으로 온 독자로서 읽기·AI티·빠진 것.
   - 결과의 사실 오류·과장은 전부 고친다. 읽기 지적은 판단해서 반영한다.
   - 반영 전에 지적이 인용한 원본 줄을 직접 열어 맞는지 본다.
   - 예: Sell in May는 숫자 대조 PASS 뒤에도 퇴고에서 과장·누락 20여 건이 나왔다(미국 지수 4개를 '해외'로 셈, 이긴 레버 ETF만 보여 줌, 'Before 1970 no gap'이 실제 +0.7 등).
   - 첫 화면 'The short answer'는 keyResults 첫 줄이다. 첫 줄에 답(No/Yes + 핵심 숫자)을 둔다.
3. AI 티 검사(숫자): `python3 ~/.claude/skills/testedmarkets-post/scripts/ai_tell_check.py src/content/tests/<slug>.mdx` → FAIL이면 고친다.
   - 금지 표현 0개(퇴고에서 잡힌 표현을 목록에 계속 더한다), 줄표 1,000단어당 1개 이하, 3개 나열 1,000단어당 3개 이하, 문장 길이 표준편차 4 이상, 같은 시작 8% 이하, 수사 의문문 3개 이하.
   - 통과는 흔한 AI 표현이 없다는 뜻일 뿐이다. 독립 퇴고 ②는 그대로 한다.
   - 검증: 11/13 CEO 글 초안에서 퇴고가 잡은 AI 표현 5개를 전부 잡았다.
4. 타입 검사와 빌드: `npm run check`, `npm run build:dev`

## 5. 올리기

- 개발 서버: `bash scripts/deploy.sh dev` → https://dev.testedmarkets.pages.dev/tests/<slug> (아이디 preview, 비밀번호는 레포 `.env` DEV_PASSWORD)
- 폰 화면 검사: `python3 ~/.claude/skills/no-ai-look-design/scripts/ai_look_check.py "https://preview:<pw>@dev.testedmarkets.pages.dev/tests/<slug>" --width 390`
- 상용 공개는 검증 관문을 반드시 거친다(사용자 11/13 "올리기 전에 검증 단계 꼭 넣고"). deploy.sh prod를 직접 부르지 않는다.
  1. 4단계(숫자 대조·독립 퇴고·빌드)를 끝내고 `draft: true`를 지운다.
  2. `ALLOW="500 95" bash ~/.claude/skills/testedmarkets-post/scripts/publish.sh verify <slug> <원본파일...>` → 제목(꼬리 포함 70자)·설명 40~170자·**초안 아닌 다른 글이 상용에 없으면 중단**·숫자 대조·타입검사·상용 빌드. 통과하면 도장.
  3. 글 파일 개별 add·커밋·푸시.
  4. `bash ~/.claude/skills/testedmarkets-post/scripts/publish.sh publish <slug>` → 도장이 지금 글과 같을 때만 상용 배포·200·SEO 점검·구글/빙 색인·텔레그램.
- 커밋만 되고 상용에 안 나간 글은 `draft: true`로 둔다. 안 그러면 다음 배포에 같이 나간다(11/13 비트코인 글이 CEO 글과 함께 나갈 뻔함).
- 커밋은 글 파일만 개별 add.

## 6. 보고

```
<글 제목>
- 분량 N단어
- 원본 대조: 숫자 N개 PASS, 고친 과장 N곳
- 다시 돌리기: 일치 / 건너뜀(이유)
- 독립 퇴고: 판정, 반영 N건
- 개발 서버 링크
```

## 자동 발행 (월·수·금 10:00)
- `tmux -L gh` 세션 `testedmarkets-blog`에서 `scripts/auto_loop.sh`가 돈다(caffeinate). 로그 `~/.cache/testedmarkets-auto/logs/`.
- 회차마다 `scripts/auto_run.sh <날짜>`: claude -p 1회(`auto_prompt.md`, 1~4단계를 작업 폴더에) → 셸이 타입검사·빌드·커밋·푸시·상용 배포·200 확인·SEO 점검·구글/빙 색인 요청·글감 목록 표시·텔레그램 알림.
- 구글 색인 요청이 할당량에 걸린 주소는 `~/.cache/testedmarkets-auto/gsc_pending.txt`에 남아 다음 회차에 다시 낸다.
- 시험: `DRY=1 bash scripts/auto_run.sh <날짜>`(작업 폴더에 result.json·글·사진을 미리 두면 빌드까지만 하고 되돌린다).
- 루프가 꺼졌으면: `tmux -L gh new-session -d -s testedmarkets-blog "caffeinate -is bash ~/.claude/skills/testedmarkets-post/scripts/auto_loop.sh"`.
