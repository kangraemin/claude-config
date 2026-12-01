---
name: hypothesis-validation
description: |
  투자 가설 검증 커맨드. '가설 검증해봐', '이거 효과있을까', '테스트해봐', '백테스트 돌려봐',
  '/가설검증' 등으로 호출. 가설 제안 시 백테스트 없이 결론 내리는 패턴을 막기 위해
  hypothesis.md → backtest → results.csv → conclusion.md 순서를 강제한다.
  "백테스트 해볼까요?" 라고 묻지 말고 이 스킬을 즉시 실행할 것.
  **기존 백테스트 결과·옵티마이저 출력의 분석·랭킹·"R97+ HIT 좀 봐줘" 같은 사후 평가에도 이 스킬을 적용한다 (Step 0 참조).**
  **검증 처음부터 라이브 config (SYMBOLS/LEVERAGE/POSITION_RATIO/동시 포지션/마진/청산/funding) 가정으로 시뮬한다. 백테 ret 단순 합산/cumprod로 도출한 metric은 LIVE-READY 근거 불가 (Step 0-6, 5-4, 7-7 참조).**
  stock-bot, coinbot 등 퀀트/투자 전략 프로젝트 전체에 적용.
---

# /가설검증

가설 검증은 4단계 파이프라인을 순서대로 실행한다. **단계 스킵 금지.**

---

## Step 0: 기존 결과 분석·랭킹 요청도 이 워크플로우 (신규 가설 외 진입점)

사용자가 새 가설을 던지지 않고 **기존 결과를 분석·랭킹·평가**해 달라고 했을 때 (예: "R97+ HIT 9개 분석해줘", "best 파라미터 골라줘", "이 그리드 결과 좀 봐줘", 옵티마이저 stdout/csv 해석)에도 **반드시 이 스킬의 사전 게이트를 먼저 적용**한다. grep + 표 만드는 단편 분석 금지.

### 0-1. 메트릭 정의 검증 (가장 먼저)

출력에 박힌 메트릭 이름을 **그대로 신뢰 금지**. 사용자에게 보고하기 전, 코드에서 그 메트릭이 정확히 무엇을 반환하는지 확인한다.

**필수 체크:**
1. `evaluate()` 또는 백테스트 함수의 `return` 줄 grep
2. 메트릭 변수의 계산식 추적 (예: `monthly = len(oos) / months` → 거래 빈도이지 PnL 아님)
3. 라벨/기준선 변수 (예: `R97+`, `MDD_THRESH`)의 정의 위치와 임계값 출처

**보고 시 강제:** "이 메트릭은 코드상 `<식>`으로 계산된 `<의미>`다" 한 줄을 결과 표 위에 명시. 사용자가 "이게 진짜 수익률이야?" 묻기 전에 선제로.

### 0-2. IS/OOS 분리 확인 — 옵티마이저가 OOS 데이터로 직접 그리드서치했으면 즉시 폐기

옵티마이저(grid search / SA / hill climb / metaheuristic 동물 알고리즘 류)가 **백테스트 OOS 구간 데이터를 그대로 보면서** ls/sharpe/mdd 등 목적함수를 최대화하는 구조면:

- IS = OOS = optimizer가 본 전 구간
- 찾은 best param은 **그 구간 인샘플 fit**이며 외삽 예측력 0
- **결과 폐기 / 신뢰 게이지 0 선언 / 진짜 수익 추출 의미 없음**

체크:
```bash
grep -nE "^OOS\s*=|OOS_YEARS|in_sample|is_sample|train_end|IS_END" <백테스트 소스>
grep -nE "metric|loss|目的|objective" <옵티마이저 소스>
```

옵티마이저가 evaluate() 호출 시 IS만 보는 분리가 안 보이면 **OOS=IS로 추정**하고 사용자에게 폐기 결론 즉시 보고. WF로 재실행 제안 후 사용자 결정 대기.

### 0-3. 출력 메트릭 누락 → 사후 추출 의무

옵티마이저 stdout에 핵심 메트릭(진짜 PnL/CAGR/Sharpe/vs B&H/연도별 수익) 누락 시:
- best params를 evaluate에 재주입하여 누락 메트릭 직접 추출
- 단, 0-2에서 OOS=IS 판정 시 **추출 의미 없음** — 시간 낭비 금지
- 추출 후에도 Step 3.5 게이트 + Step 5 확장 검증 통과 못 하면 라이브 후보 X

### 0-4. Boundary fitting 자동 의심

best 결과 다수가 임계값(MDD threshold, Sharpe cutoff 등)에 cluster되어 마지막 자리까지 boundary에 붙어있으면 **curve-fitting 의심**:
- 임계값의 출처가 같은 데이터 보고 set한 것이면 게이트 자체가 오염
- 임계값을 ±10% 흔들었을 때 best 후보가 사라지는지 sensitivity 체크
- 사라지면 boundary curve-fit, 폐기

