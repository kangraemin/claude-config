# testedmarkets 글감 목록 (2026-11-11 레포 직접 조사)

출처: stock-bot·coinbot 레포 파일 직접 조사(library 요약 아님). 숫자는 조사 에이전트가 원본에서 옮긴 것이다. 쓰기 전에 SKILL.md 2단계 재검증을 그대로 한다.

## 발행
- [ ] bitcoin-lump-sum-vs-dca: 레포에 글·사진 있음(draft: true). 다음 발행 차례에 publish.sh verify 통과 후 올린다(사용자 11/13)
- [x] Sell in May (stock-bot goal100 iter 24, 2026-11-11)
- [x] buy-the-dip (주식 iter 2·3·58, 2026-11-12) — 1순위 1번. 주식 일시금 vs 분할은 이 글에 들어갔다

## 1순위 — 숫자 확실, 재실행 가능, 검색 많음
1. buy the dip — 주식 goal100 iter 2·3·58 + 코인 iter 2(상장폐지 포함 677개 코인에서 −12% 다음 날 반등 없음, 생존 코인만 보면 있음). 경로 coinbot/goal100_runs/iters/iter_002/report.md
2. lump sum vs DCA — (주식 부분은 buy-the-dip에 이미 있음. 쓰려면 코인 iter 9만으로 "bitcoin lump sum vs DCA") 주식 iter 58(8개 분할 전략 21개 지수 전부 일시금에 짐) + 코인 iter 9(BTC +2.93% p .076, 고점 시작이면 DCA12가 +24~36%)
3. Bitcoin 50-day moving average — coin state.md:9,10,14, iter_008 (CAGR 53.4%/−58.5% vs 36.1%/−76.6%, 최근 유의성 소멸, 낙폭 축소용)
4. 200-day SMA overlay SPY/QQQ — stock-bot analysis/faber_200sma_overlay_verify.md, _verify_faber_200sma.py (SPY 9.33%/−55.2% → 7.65%/−33.7%, 2001-05~2026-05)
5. Fear & Greed index buy — 주식 iter 66·67 + 코인 iter 1·7, 3월 '유일한 검증 필터'(ROI 513%)가 무너진 사례
6. Nasdaq/gold/bonds 3자산 — stock-bot book/ch06, ch10, hypothesis/win300-3asset-allocation (13.77%/−30.8% vs SPY 11.08%/−55.2%, 수익 우위 미입증 P .699, 금 강세 의존)
7. trend-following ETF-4 — book/ch06·ch10, goal100 iter 55 (5.49%/−16.1%, 2008 전 34년도 낙폭 방어)
8. leveraged ETF + gold/bonds — book/ch04 (EW6 31.2%/−76.6% → +금 26.8%/−50.4%, 2010~2026)
9. altcoin basket vs bitcoin only — coin state.md:22 (상위10 균등 4.9%/−92% vs BTC 35.9%/−77%)
10. bitcoin DCA best day of week — coin iter 6 (요일 차이 0.4%)

## 2순위 — "백테스트는 왜 거짓말하나" 계열
- 7,173개 전략 감사 → 0개 (book/ch06)
- 지표 조합 85,500개 중 1.1%만 B&H 초과, WF 0/432 (book/ch02)
- 챔피언 샤프 6.79 → 0.892 등 무너진 챔피언 (book/ch03·ch06, analysis/audit/)
- 미래 자료 섞임(룩어헤드): 코인 라이브 봇 +0.345% → −0.049%, 실손익 −$243.87 (coinbot docs/analysis/2026-09-01-alpha-loop-100iter.md:13-26) / PEAD Sharpe 2배 부풀림 (stock-bot analysis/PEAD_earnings_drift_verify.md)
- 신호 진입 = 랜덤 진입 (book/ch06 grind1500 iter 170)
- 생존편향: 코인 급락 반등(9~14 생존 코인 56배 → 677 코인 FAIL)
- 코인 다중검정: 8,620건 PASS의 84.6%가 2개 코인 (coinbot docs/analysis/2026-08-31-alert-audit-iter1.md)

## 3순위 — 단일 신호 검증
- 주식: FOMC drift(iter 21), Zweig breadth thrust(17~20), AAII(22), VIX spike(23), 수익률곡선 역전(33), 월말(49·99), 옵션만기(74), 연말 손실매도(97), 내부자 매수(14·16·91), 지정가 대기·현금담보 풋(3·50), 레버 ETF 언제 사나(69), 월드컵·날씨(85·86)
- 코인: 펀딩비(11·12), 시간대 뉴욕 17~19시(25, 캠페인 유일 PASS지만 수수료에 짐), 코인 모멘텀(24), 해시리본(26), 변동성 조절(17), 50/50 리밸(20), golden cross·EMA200·grid(data/results/*, 초기 자료라 재실행 필수), 페어 트레이딩(docs/analysis/2026-05-22-pairs-statarb-market-neutral.md), 신호 6개 묶음(스테이블코인·OI·위키·VRP·코인베이스 프리미엄)

## 주의
- 레버리지 결과 상당수는 합성 데이터
- stock-bot 종목 결과는 현재 S&P 500 구성 기준(생존편향)
- stock-bot results/reverify_swing 48/54는 stdout 전용 → 다시 돌려야 인용 가능
- stock-bot analysis/hypothesis/의 "8/8 PASS" 라벨은 자동 생성이라 믿지 말 것
- coinbot 3월 자료는 버그 99건 수정 전 → 재실행 또는 goal100 숫자 우선
- data/·data_ext/·results/는 git 밖(로컬에만 있음)
