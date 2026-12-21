# Volume Gate: Combined LMSW & Volume-Clock Drift Filter (`LMSW_20 > 0 || VW_DIV_20 > 0`)

## 1. Motivation & Economic Intuition

TuxedoCat's C++ Layer-1/2 ensemble (`normalized-z`, `estimated-stdev`, `log-variance`, `ar-log-vol` across 5 hyperbolic transform filters) and Layer-3/4 risk stack (`4F-MNIG`, `4Osc-ACH`, Tsay Ch. 11 Kalman Suite) operate purely on **calendar-time OHLC prices**. While price-only volatility and macro-regime filters capture extreme blowoff tails, they cannot distinguish between:

1. **Informed accumulation / distribution** — a price move supported by above-normal trading volume on days moving in the signal's direction, and
2. **Hollow / low-volume drift** — a price drift into a barrier where the heaviest-volume days actually traded in the *opposite* direction.

Empirically across TuxedoCat's `1,224`-symbol US equity universe (`289,033` observations), signed volume–return covariance has **near-zero correlation with realized volatility** (`Corr(vol20) = −0.004` for `LMSW_20`, `+0.014` for `VW_DIV_20`), making it orthogonal to `max_stock_vol_cap`, `4Osc-ACH`, and `Kalman HRS-SV`.

---

## 2. Mathematical Formulation

Let $C_k > 0$ be the daily close price and $V_k \ge 0$ be the daily share volume (populated from `QUOTE.VOLUME` via 64-bit `volume_t`) on trading day $k$. All quantities below are **strictly causal** (computed using bars $\le t$).

### 2.1 Daily Log-Return & Tactical Volatility

Define the daily log-return:

$$r_k = \ln\!\left(\frac{C_k}{C_{k-1}}\right)$$