### 0-5. 거래별 단순 복리 폭발 추정

`cum = (1+ret).cumprod()` 또는 동등 구조 + N회 거래 + 평균 +x% 거래 PnL이면:
- (1+x)^N 추정 후 비현실적이면(예: 10^10x 이상) "거래별 복리 아티팩트"로 분류
- library 참조: `high-frequency-strategy-naive-per-trade-compounding-explodes`
- 자본 비율 베팅(예: 1~10%) 또는 월별 PnL 합산으로 재계산 후 보고

### 0-6. 라이브 환경 가정 게이트 (MOST IMPORTANT — 사후 변명 차단)

**"백테 결과는 좋은데 라이브 환산하면…" 사후 패턴 절대 금지.** 가설 검증 처음부터 **라이브 config를 가정하고 evaluate**한다.

라이브 config (예: coinbot `config.py`) 필독 — 백테와 다음 항목이 다르면 즉시 차이 명시:

| 라이브 항목 | 백테 가정과 일치? | 확인 위치 |
|---|---|---|
| **SYMBOLS** (거래 코인 집합) | 백테 4코인 vs 라이브 2코인? | `config.py: SYMBOLS` |
| **LEVERAGE** | 백테 LEV 변수와 동일? | `config.py: LEVERAGE` |
| **POSITION_RATIO** (첫 진입 자본 비율) | 백테 자본 비율 가정과 동일? | `config.py: POSITION_RATIO` |
| **두번째 진입 ratio** (LS2_SECOND_RATIO 등) | 백테에 동시 포지션 시뮬 있나? | `bot/strategy.py` |
| **동시 포지션 허용 여부** | 백테는 순차 거래만? | strategy code |
| **청산 모델** (lev × 단봉 -100/lev%) | 백테에 청산 트리거 있나? | trade 생성 코드 |
| **수수료** (Binance futures taker/maker) | 백테 SLIP만이면 ×2~4 상향 | 수수료 모델 |
| **Funding rate** | 8h마다 +/- 비용 반영하나? | 보통 없음 |

**필수 시뮬 (Live Capital Simulation):**

1. 자본 $X 시작, 시간순(timestamp) 거래 처리
2. ETH 신호 → free × POSITION_RATIO × LEV = notional 진입, 마진 잠금
3. 같은 시점 SOL 신호 → 남은 free × 0.95 × LEV = notional 진입
4. 양쪽 동시 보유 중 가격 변동 unrealized PnL 추적
5. SL/TP/exit trigger → 자본 update, 마진 해제
6. 단봉 underlying -100/LEV% 발생 → 청산 (자본 100% 해당 분 손실)
7. funding rate (8h마다, long -funding / short +funding) 반영
8. 결과: 진짜 라이브 NAV curve, **동시 포지션 손실 누적 cost 포함 MDD**

**"라이브 후보" 결론 전 반드시 이 시뮬 통과**. 시뮬 없이 "라이브 가능", "라이브 추천"등 단어 사용 금지. Step 7-7 LIVE-READY 게이트에 자동 추가됨.

**보고 양식 (필수):**

| 항목 | 백테 가정 | 라이브 config | 일치? |
|---|---|---|---|
| SYMBOLS | … | … | ✓/✗ |
| LEVERAGE | … | … | ✓/✗ |
| POSITION_RATIO | (보통 X%) | (cfg.POSITION_RATIO) | ✓/✗ |
| 동시 포지션 | (보통 X) | (가능) | ✓/✗ |
| 청산 | (보통 X) | (자동) | ✓/✗ |

불일치 항목 있으면 → Live Capital Simulation 강제. 결과의 진짜 MDD/CAGR/청산 횟수 보고.

### 0-7. 사용자에게 한 번에 보고

위 0-1 ~ 0-5 결과를 **한 답변에 묶어서** 보고. 사용자가 "수익률은?", "버그 있나?", "기준 더?" 라며 추가 의심하게 만들지 말 것. 단편 발견 던지기 금지.

---

## Step 1: hypothesis.md 작성 (백테스트 전 필수)

`hypothesis/<가설이름>/hypothesis.md` 생성. 프로젝트 루트 기준.
템플릿: `hypothesis/_template/hypothesis.md` 참고.

**합격 기준은 반드시 백테스트 전에 작성한다.**
결과를 보고 나서 기준을 조정하는 건 p-hacking이다.

---

## Step 2: backtest.py 작성 + 실행

