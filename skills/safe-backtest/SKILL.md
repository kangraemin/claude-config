---
name: safe-backtest
description: |
  새 백테스트 코드를 짤 때 반드시 사용. IS/OOS/FWD 데이터 분리 강제, look-ahead 차단, 라이브 config 시뮬(POSITION_RATIO/LEV/funding/슬리피지/청산) 필수 포함, 12-gauntlet 게이트 통과 강제하는 백테스트 framework scaffold.
  '백테 짜줘', '새 전략 검증', '백테스트 코드 작성', '가설 테스트', '/safe-backtest' 등으로 호출. coinbot, stock-bot 등 퀀트 프로젝트에서 새 백테스트 시작 시 반드시 이 스킬로 scaffold 생성.
  기존 결과 평가는 `/hypothesis-validation` Step 0, 일반 backtesting 교과서는 `backtesting-frameworks` 스킬. 이 스킬은 *코드 자체* 안전 강제용.
---

# /safe-backtest

새 백테스트는 이 framework로만 짠다. 임의로 OOS 변수 하드코딩, 평균만 cumprod, 라이브 config 무시 = 자동 거부.

## 핵심 원칙 (위반 시 자동 폐기)

1. **OOS 변수 하드코딩 금지** — `OOS = list(range(...))` 같은 모듈 레벨 정의 금지. 함수 인자로 받기.
2. **옵티마이저는 IS만 본다** — OOS 데이터 절대 입력 안 함. OOS는 옵티마이저 종료 후 단 1회 평가.
3. **OOS 결과 보고 재튜닝 = OOS=IS 자동 폐기**
4. **거래별 단순 복리(`(1+ret).cumprod()`)는 메트릭이 아님** — 라이브 portfolio 시뮬 필수
5. **백테 결과로 "라이브 가능" 단정 절대 금지** — paper trading 통과만이 단정 근거

## 데이터 분리 (필수)

```
IS (옵티마이저 학습)  →  OOS (단 1회 검증)  →  FWD (옵티마이저 종료 후)  →  Paper Trading  →  Live
```

기간 가이드 (코인 — SOL 2020-08~ 데이터 한계):
- IS: 가장 오래된 데이터 ~ 학습 종료일 (최소 3년)
- OOS: 학습 종료일 + 1일 ~ FWD 시작일 (최소 1년)
- FWD: 옵티마이저 *작성 시점 이후* 들어온 데이터 (계속 늘어남)
- Paper trading: 라이브 안 켠 채로 실시간 신호 → 가상 거래 1~3개월

기간 짧으면 OOU (다른 코인) + permutation test로 보강. 사용자 룰 OOS≥5년 못 채우면 명시.

## 코드 Scaffold (이 구조 따라야)

```python
# strategy.py
class Strategy:
    """신호 생성. look-ahead 차단 강제."""
    def signals(self, df, params):
        # t시점 신호는 df.iloc[:t-1]까지만 사용. df.iloc[t:] 절대 접근 금지.
        # 같은 봉 close 사용 시 다음 봉 open 진입으로 보정.
        ...

# live_sim.py
class LiveSimulator:
    """라이브 portfolio 시뮬 — POSITION_RATIO/LEV/funding/slip/청산 다 반영."""
    def __init__(self, capital, position_ratio_first, position_ratio_second,
                 leverage, taker_fee, funding_rate, liquidation_lev):
        ...
    def run(self, signals, df_market):
        # 1. 신호별 자본 비율 베팅 (첫 진입 ratio_first, 두번째 ratio_second)
        # 2. 동시 포지션 마진 잠금
        # 3. 단봉 underlying < -100/leverage% = 청산
        # 4. 8h마다 funding (long -, short +)
        # 5. 진입/청산마다 taker fee × 2
        # 반환: 시간순 NAV curve
        ...

# optimizer.py
def optimize_IS(strategy, df_IS, param_grid, sim_config):
    """IS만 본다. OOS 데이터 절대 입력 안 받음."""
    assert df_IS['year'].max() < FIRST_OOS_YEAR, "IS에 OOS 데이터 섞임"
    best = None
    for params in param_grid:
        sigs = strategy.signals(df_IS, params)
        nav = LiveSimulator(**sim_config).run(sigs, df_IS)
        if metric(nav) > metric(best.nav): best = (params, nav)
    return best

# validator.py
def validate_OOS(strategy, params, df_OOS, sim_config):
    """단 1회 평가. 재튜닝 절대 금지."""
    assert df_OOS['year'].min() > LAST_IS_YEAR, "OOS에 IS 데이터 섞임"
    sigs = strategy.signals(df_OOS, params)
    nav = LiveSimulator(**sim_config).run(sigs, df_OOS)
    return metrics(nav)
```