Over a tactical lookback window of $L = 20$ trading days (matching the PDE sleeve's ~23-day average holding horizon), the calendar-time mean return and volatility are:

$$\bar{r}_L(t) = \frac{1}{L}\sum_{k=t-L+1}^{t} r_k, \qquad \sigma_L(t) = \sqrt{\max\!\left(\frac{1}{L}\sum_{k=t-L+1}^{t} r_k^2 - \bar{r}_L(t)^2,\; 10^{-10}\right)}$$

---

### 2.2 Component 1: Llorente–Michaely–Saar–Wang (2002) Interaction (`LMSW_20`)

Following Llorente, Michaely, Saar & Wang (2002, *Review of Financial Studies*), define the strictly-causal **abnormal log-volume** relative to a $B = 60$-day rolling baseline:

$$\overline{\ln V}_B(k) = \frac{1}{N_B(k)} \sum_{\substack{j=k-B+1 \\ V_j > 0}}^{k} \ln V_j, \qquad \widetilde{v}_k = \begin{cases} \ln V_k - \overline{\ln V}_B(k) & \text{if } V_k > 0 \text{ and } N_B(k) > 10 \\ 0 & \text{otherwise} \end{cases}$$

The normalized $L$-day **LMSW volume–return interaction** is:

$$\text{LMSW}_L(t) = \frac{1}{\sigma_L(t)\sqrt{L}} \sum_{k=t-L+1}^{t} r_k \cdot \widetilde{v}_k$$

- **Log-dampening:** Taking $\ln V_k$ prevents a single extreme earnings-day volume spike (e.g., $10\times$ normal volume) from dominating the entire 20-day sum.
- **60-day baseline:** Centering against $\overline{\ln V}_{60}$ detects sustained multi-week institutional participation regimes rather than only within-month fluctuations.
- **Interpretation:** $\text{LMSW}_{20}(t) > 0$ means high-volume days have been predominantly positive (informed buying); $\text{LMSW}_{20}(t) < 0$ means high-volume days have been predominantly negative (informed selling).

---

### 2.3 Component 2: Ané & Geman (2000) Volume-Clock Drift Divergence (`VW_DIV_20`)

Following Clark (1973) and Ané & Geman (2000), asset returns are subordinated to a **volume clock** where each trading day carries weight proportional to its share volume $V_k$. The $L$-day **volume-weighted drift** is:

$$\mu_V(t) = \frac{\sum_{k=t-L+1}^{t} V_k \, r_k}{\sum_{k=t-L+1}^{t} V_k}$$

The **Volume-Clock Drift Divergence** normalizes the gap between volume-time drift and calendar-time drift:

$$\text{VW\_DIV}_L(t) = \frac{\mu_V(t) - \bar{r}_L(t)}{\sigma_L(t)}$$

Algebraically, this is the sample covariance between relative volume and return:

$$\mu_V(t) - \bar{r}_L(t) = \frac{1}{L}\sum_{k=t-L+1}^{t} \left(\frac{V_k}{\bar{V}_L(t)} - 1\right) r_k = \operatorname{Cov}_L\!\left(\frac{V}{\bar{V}_L},\; r\right)$$

Thus $\text{LMSW}_{20}$ and $\text{VW\_DIV}_{20}$ are mathematical cousins measuring the same economic phenomenon — **signed volume–return covariance** — under two complementary volume normalizations:
- $\text{LMSW}_{20}$ uses **log-volume vs. 60-day baseline** (robust to outliers, sensitive to multi-week volume regime shifts).
- $\text{VW\_DIV}_{20}$ uses **linear volume vs. 20-day mean** (sensitive to sharp near-term institutional blocks even during a quiet 60-day baseline).

---

### 2.4 Combined Disjunctive Gate (`LMSW_20 > 0 || VW_DIV_20 > 0`)

For a Layer-3 PDE candidate signal on symbol $i$ at decision bar $t$ with direction $d \in \{+1\text{ (LONG)},\; -1\text{ (SHORT)}\}$, the **Volume Gate** admits the trade if and only if **at least one** of the two volume-clock covariances confirms the signal direction:

$$\text{PASS}(t, d) \iff \Big(d \cdot \text{LMSW}_{20}(t) > 0\Big) \;\lor\; \Big(d \cdot \text{VW\_DIV}_{20}(t) > 0\Big)$$

Equivalently, a candidate is **vetoed** (`volume_gate` skip) only when **both** estimators agree that heavy-volume order flow opposes the signal:

$$\text{VETO}(t, d) \iff \Big(d \cdot \text{LMSW}_{20}(t) \le 0\Big) \;\land\; \Big(d \cdot \text{VW\_DIV}_{20}(t) \le 0\Big)$$

#### Fail-Open Guardrail
If a symbol has missing or zero volume data (`sum_v20 <= 0` or fewer than `10` positive-volume bars in the trailing 60 days), both series return `NaN` and the gate **fails open** (admits the candidate without blocking), preserving full backwards compatibility with price-only feeds or indices.

---

## 3. Why a Layer-3 Gate Instead of a 5th C++ Generator

1. **Avoids consensus vote dilution:** TuxedoCat's ensemble requires `abs_sum >= 3` across the 4 C++ generators (`normalized-z`, `estimated-stdev`, `log-variance`, `ar-log-vol`). If all 4 calendar-time generators agree (`sum = 4`) on a hollow-volume drift, a 5th generator disagreeing still leaves `abs_sum = 3`, failing to block the trade. Conversely, voting `+1` when only 2 calendar-time generators agree weakens the volatility-consensus core.
2. **Matches the tactical holding horizon:** Using $L = 20$ rather than the full C++ `window_size` ($W \in [60, 250]$) avoids penalizing fresh `REVERSAL` signals (`87%` of PDE consensus bars) for stale selling volume from 3–12 months earlier.

---

## 4. Empirical Validation Summary (`h5_g4` + Kalman Ch. 11)

Benchmarked across `1,224` symbols (`2017-03-10` to `2026-12-18`, 9.77 years) on top of the Kalman Ch. 11 `h5_g4` baseline:

| Configuration | End Equity (\$) | CAGR% | Ann Vol% | Sharpe | Excess Sharpe | Max DD% | Calmar | IS Sharpe (`<=2021`) | OOS Sharpe (`>=2022`) | OOS2 (`>=2023`) | PDE Trades | PDE PF | PDE P&L (\$) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Baseline (No Volume Gate) | 46,841 | +12.36 | 9.20 | 1.315 | 1.041 | 12.38 | 0.998 | 1.024 | 1.735 | 2.064 | 85 | 3.11 | +15,236 |
| `LMSW_15 > 0` | 47,674 | +12.56 | 8.35 | 1.463 | 1.161 | 11.75 | 1.069 | 1.243 | 1.847 | 1.950 | 52 | 5.09 | +14,129 |
| `LMSW_20 > 0` | 51,606 | +13.48 | 8.19 | 1.589 | 1.281 | 11.06 | 1.218 | 1.336 | 2.006 | 1.997 | 55 | 6.08 | +17,269 |
| `VW_DIV_20 > 0` | 48,050 | +12.65 | 8.04 | 1.525 | 1.212 | 9.80 | 1.291 | 1.312 | 1.945 | 1.970 | 54 | 4.92 | +14,534 |
| **`LMSW_20 > 0 \|\| VW_DIV_20 > 0`** | **51,414** | **+13.43** | **8.20** | **1.582** | **1.275** | **11.06** | **1.214** | **1.336** | **1.992** | **2.038** | **58** | **5.51** | **+17,243** |

- **27 hollow-volume PDE trades removed** (`85 → 58`), which were a net loss of `−$2,007`.
- **Both In-Sample (`+0.312`) and Out-of-Sample (`+0.257`) Sharpe improve simultaneously**, while cutting MTM Max Drawdown (`12.38% → 11.06%`) and nearly doubling PDE Profit Factor (`3.11 → 5.51`).

---

## 5. Production Implementation & CLI Controls

Implemented in `toolchain/portfolio-backtest.py` across:
- **Cache loaders** (`load_symbol_ensemble_sum_task`, `load_symbol_continuous_transform_task`, `CACHE_SCHEMA_VERSION = "v3_l2_l5_vol"`): loads the `volume` column from ensemble journal CSVs into `sdata["volumes"]`.
- **Helper** (`compute_volume_gate_series`): computes strictly-causal `lmsw` and `vw_div` arrays in $O(N)$ prefix sums per symbol.
- **Layer-3 PDE entry gate** in both `run_portfolio_backtest` and `emit_today_orders` (skip counter: `skip_stats["volume_gate"]`), shared automatically across `run_stress_test_suite`.

| CLI Flag | Default | Description |
| :--- | :--- | :--- |
| `--no-volume-gate` | Enabled (`True`) | Disables the Layer-3 `LMSW_20 > 0 \|\| VW_DIV_20 > 0` PDE volume gate. |
| `--volume-gate-window` | `20` | Tactical covariance lookback window $L$ (trading days). |
| `--volume-gate-baseline` | `60` | Causal log-volume baseline window $B$ (trading days) for `LMSW`. |