`hypothesis/<가설이름>/backtest.py` 작성.
템플릿: `hypothesis/_template/backtest_template.py` 기반으로 작성.

**표준 백테스트 필수 포함 — 하나라도 빠지면 결론 불가:**

| 항목 | 내용 |
|------|------|
| IS/OOS 분리 | 전체 기간 앞 70% IS / 뒤 30% OOS |
| Walk-Forward | 최소 5 윈도우, expanding window |
| N/T ratio | 파라미터 수 / 총 거래 수 (과적합 지표) |
| Sharpe t-stat | p-value 포함 |
| vs B&H | 동일 종목 동일 기간 B&H 비교 |
| vs 현재 전략 | 프로젝트 기존 전략 대비 (stock-bot: alert.py, coinbot: 현재 전략) |
| 수수료 | 실제 비용 반영 (슬리피지 포함) |

---

## Step 3: results.csv 생성

`hypothesis/<가설이름>/results.csv` 저장.

**필수 컬럼 (hypothesis-gate가 없으면 conclusion.md BLOCK):**
```
symbol, period, trades, trades_per_yr,
sharpe_is, sharpe_oos, wf_win_rate, n_t_ratio,
cagr_is, cagr_oos, mdd_is, mdd_oos,
vs_bh, vs_alert
```

---

## Step 3.5: 검증 게이트 (자동, 스킵 금지)

results.csv 생성 후 **반드시** `validate_backtest.py`를 실행한다.

```bash
python3 hypothesis/_template/validate_backtest.py hypothesis/<가설이름>/results.csv
```

**검증 기준 (하드코딩, Claude 판단 개입 불가):**

| 기준 | 임계값 | 설명 |
|------|--------|------|
| OOS 폴드 수 | >= 3 | NaN 아닌 유효 폴드 |
| OOS Sharpe 최솟값 | > 0.0 | 모든 폴드에서 양수 |
| vs B&H 최악 폴드 | >= -50% | B&H 대비 과도한 언더퍼폼 금지 |
| OOS MDD 최대 | <= 40% | 최대 낙폭 제한 |
| 연간 거래 수 | >= 5 | 통계 유의성 확보 |
| 수수료 | <= 25% | 현실적 비용 |
| **OOS-only trades** | **>= 10** | **풀(IS+OOS) 합산 카운트 절대 금지 — OOS-only 카운트만 사용. 풀 13건 = IS 11+OOS 2 같은 false positive 차단 (2026-05-21 longterm500 발견)** |
| **IS 길이** | **>= 1년** | **IS < 1년 종목 평가 제외 (GGLL/NVDL/COIN: IS 4개월 → IS trades 0 = single in-sample fit, WF 의미 없음)** |
| **OOS 기간** | **>= 5년** | **OOS 3년 = 단일 강세장 외삽 위험. 다양한 regime(상승/하락/횡보) 포함 위해 5년+ 필수. IS_END=2022 vs 2020 비교로 후보 수 24→77 차이 확인** |
| **IS Sharpe** | **>= 0.5** | **IS 약(<0.5)한데 OOS만 강한 후보는 OOS luck. 진짜 알파는 IS에 base 있음 (MSTR drawdown_buy IS Sh 0.43~0.54 = fake)** |
| **vs B&H AND** | **CAGR & MDD 둘 다** | **OR 조건은 underperform 후보 통과시킴. CAGR >= B&H*0.7 AND MDD >= B&H*0.7 (또는 MDD 60%+ 개선 시 CAGR 손실 허용)** |
| **Grid boundary** | **interior only** | **entry/exit 파라미터가 그리드 min/max에 붙으면 reject. boundary 선택은 과적합 신호. 그리드 확장 후 인접 1~2 step에서 안정적인지 재확인 필수** |
| **신호 발동률** | **<= 25% 영업일** | **30%+ 신호 발동 = 사실상 항상 매수 = 트렌드 필터가 알파 전부. 진정한 setup 아님** |
| **OOS 거래 연도 분포** | **단일 연도 <= 50%** | **OOS 거래 60%가 1년 집중(예: 2024 BTC ATH 8/14) = 단일 강세 외삽. 5년 OOS면 연도별 균등 분포 확인** |
| **OOU per-symbol vs B&H** | **alpha > -3pp 종목 >= 50%** | **Sharpe 양수만으론 부족. 다른 종목에서 B&H 대비 알파 양수여야 룰 보편성. 5/5 음 알파면 단일종목 fit** |
| **승률 vs base rate** | **이항검정 p < 0.05** | **★우상향 종목 함정: "wr 90%"가 base rate보다 유의해야 진짜. base rate = OOS 전 영업일 중 forward-N일 +수익 비율. MCD ML wr 90% vs base 76.6% → 이항검정 p=0.283 = 우연. 우상향 종목은 아무 날 사도 wr 높음. wr 단독 절대 신뢰 금지 (2026-05-21 ML 발견)** |
| **시장중립 검증** | **long-short IS Sh >= 0.5** | **long-only 후보의 "알파"가 시장 베타인지 확인: 동일 룰 long-short(상위 long+하위 short) 만들어 IS Sharpe 측정. long-short에서 0.2 미만이면 long-only 알파는 순전히 베타 (2026-05-21 value20 크로스섹션: long-only Sh 1.06 → long-short Sh 0.18)** |
| **매칭 MC permutation** | **Sharpe 분포 p < 0.05** | **★★wr 이항검정 통과 ≠ 알파. 이벤트 신호(어닝/갭 등)는 같은 가격조건(예: 갭업>=2%)을 만족하는 *이벤트무관 랜덤일* 매칭 500회 → Sharpe 분포로 비교. PEAD+갭: wr 이항검정 p=0.020 통과처럼 보였으나 매칭 MC Sharpe p=0.394 = 이벤트 알파 0 (수익 전부 갭모멘텀 베타). wr은 표본노이즈 민감, Sharpe 분포가 정확. "이벤트 없이 같은 가격조건" 비교군 필수 (2026-05-21 PEAD)** |
| **탐색의 폭등종목 자동선택 편향** | **base rate는 avg_hold 기준 + regime 제외** | **★★★멀티종목 탐색은 자동으로 폭등/regime 종목을 LIVE로 선택한다. 어느 시장이든(미국 base 80%, 한국 평균 50%) 통과 종목은 하필 폭등 종목(base rate 78%+). 게이트의 base rate를 forward-126 고정이 아니라 실제 avg_hold 기준으로 계산하고, regime change 종목(전쟁 방산주 6.4배·BTC treasury·AI붐) 명시 제외. 012450.KS 한화에어로 OOS Sh 1.02 통과했으나 avg_hold 94일 base 78%, wr 83% 이항 p=0.494 + 우크라전쟁 regime (2026-05-22 한국주식). 한국/신흥시장도 동일 함정** |
| **거래비용 현실값** | **편도 >= 10bp + 슬리피지** | **★intraday/고회전 함정: 5bp 낙관 비용에선 통과해도 10bp 현실값에서 IS Sharpe 음수 가능. 비용 민감도 곡선(0/5/10/20bp) 필수. 20bp에서 손실이면 회전율 과다. TSLA intraday_mr 5bp Sh3.47 → 10bp IS Sh -0.94 (2026-05-21). intraday는 base rate 50% 회피해도 거래비용이 우위 상쇄** |
| **IS Sharpe 비용 반영** | **현실 비용 후 IS Sh >= 0.5** | **거래비용 반영한 IS Sharpe로 게이트. 5bp IS는 통과하나 10bp IS 음수면 비용이 알파 전부. OOS만 보지 말고 비용 후 IS 확인** |