## 14-Gauntlet (모두 통과해야 라이브 시작 정당성)

**중요:** 14단계 다 통과해도 "라이브 가능 단정"은 불가. **"사망률 낮은 라이브 시작 정당성"**일 뿐. 라이브 시작 후에도 Step 13 monitoring + Step 14 자본 단계 의무.

| # | 게이트 | 합격기준 |
|---|---|---|
| 1 | 가설 + 합격기준 사전 정의 | `hypothesis/<이름>/hypothesis.md` 작성 후에만 백테 코드 작성. 사후 기준 변경 금지 |
| 2 | 코드 inspection | look-ahead grep / intrabar SL / object-NOT / 같은 봉 close 사용 — 모두 0 |
| 3 | IS 최적화 | `optimize_IS()` 호출. param 결정. 이후 변경 X |
| 4 | OOS 단 1회 평가 | `validate_OOS()` 호출. Sharpe > 0, vs B&H > -50%, MDD < 사용자 허용치 |
| 5 | WF 5-fold expanding | 5/5 OOS Sharpe > 0, fold별 일관성 |
| 6 | Permutation test (block bootstrap, block=7d) | 신호 셔플 시 alpha 사라짐 (p < 0.05) |
| 7 | Out-of-Universe | 학습 안 한 코인 (ADA/AVAX/BNB) 적용 시 평균 Sharpe > 0 |
| 8 | **Live capital sim** | LiveSimulator 결과 final < 100× ($10k → < $1M). 100×+ 이면 ret 분포 비현실 ([[live-sim-explosion-as-unreal-ret-signal]]) |
| 9 | Bonferroni 보정 | 시도 횟수 N개 → 게이트 4의 p < 0.05/N |
| 10 | 독립 에이전트 재구현 | 별도 codebase로 결과 ±5% 재현. Agent 호출 사용 |
| 11 | **Paper trading 3개월+ (multi-regime)** | 옵티마이저 종료 후 실시간 신호 → 가상 거래. 백테 평균 ret의 **70% 이상 재현**. 기간 안에 bull/bear/sideways 최소 2종류 포함 필수. bull-only paper = 무효 |
| 12 | **Shadow live $100 1주** | 실제 돈 작게. 슬리피지/funding/fill 지연/청산 실측. 백테 예상 ret과 ±20% 이내 |
| 13 | **Live monitoring infra 사전 구축** | 라이브 시작 *전*에 다음 다 구현: (a) rolling 30/90일 sharpe 측정, (b) sharpe < 백테 평균 × 0.5 = decay alarm + auto-pause, (c) MDD 임계 도달 시 auto-stop, (d) regime change 감지 (BTC 50일 SMA cross 등). 모니터링 없는 라이브 = 자동 폐기 |
| 14 | **자본 단계적 증가 계획** | $100 1주 → 통과 시 $1k 1개월 → 통과 시 $10k 3개월 → 통과 시 정식 자본. 각 단계 PASS 기준 사전 정의. 단계 건너뛰기 금지 |

**전부 PASS → 라이브 시작 정당성. 그래도 자본 5~10%만 시작 + Step 13 monitoring 24/7 + 자본 단계별 증가.**