**규칙:**
- exit code 0 = PASS → conclusion.md에 "검증됨" 기록 가능
- exit code 1 = FAIL → conclusion.md에 **"미검증 가설"** 강제 기록
- FAIL인데 "괜찮은데", "유망한데" 같은 긍정 표현 금지
- 검증 게이트 출력을 conclusion.md에 그대로 복사 (수정 금지)

---

## Step 4: conclusion.md 작성

`hypothesis/<가설이름>/conclusion.md` 작성.
results.csv + hypothesis.md 없으면 hypothesis-gate가 BLOCK한다.

**필수 포함:**

### 결과 테이블
| 종목 | 거래/년 | Sharpe IS | Sharpe OOS | WF승률 | N/T | vs B&H | vs 현재전략 |
|------|--------|-----------|------------|--------|-----|--------|------------|

### 합격기준 대비 판정
hypothesis.md에 사전 정의한 기준과 대조:
```
OOS Sharpe:  X.XX → 기준 Y.YY → ✅/❌
거래/년:     X.X  → 기준 Y    → ✅/❌
WF 승률:     XX%  → 기준 60%  → ✅/❌
N/T ratio:  X.X  → 0.5 이하  → ✅/❌
vs B&H:     X%   → 기준 Y%   → ✅/❌
vs 현재전략: X%   → 기준 Y%   → ✅/❌
```

### 검증 게이트 결과
validate_backtest.py 출력을 **그대로** 붙여넣기 (편집 금지).

### 최종 판정
- 검증 게이트 PASS + 합격기준 전 항목 ✅ → `PASS`
- 그 외 → `FAIL`
- **FAIL인 가설에 "유망", "방향은 맞다", "개선하면 될 듯" 같은 표현 금지. FAIL은 FAIL.**

### 다음 액션
채택 / 파라미터 조정 후 재검증 / 폐기

---

## Step 5: 확장 검증 (Extended Validation)

conclusion.md 작성 후 **반드시** 아래 3가지 추가 검증을 실행한다.
`backtest/extended_validation.py`의 `run_extended_validation()`을 호출하거나,
각 함수를 backtest.py 말미에 직접 삽입한다.

### 5-1. WF Embargo 체크
- IS 끝 ~ OOS 시작 간격이 **21일 미만**이면 `⚠️ WARN` 출력
- WARN이어도 진행 가능하나 결과 신뢰도 낮음으로 표기

### 5-2. Monte Carlo Permutation Test
- OOS 거래의 **진입 날짜를 랜덤화**해서 1000회 반복 → Sharpe 분포 생성
- `p_value < 0.05` → PASS (전략이 운이 아님)
- `p_value >= 0.05` → FAIL (운으로 통과한 것)
- ⚠️ 수익률 셔플 금지 — 진입 날짜 랜덤화만 유효

### 5-3. Out-of-Universe Test
- 훈련에 **사용하지 않은** 유사 종목에 동일 신호 로직 적용 → OOS Sharpe 계산
- 기본 대체 종목: SPY→IVV, QQQ→VGT, IWM→VTWO, GLD→IAU, TLT→IEF
- **평균 OOU Sharpe > 0** → PASS
- **평균 OOU Sharpe ≤ 0** → FAIL (특정 종목 과적합)

### 5-4. 라이브 적용 기준 (AND 조건)
기존 8-check PASS **+** 아래 전부:
- MC `p_value < 0.05`
- OOU avg Sharpe `> 0`
- (Embargo >= 21일 권장)
- **Step 0-6 Live Capital Simulation PASS** (라이브 config 동일 시뮬 MDD < 사용자 허용 MDD)

**어느 하나라도 FAIL이면 라이브 적용 금지.**

---

## Step 6: 검증 결과 로그 저장 (필수)

확장 검증 완료 후 **반드시** 아래 두 곳에 기록한다. 누락 금지.

### 6-1. hypothesis validation_log.md
`hypothesis/<가설이름>/validation_log.md` 저장:

```
# Validation Log — <가설이름>
- 날짜: YYYY-MM-DD HH:MM
- 전략: <전략명>
- 8-Check: N/8 (PASS/FAIL)
- MC p-value: 0.xxx (PASS/FAIL)
- OOU Sharpe: 평균 X.XX (PASS/FAIL)
  - IVV: X.XX, VGT: X.XX, VTWO: X.XX, IAU: X.XX, IEF: X.XX
- Embargo: XX일 (OK/WARN)
- **최종 판정: PASS ✅ / FAIL ❌**
```

`backtest/extended_validation.py`의 `save_validation_log()`를 사용하면 자동 생성된다.

### 6-2. ralph-x log.md append (ralph 루프 실행 중일 때)
`ralph-x-runs/*/log.md`가 존재하면 한 줄 append:
```
| <iter> | <전략명> | <PASS/FAIL> | Sharpe=X.XX | MC_p=X.XX | OOU=X.XX | <비고> |
```
`save_validation_log(ralph_log_path=..., iter_num=...)`에 경로를 넘기면 자동 처리된다.

### 6-3. Step 0 사후 분석 산출물 저장 (필수)

Step 0(기존 결과 분석/랭킹)만 단독 실행한 경우에도 결과를 기록한다. 새 가설 없이 분석만 한 거여도 다음 세션이 같은 결과를 다시 분석하지 않게 흔적 남긴다.

- 저장 위치: `docs/analysis/YYYY-MM-DD-<주제>.md` (프로젝트 CLAUDE.md `실험 → 결과 저장 패턴` 따른다)
- 인덱스 업데이트: `docs/analysis/INDEX.md` 한 줄 추가
- 필수 포함 (Step 0 자동 산출):
  - 분석 대상 (어떤 옵티마이저/iter/결과 파일들)
  - 메트릭 정의 (0-1 결과 — 코드에서 추출한 진짜 의미)
  - IS/OOS 분리 판정 (0-2 — PASS/FAIL/추정)
  - 누락 메트릭 사후 추출치 (0-3 — 진짜 PnL/CAGR 표)
  - boundary fitting / 복리 폭발 의심 (0-4, 0-5)
  - 최종 판정 (사용 가능 / 폐기 / 재실행 필요)
- 게이트 미충족이라 폐기 결론이어도 반드시 저장 — "이건 안 통하는 영역" 흔적이 다음 탐색의 가이드.

라이브러리 저장 (`~/claude-library/`)은 발견이 일반화 가능할 때만(메트릭 함정, optimizer 패턴, boundary fitting 사례 등). 프로젝트별 결과는 `docs/analysis/`에만.