**"라이브 가능" 표현 절대 금지.** 대신 "라이브 시작 시 사망률 낮은 후보, 모니터링 + 자본 단계 의무".

## 절대 금지 행동

- ❌ `OOS = list(range(...))` 모듈 레벨 하드코딩
- ❌ `cum = (1+ret).cumprod()` 만으로 MDD/CAGR 계산 (자본 비율 X)
- ❌ optimize → OOS 평가 → 결과 보고 다시 optimize (= OOS=IS)
- ❌ OOS Sharpe 10+ 같은 비현실 결과 받아들이기 ([[high-frequency-strategy-naive-per-trade-compounding-explodes]])
- ❌ MDD threshold 11자리 정밀 (boundary fit, [[mdd-threshold-cliff-via-sweep]])
- ❌ paper trading 없이 라이브
- ❌ paper trading bull-only 기간 (regime 단일 → 무효)
- ❌ Step 13 monitoring 없이 라이브 시작
- ❌ Step 14 자본 단계 건너뛰기 ($100 통과 안 했는데 $10k 시작)
- ❌ "백테 통과 = 라이브 가능" 표현 — 14-gauntlet 다 통과해도 "사망률 낮은 시작 정당성"만 단정 가능
- ❌ 라이브 config (`POSITION_RATIO`, `LEVERAGE`, `SYMBOLS`, 동시포지션) 무시한 백테
- ❌ `evaluate(...)` 함수 안에 `OOS` 같은 module-level 변수 참조 ([[optimizer-on-oos-equals-is-fit-auto-discard]])
- ❌ 라이브 시작 후 decay alarm 무시 (sharpe 반토막 → 즉시 자본 감액 또는 stop)

## 실행 흐름

사용자가 "/safe-backtest"로 호출하거나 새 백테 작성 시:

1. **hypothesis.md 작성 확인** — 없으면 `/hypothesis-validation` Step 1 호출
2. **데이터 분리 확정** — IS/OOS/FWD 연도 명시 (사용자 합의 후 코드에 박음)
3. **Strategy / LiveSimulator / optimize_IS / validate_OOS** 스캐폴드 생성
4. **12-Gauntlet validator** 자동 실행 — 각 단계 PASS/FAIL 보고
5. **단 1회만 OOS 평가** — 재튜닝 시도 시 자동 거부 + 사용자에게 폐기 사유 보고
6. **결과 저장** — `docs/analysis/YYYY-MM-DD-<주제>.md` + INDEX.md 업데이트 ([[hypothesis-validation Step 6-3]])
7. **paper trading 가이드 출력** — 통과 시에만

## 기존 백테스트 마이그레이션 (legacy)

이미 짠 백테스트 코드가 위 원칙 위반이면:
1. OOS 변수 하드코딩 → 함수 인자로 refactor
2. evaluate() 시그니처에 `years` 인자 추가
3. LiveSimulator 통과 강제
4. 기존 옵티마이저 결과 (OOS 직접 fit) → `data/results/_DISCARDED_OOS_FIT/` 폴더로 이동
5. 새 framework로 재실행

## 관련 라이브러리

- [[optimizer-on-oos-equals-is-fit-auto-discard]] — IS=OOS 자동 폐기
- [[mdd-threshold-cliff-via-sweep]] — boundary fit 진단
- [[live-sim-explosion-as-unreal-ret-signal]] — 라이브 시뮬 폭발 시그널
- [[high-frequency-strategy-naive-per-trade-compounding-explodes]] — 거래별 복리 함정
- [[liquidation-not-modeled-makes-high-leverage-fake]] — 청산 모델 부재
- [[backtest-sharpe-vs-real-capital-efficiency-gap]] — Sharpe vs 실전 갭

## 연계 스킬

- `/hypothesis-validation` — 가설 사전 정의 + 결과 게이트 평가
- `backtesting-frameworks` — 일반 backtest 교과서 (look-ahead, survivorship 등 기초)
- `/safe-backtest` (이 스킬) — 프로젝트별 강제 framework + scaffold + 12-gauntlet