---

## 금지 행동

- **"백테스트 해볼까요?"** 금지 — 가설 검증 요청 = 즉시 실행
- **IS 결과만으로 "괜찮은데요"** 금지 — OOS + WF 없으면 결론 불가
- **hypothesis.md 없이 backtest 실행** 금지 — 합격기준 먼저, 결과 나중
- **results.csv 없이 conclusion.md 작성** 금지 — hypothesis-gate가 막음
- **Step 5~6 스킵** 금지 — MC + OOU + 로그 저장은 결론 작성과 동급 필수 단계
- **8-check PASS라도 MC/OOU 미통과시 "라이브 가능"** 표현 금지
- **사후 변명 절대 금지** — 검증 끝나고 "확실?" 물으면 그제야 "사실 약점이..." 이지랄 금지. 모든 게이트(Step 3.5 + Step 5 + Step 7) 동시에 검증 시점에 명시
- **풀(IS+OOS) trades 카운트** 금지 — OOS-only만 사용 (longterm500에서 풀카운트가 IS 11+OOS 2 false positive 24건 양산)
- **Grid boundary 후보를 "PASS"라 부르기** 금지 — 그리드 min/max에 붙으면 과적합. 확장 후 인접 안정성 재확인
- **단일 IS_END / 단일 seed / 단일 grid 발견 후보를 "robust"라 부르기** 금지 — 누적 fishing N 카운트, Bonferroni 보정
- **레버리지 ETF에서 vs B&H+ 단독으로 "alpha"라 부르기** 금지 — underlying 1x ETF 비교 필수 (3x ETF는 B&H 자체가 변동성 감쇠로 약함)
- **같은 codebase 에이전트 검증으로 "독립 검증 완료"** 금지 — 같은 codebase는 같은 버그 공유. import 없이 재구현 검증 필수
- **OOS 거래 단일 연도 집중 후보를 "PASS"** 금지 — 60%+ 거래가 1년 집중이면 regime 외삽
- **"OOS 늘렸더니 발견" 같은 사후 fishing** 금지 — IS_END/seed/grid 변경 시도 횟수 N 누적, Bonferroni × N < 0.05 확인

---

## Step 7: STRICT 강제 게이트 (사후 변명 금지)

⚠️ **이전 검증 끝나고 "사실 안 통과인데..." 사후 변명 절대 금지.**
모든 아래 게이트를 백테스트 결과 출력 시 **무조건 동시에** 체크하고 conclusion.md에 명시한다.

### 7-1. BB (Block Bootstrap) 5-seed sig — 필수 (사후 발견 금지)

검증 시점에 **즉시** 출력:
- BB Full 5-seed: `[p1, p2, p3, p4, p5]` and `n_sig / 5`
- BB Forward 5-seed: `[p1, p2, p3, p4, p5]` and `n_sig / 5`
- **BB Full ≥ 3/5 sig가 아니면 "BB strict FAIL — daily mean shift 검출 안 됨" 명시**
- entry-perm MC p < 0.05 PASS여도 BB Full 0/5면 **alpha 아닌 timing artifact** 명시

### 7-2. Yearly + 일관성 — 필수

- Positive alpha years / total years 비율 출력
- **< 50% positive면 "majority years underperform B&H — drawdown insurance only"** 명시
- 30% positive years를 "PASS"라 부르지 말 것

### 7-3. Forward 명시적 격리 — 필수

- Pre-Forward Sh diff, Forward Sh diff 분리 출력
- **Forward Sh diff < 0 = "Forward fail, alpha 사라짐"** 명시
- Forward sample 6년 미만이면 "Forward sample 부족" warning

### 7-4. Regime decomposition — 필수

- Panic (MOVE>130 or VIX>30) Sh diff
- Calm (MOVE<80 or VIX<15) Sh diff
- Normal Sh diff
- **Calm Sh diff < 0 = "regime-dependent insurance, universal alpha 아님"** 명시

### 7-5. Bonferroni 누적 정직 적용 — 필수

- Bonferroni × N (누적 검증 횟수) 출력
- **× N < 0.05가 아니면 "누적 검증 비용 통과 X — false positive 가능성"** 명시
- iter X에서 N = X 사용 (ralph-x 루프 시)

### 7-6. "라이브 가능" 단언 금지 룰

다음 중 **하나라도** 미통과면 "라이브 적용 가능", "PASS-Live", "alpha ⭐" 등 표현 절대 금지:
1. BB Full ≥ 3/5 sig
2. BB Fwd ≥ 3/5 sig (또는 Forward Sh diff > 0)
3. Yearly+ ≥ 50%
4. Bonferroni × N < 0.05
5. Calm regime Sh diff > 0 (regime-dependent 아님)
6. MC p < 0.05 + OOU > 0

⚠️ **사후에 "사실 약점이 있었네요" 변명 절대 금지.**
검증 시점부터 정직히 게이트 통과/실패 명시.

### 7-7. 라이브 가능 (LIVE-READY) 정의 (FINAL)

다음 **모두 동시 PASS**일 때만 "라이브 가능" 표현 허용:
- ✅ BB Full ≥ 3/5 sig
- ✅ BB Forward ≥ 3/5 sig (Forward 검증 핵심)
- ✅ Yearly+ ≥ 50%
- ✅ Bonferroni × N < 0.05
- ✅ Calm regime Sh diff ≥ 0
- ✅ MC entry-perm p < 0.05
- ✅ OOU avg Sharpe > 0
- ✅ WF ≥ 3/5
- ✅ Forward Sh diff > 0
- ✅ **Step 3.5의 모든 데이터-quality 게이트 PASS** (OOS-only trades≥10, IS≥1y, OOS≥5y, IS Sh≥0.5, vs B&H AND, Grid interior, 신호발동률≤25%, 연도분포≤50%, OOU per-sym alpha)
- ✅ **Step 7-8 코드 inspection PASS**
- ✅ **Step 7-9 레버리지 ETF 함정 통과** (3x ETF면 underlying 베타 그룹과 비교)
- ✅ **Step 7-10 Regime change 외삽 확인** (BTC treasury, AI 붐 등 1회성 regime change에 의존하지 않음)
- ✅ **Step 7-11 독립 에이전트 재구현 검증** (같은 codebase 외부에서 재구현 후 동일 결과)
- ✅ **Step 7-12 Fishing 회피** (가설 search 중 IS_END/seed/grid 변경하다 우연 통과한 후보는 search 시도 횟수로 Bonferroni 보정)
- ✅ **Step 0-6 라이브 환경 가정 시뮬 PASS** (라이브 config SYMBOLS/LEVERAGE/POSITION_RATIO/동시 포지션/마진/청산/funding 동일하게 시뮬한 진짜 NAV curve의 MDD, CAGR, 청산횟수. 백테 ret 단순 합산/cumprod로 도출한 metric은 LIVE-READY 근거 불가)

**하나라도 fail = "라이브 적용 X, drawdown insurance / regime-dependent / historical only" 명시**.

---

### 7-8. 코드 inspection (사전 + 사후 필수)

검증 시작 전 + 첫 candidate 발견 후 **반드시** 코드 inspection. 신호 생성 단계 버그가 가장 흔한 가짜-PASS 원인.

**체크 항목:**

1. **pandas object-NOT 버그** (library: `pandas-object-bitwise-not-bug-fresh-trigger-fake-alpha.md`)
   ```bash
   grep -rn '~.*\.shift\|~.*\.fillna\|~sig\b' <project>/backtest <project>/hypothesis
   ```
   - `~sig.shift(1).fillna(False)` 같은 패턴이 있고 sig가 object dtype 가능성 있으면 fail
   - 수정: `sig.astype(bool)` 강제 변환 후 NOT, 또는 numpy 변환

2. **look-ahead bias**: signal[i] → enter[i+1] 인지 simulate 코드 확인
   ```bash
   grep -n "entry_idx = i\|entry_idx = i + 1\|close\[i\]\s**\s*entry" <project>/backtest
   ```

3. **trade 카운트 일관성**: trade list가 IS/OOS 분리될 때 entry_idx 기준인지

4. **dtype 안전성**: bool / float / int 명시. object dtype 잠재성 차단

5. **다른 세션 코드 충돌**: 같은 디렉토리에서 다른 세션이 동일 시간대에 같은 파일 수정 중인지 (timestamp 확인)

**fail 시:** "코드 버그 의심, candidate 무효, 수정 후 재검증" 명시

---

### 7-9. 레버리지 ETF B&H 함정 (3x ETF는 별도 규칙)

3x ETF (SOXL/TQQQ/SPXL/TNA/UWM/GGLL/NVDL/SPXS/SOXS 등) 후보는 **별도 게이트** 적용:

- B&H 자체가 변동성 감쇠로 절름발이 → 어떤 timing 룰이든 vs B&H+ 자연스러움
- **OOU pool에 동일 underlying 베타 종목 포함 필수**:
  - SOXL의 underlying = SOXX/SMH (NVDL, SOXS도 동일 underlying)
  - TQQQ → QQQ (NVDL 부분 overlap)
  - SPXL → SPY, TNA → IWM, UWM → IWM
- **레버리지 ETF만으로 OOU pool 구성 금지** — underlying 1x ETF 포함하여 진짜 알파 확인
- OOU NVDL vs B&H -149pp 같은 결과 = 가짜 알파 신호 (2026-05-21 SOXL consecutive_down 발견)

**fail 시:** "레버리지 ETF B&H 함정 — underlying 1x ETF에서 동일 룰 적용 후 alpha 확인 필요"

---

### 7-10. Regime change 베타 외삽 체크

OOS 기간 동안 종목 자체가 regime change (사업 모델 변경, 새 자산 추가 등) 있었는지:

- **MSTR**: 2020 BTC treasury 전환 (BTC 프록시 됨)
- **TSLA**: 2018 EV 본격, 2020 S&P 500 편입
- **NVDA**: 2023 AI 붐 (CUDA → LLM 인프라)
- **AAPL/MSFT/META**: 2023 AI race
- **COIN**: 2021 IPO + 2024 ETF승인

**체크:**
- OOS 거래 분포가 regime change 이후에 집중되어 있나?
- 후보 룰이 BTC/AI 같은 "1회성 사건"의 베타를 잡는 것인가, 진짜 timing 알파인가?

**판정:**
- OOS 거래 70%+가 regime change 이후 → **"regime change 베타 외삽, 진짜 alpha 아님"** 명시
- 단순 베타 후보는 라이브 X (alert.py 등 long-only B&H로 충분)

---

### 7-11. 독립 에이전트 재구현 검증 (첫 candidate 필수)

첫 라이브 후보 발견 시 **반드시 별도 에이전트** 호출하여 동일 결과 재현:

- 같은 codebase 사용 X — 에이전트가 import 없이 처음부터 simulate 재구현
- 동일 entry/exit params, 동일 데이터, 동일 IS_END
- 결과 비교: IS/OOS Sharpe, CAGR, MDD, trades 모두 일치하는가?
- 불일치 시 **codebase 버그 또는 데이터 정렬 버그** 의심

`backtest/longterm500/agent_reports/`처럼 별도 디렉토리에 검증 리포트 저장.

**같은 codebase가 OOU/MC 모두 사용 → 같은 결함 공유.** library `agent-verification-vs-codebase-bug.md` 참조.

---

### 7-12. Fishing (Multiple comparison) 정직 보정

가설 search 중 다음 시도 시 누적 N (검증 횟수) 카운트 필수:

- **IS_END 변경** (예: 2022 → 2020 시도)
- **seed 변경** (42, 43, 44, ...)
- **grid 확장** (boundary 인접 추가)
- **family 추가** (단일 → 콤보)
- **종목 추가/제외**
- **OOS 기간 변경**

각 시도가 별도 가설 검증. **누적 N = 시도한 (sym, family, params, IS_END, seed) 조합 수.**

**Bonferroni 보정:**
```
adjusted_p = raw_p × N
PASS 조건: adjusted_p < 0.05
```

예: 1180 iter × 1000 combo = 100만 가설 시도 → MC p=0.005 보정 후 5000 ≫ 0.05 → **완전 fail**

**규칙:**
- "OOS 늘렸더니 발견" 같은 사후 fishing은 N 누적
- "원래 0건 → 조건 바꿨더니 1건" = N 증가, Bonferroni 더 엄격
- 누적 N 미보고 시 "fishing 미보정 — 정직 검증 필요" 명시

---

### 7-13. 최종 라이브 추천 시 사전 명시 양식 (LIVE recommendation template)

라이브 추천할 때 반드시 다음 형식 (사후 변명 차단):

```markdown
## Live Recommendation: <전략명>

### 통과 게이트 (검증 시점 즉시 명시)
- [✅/❌] Step 3.5 데이터-quality 게이트 N/M
- [✅/❌] Step 5 확장 검증 (MC, OOU, Embargo)
- [✅/❌] Step 7-1~7-7 STRICT 게이트
- [✅/❌] Step 7-8 코드 inspection
- [✅/❌] Step 7-9 레버리지 ETF 함정 (해당시)
- [✅/❌] Step 7-10 Regime change 외삽 X
- [✅/❌] Step 7-11 독립 에이전트 재구현 일치
- [✅/❌] Step 7-12 Fishing Bonferroni × N < 0.05

### 누적 fishing N: <숫자>
### 보정 후 p-value: <raw_p × N>

### 판정
- 전부 ✅ → **LIVE-READY**
- 하나라도 ❌ → **NOT LIVE** + 사유 명시. "유망", "조건부 OK" 표현 절대 금지.
```

⚠️ 검증 다 끝나고 "확실?" 물으면 그제야 "사실 약점이..." 변명 절대 금지. 검증 시점에 모든 게이트 동시 명시.
