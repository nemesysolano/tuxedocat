# Institutional Portfolio Construction Architecture #

This document specifies the **portfolio construction layer** designed to sit on top of the consolidated **`Hyperbolic-Only 4`** ($\lambda = 10^{-6}$) signal engine (`hyperbolic-general`, `hyperbolic-prime-ratio`, `hyperbolic-pde-matrix-product`, and `hyperbolic-pde-prime-ratio`; cf. [PDEAndMatrixTransform.md](PDEAndMatrixTransform.md) and [trading-guide.md](trading-guide.md)).

---

## 1. Empirical Baseline & Why Portfolio Construction Is the Primary Lever ##

Controlled benchmarks across the `tuxedocat` universe establish two decisive facts:

1. **The Signal Engine Has Genuine Positive Expectancy:**
   - On an unbiased 200-symbol stratified sweep (`close >= $10`, `R² > 0.95`, `coeff_drift <= 6.0`, `z_pred >= -0.50`), every Hyperbolic NIG filter achieved positive expectancy — led by `hyperbolic-pde-matrix-product` ($\lambda = 10^{-6}$, `PF(R) = 1.322`, `+0.232 R/trade`) and `hyperbolic-pde-prime-ratio` (`PF(R) = 1.222` at $\lambda = 10^{-4}$ / `+17.5 R` at $\lambda = 10^{-6}$).
   - Across the full `1,486`-symbol [trading.csv](trading.csv) universe (`Hyperbolic-Only 4`, $\lambda = 10^{-6}$), `hyperbolic-pde-prime-ratio` generated `+$8,086.61` (`+$31.84/sym`, `2.19%` med DD) and ranked #1 on profitable symbols in [signal-accuracy.csv](signal-accuracy.csv) (`med PF = 2.74`, `+$564.43/sym`, `0.00%` med Win MAE).
2. **The Portfolio Layer Is Currently the Bottleneck:**
   - Running `Hyperbolic-Only 4` unhedged across all `1,610` symbols (`--min-price 10.0`, compounded, full fees/slippage) delivered **`+19.05%` total (~`2.2%` CAGR), `PF 1.03`, and `31.90%` Max Drawdown** (Calmar $\approx 0.07$), with `~3%` annualized fee drag.
   - Typical institutional systematic swing pods target **Sharpe `1.0–2.0`, Max Drawdown `8%–15%`, Calmar `0.7–1.5`, and annualized fee drag `< 1.2%`**.

Bridging that gap does not require more transform filters — it requires six disciplined portfolio construction layers between signal generation (`tuxedocat`) and order execution ([place-order.py](../toolchain/place-order.py)).

```mermaid
flowchart TD
    A["Hyperbolic-Only 4 Signals (bar t close)"] --> B["Layer 1: Liquid Universe & Event Hygiene"]
    B --> C["Layer 2: Causal Walk-Forward Eligibility & Profile Gate"]
    C --> D["Layer 3: Cross-Sectional Conviction Ranking & Daily Cap"]
    D --> E["Layer 4: Dual Vol-Parity & Stop-Risk Position Sizing"]
    E --> F["Layer 5: Beta Neutralization, Sector Caps & Regime Overlay"]
    F --> G["Layer 6: Execution Netting & Drawdown Circuit Breaker"]
```

---

## 2. Layer 1 — Liquid Universe Hygiene ##

Run `select-portfolio.py` before `ensemble`.

Empirical decomposition of the `1,608`-symbol universe showed that the `409` liquid core tickers were strongly net profitable (`+$16.6k` to `+$19.3k`), whereas the `1,100+` peripheral small/micro-cap tickers generated nearly all of the negative drag (`-$55.5k`) due to gap risk, thin books, and noisy reversals.

Enforce strictly causal universe filters at bar $t$ before scoring any signal:

1. **Causal Price Floor:**
   $$\text{Close}_{i,t} \ge \$10.00$$
   *(Already validated in portfolio backtests: improved full-universe return by `+36.9` percentage points.)*
2. **Trailing 20-Day Average Daily Dollar Volume (ADDV):**
   $$\text{ADDV}_{i,20}(t) = \frac{1}{20}\sum_{k=0}^{19} \text{Close}_{i,t-k}\,\text{Volume}_{i,t-k} \ge \$20{,}000{,}000$$
   - **Core Tier:** $\text{ADDV}_{20} \ge \$20\text{M}$ (full risk allocation, e.g., S&P 500 / Russell 1000 liquidity).
   - **Satellite Tier (Optional):** $\$5\text{M} \le \text{ADDV}_{20} < \$20\text{M}$ capped at `0.5x` max position size.
   - **Excluded:** $\text{ADDV}_{20} < \$5\text{M}$ (realized slippage routinely exceeds the modeled `5 bps`).
3. **Participation Cap:** Single-order notional must never exceed **`1.0%` of $\text{ADDV}_{i,20}(t)$** to avoid market impact.
4. **Corporate Action & Event Hygiene:**
   - Retain the existing `> 300%` split-discontinuity detector and `t + 1` gap-past-stop abort.
   - When an earnings calendar feed is integrated, block new entries within **`[-2, +1]` trading days** of scheduled earnings announcements (binary overnight jump risk invalidates continuous NIG diffusion barriers).
   - For `SHORT` candidates, verify live Alpaca `easy_to_borrow` / `shortable` status prior to ranking so unfillable shorts do not consume daily entry slots.

---

## 3. Layer 2 — Causal Walk-Forward Eligibility (Eliminating Hindsight Bias) ##

Implemented in  `ensemble.py` and `trading.py`.

Filtering live trades using full-history profitability from [trading.csv](trading.csv) or [ensemble.csv](ensemble.csv) uses full-period hindsight. An institutional portfolio replaces static profitability tables with a **strictly causal walk-forward eligibility filter** evaluated using only trades that **closed strictly before bar $t$**.

### 3.1 Rolling / Exponentially Decayed Walk-Forward Expectancy ###

For each symbol $i$, track its sequence of causally resolved historical trades $\mathcal{H}_i(t) = \{R_{i,1}, \dots, R_{i,N_i}\}$ (measured in realized fee-adjusted $R$-multiples) completed prior to date $t$. Using exponential decay $\gamma = 0.90$ per trade (effective memory $\approx 10$ trades, $\sim 2\text{–}3$ years), compute:

$$W_i = \sum_{m=1}^{N_i} \gamma^{N_i - m}, \qquad \bar{R}_i(t) = \frac{1}{W_i}\sum_{m=1}^{N_i} \gamma^{N_i - m} R_{i,m}, \qquad \text{PF}_i(t) = \frac{\sum_{R_{i,m} > 0} \gamma^{N_i - m} R_{i,m}}{\sum_{R_{i,m} < 0} \gamma^{N_i - m} |R_{i,m}|}$$

To avoid overfitting tickers with only $1\text{–}2$ lucky trades, apply **Empirical Bayes shrinkage** toward a conservative prior expectancy $\mu_0 = 0.0$ with prior strength $N_0 = 5$:

$$\hat{E}_{i,\text{Bayes}}(t) = \frac{W_i\,\bar{R}_i(t) + N_0\,\mu_0}{W_i + N_0}$$

**Causal Eligibility Rules at Bar $t$:**

| Regime | Causal Condition (Strictly Prior to $t$) | Action |
| :--- | :--- | :--- |
| **Cold Start** | $N_i < 4$ resolved trades | Allow only in Core Liquid Tier (`ADDV >= $20M`) at `0.5x` probe risk if confirmed by `H-PDE-PRT` or `H-PDE-MPT` |
| **Active Eligible** | $N_i \ge 4$, $\text{PF}_i(t) \ge 1.10$, and $\hat{E}_{i,\text{Bayes}}(t) > 0$ | Eligible at standard (`1.0x`) or high-conviction (`1.25x` if $\text{PF}_i \ge 1.50$) risk |
| **Probation / Excluded** | $N_i \ge 4$ and ($\text{PF}_i(t) < 1.00$ or trailing `whipsaw_pct >= 25%`) | Exclude from new entries (`STOP-HUNTER` symbols averaged `-$352/sym` with `21.4%` profitability in [trading.csv](trading.csv)) |

---

## 4. Layer 3 — Cross-Sectional Conviction Ranking & Daily Entry Throttling ##

In the current unthrottled engine, quiet months generate `11–25` signals while volatility spikes (e.g., March 2020) dump **`130+` correlated signals in a single month**, filling the book at peak correlation right before secondary drawdowns.

Instead of taking every candidate that crosses `R² > 0.95` equally, rank all eligible bar-$t$ candidates cross-sectionally using a dimensionless **Composite Conviction Score** $S_i(t)$:

$$S_i(t) = w_{\text{fil}}(f_i)\,\Big[\; 0.30\,z_{R^2,i} \;+\; 0.25\,z_{\text{pred},i} \;+\; 0.20\,z_{\text{stab},i} \;+\; 0.15\,z_{\text{wf},i} \;+\; 0.10\,z_{\text{weyl},i} \;\Big]$$

where:
- **Filter-Family Prior Weight $w_{\text{fil}}(f_i)$** (calibrated from unbiased Experiment 1 & [trading.csv](trading.csv) performance):
  - `hyperbolic-pde-prime-ratio`: **`1.25`** (highest profitable-symbol median PF `2.74`, `0%` Win MAE, `+$8.1k` full-universe net P/L)
  - `hyperbolic-pde-matrix-product`: **`1.20`** (highest unbiased 200-symbol `PF(R) = 1.322`, `+0.232 R/trade`)
  - `hyperbolic-prime-ratio`: **`1.05`** (positive full-universe P/L, `43.0%` prof)
  - `hyperbolic-general`: **`0.90`** (high-frequency liquidity anchor; largest trade volume)
- **Coherence Surplus:** $z_{R^2,i} = \operatorname{clip}\!\left(\frac{R_i^2 - 0.95}{0.05},\; 0,\; 1\right)$
- **Forward Return Alignment:** $z_{\text{pred},i} = \operatorname{clip}\!\left(\frac{d_i\,\hat{r}_{i,t+1}}{\sigma_{i,t}},\; -0.5,\; +2.0\right) / 2.0$
- **Operator Stability (Inverse Drift):** $z_{\text{stab},i} = \frac{1}{1 + d_{\mathbf{c},i}}$ (rewards low `coeff_drift`, penalizing regime breaks)
- **Causal Walk-Forward Quality:** $z_{\text{wf},i} = \operatorname{clip}\!\left(\hat{E}_{i,\text{Bayes}}(t) / 0.30,\; 0,\; 1\right)$
- **Causally Centered Weyl Alignment:** $z_{\text{weyl},i} = \operatorname{clip}\!\left(d_i\,(\bar{\xi}_{i,t} - \bar{\xi}_{i,\text{hist}}),\; -1,\; +1\right)$

**Daily Admission Budget:**
- Admit at most **$K_{\max} = 4$ new positions per trading day** (ranked strictly by $S_i(t)$), capped at **$M_{\max} = 20\text{–}30$ concurrent open positions** (preventing crash-day capital flooding while keeping portfolio diversification high across the `11.5`-day average hold).

---

## 5. Layer 4 — Volatility-Targeted Risk Parity & Stop-Risk Sizing ##

Static `5%` notional caps allocate equal dollars to a `15%`-vol utility and an `80%`-vol biotech stock, causing high-volatility names to dominate portfolio variance and drawdown.

Size every admitted position $i$ using the **minimum of three institutional risk ceilings** at equity $E_t$:

1. **Stop-Loss Risk Ceiling (from [trading-guide.md](trading-guide.md)):**
   $$Q_{i,\text{stop}} = \frac{r_{\text{risk},i} \cdot E_t}{\big|\text{Entry}_{i,\text{eff}} - \text{sl\_cushioned}_i\big|}$$
   with conviction-scaled per-trade stop risk $r_{\text{risk},i} \in [0.50\%,\; 1.00\%]$ (reduced to `0.50%` during cold starts or portfolio drawdown de-escalation).
2. **Volatility-Parity Ceiling (Annualized Portfolio Target $\sigma_{\text{target}} = 12\%$):**
   Let $\sigma_{i,20}(t)$ be symbol $i$'s trailing 20-day annualized realized volatility and $M_{\text{eff}} \approx 15$ be the target effective independent positions:
   $$Q_{i,\text{vol}} = \frac{\left(\sigma_{\text{target}} / \sqrt{M_{\text{eff}}}\right)}{\sigma_{i,20}(t) \cdot \text{Entry}_{i,\text{eff}}} \cdot E_t$$
3. **Notional & Liquidity Ceiling:**
   $$Q_{i,\text{cap}} = \min\!\left(\frac{0.05\,E_t}{\text{Entry}_{i,\text{eff}}},\;\; \frac{0.01\,\text{ADDV}_{i,20}(t)}{\text{Entry}_{i,\text{eff}}}\right)$$

Final order quantity (scaled by the macro regime multiplier $L_{\text{regime}}(t) \in [0.35, 1.0]$ from Layer 5):

$$Q_i^* = \left\lfloor L_{\text{regime}}(t) \cdot \min\!\big(Q_{i,\text{stop}},\; Q_{i,\text{vol}},\; Q_{i,\text{cap}}\big) \right\rfloor$$

---

## 6. Layer 5 — Market-Beta Neutralization, Sector Caps & Macro Regime Overlay ##

The primary driver of the `31.90%` historical portfolio drawdown is **unhedged net long beta during broad-market selloffs**, when `REVERSAL` long signals cluster across falling equities simultaneously.

### 6.1 Rolling Portfolio Beta Neutralization ###

For each open position $i$, estimate its trailing 60-day causal OLS beta $\beta_i(t) = \frac{\operatorname{Cov}_{60}(r_i, r_{\text{SPY}})}{\operatorname{Var}_{60}(r_{\text{SPY}})}$ against `SPY` (or `IWM` if mid/small-cap tilted). Compute net portfolio beta at market close:

$$\beta_P(t) = \frac{1}{E_t}\sum_{i \in \text{Open}(t)} \text{SignedNotional}_i(t)\,\beta_i(t)$$

Maintain $|\beta_P(t)| \le 0.20$ using two complementary controls:

1. **Dynamic Net-Exposure Band (Pre-Trade):** Cap gross directional imbalance at $\big|\text{GrossLong} - \text{GrossShort}\big| \le 0.35\,E_t$. When the book is net long near the ceiling, reserve incoming daily admission slots for top-ranked `SHORT` candidates until balance is restored.
2. **Explicit `SPY` Beta Hedge (Post-Close Overlay):** Whenever $|\beta_P(t)| > 0.20$, hold an offsetting `SPY` hedge position:
   $$N_{\text{SPY}}(t) = -\operatorname{sign}(\beta_P(t))\,\big(|\beta_P(t)| - 0.10\big)\,E_t$$
   Rebalance the `SPY` hedge only when the unhedged drift exceeds a **`0.10` beta deadband** (eliminating unnecessary daily hedge turnover while capping market-crash exposure).

### 6.2 Sector Concentration Limits ###

Map each ticker to its GICS sector (11 sectors) and enforce at entry:
- **Gross Sector Cap:** $\sum_{i \in s} |\text{Notional}_i| \le 0.25\,E_t$
- **Net Sector Cap:** $\big|\sum_{i \in s} \text{SignedNotional}_i\big| \le 0.15\,E_t$

This prevents correlated single-sector blowups (e.g., entering 6 regional banks or 6 biotech names on the same day).

### 6.3 Macro Volatility & Trend Regime Throttle ###

Compute trailing 20-day annualized volatility $\sigma_{\text{SPY},20}(t)$ and the 200-day simple moving average $\text{SMA}_{200}(\text{SPY})$:

- **Volatility-Scaled Gross Leverage:**
  $$L_{\text{regime}}(t) = \operatorname{clip}\!\left(\frac{0.15}{\sigma_{\text{SPY},20}(t)},\;\; 0.35,\;\; 1.00\right)$$
  When `SPY` volatility jumps from `15%` to `35%`, gross sizing automatically scales down to `0.43x` without halting signal capture.
- **Bear-Tape `REVERSAL` Gate:** When $\text{Close}_{\text{SPY},t} < \text{SMA}_{200}(\text{SPY})$, restrict new counter-trend `LONG REVERSAL` entries to high-conviction setups only (either confirmed by Formulation C `hyperbolic-pde-*` or causal $\text{PF}_i(t) \ge 1.50$).

### 6.4 Portfolio-Level Drawdown Circuit Breaker ###

Track live portfolio drawdown $\text{DD}_t = 1 - \frac{E_t}{\max_{s \le t} E_s}$:
- **$\text{DD}_t \ge 8\%$:** Reduce new position risk multiplier by `0.50x` (`r_risk <= 0.50%`) and tighten `MAX_CONCURRENT` to `12`.
- **$\text{DD}_t \ge 12\%$:** Freeze all new `REVERSAL` entries (allow only `CONTINUATION` + `SPY` beta hedge) until portfolio equity closes back above its 20-day EMA.

---

## 7. Layer 6 — Turnover Control, Execution Cost Reduction & Acceptance Targets ##

### 7.1 Cutting Annualized Fee Drag From `~3.0%` to `< 1.2%` ###

1. **Higher Target-to-Cost Floor on Satellite Names:** Keep `MIN_TP_PCT >= 4.0%` on Core tickers (`ADDV >= $20M`) and raise to `>= 6.0%` on smaller Satellite tickers (`$5M–$20M`).
2. **Passive Limit Execution on Staged Entries:** Continue submitting the `15%` `REVERSAL` pullback tranche as a resting limit order (`pullback_limit`, TTL `<= 2` bars), and consider midpoint-pegged or `5`-minute VWAP limit entries after open on `CONTINUATION` orders to avoid opening-auction spread spikes.
3. **Overlap / Re-Entry Cooldown:** After stopping out on symbol $i$, impose a **`5`-trading-day cooldown** before re-entering symbol $i$ in the same direction (eliminates repeated whipsaw churn).

### 7.2 Institutional Validation Targets (Out-of-Sample Walk-Forward) ###

Before promoting any portfolio configuration to live capital, validate it causally in [portfolio-backtest.py](../toolchain/portfolio-backtest.py) against these institutional benchmarks:

| Metric | Current Unhedged `Hyperbolic-Only 4` | Institutional Target (Phase 1–4 Complete) |
| :--- | :---: | :---: |
| **Annualized Return (CAGR)** | `~2.2%` (`+19.05%` / 8 yr) | **`8%–15%`** (at `10%–12%` realized vol) |
| **Annualized Sharpe Ratio** | `< 0.30` | **`>= 1.00`** (`>= 1.25` stretch) |
| **Profit Factor** | `1.03` | **`>= 1.20`** |
| **Max Portfolio Drawdown** | `31.90%` | **`<= 15.0%`** (`<= 12%` with `SPY` hedge) |
| **Calmar Ratio ($\text{CAGR} / \text{MaxDD}$)** | `~0.07` | **`>= 0.75`** |
| **Realized Beta to `SPY`** | Unconstrained (net long bias) | **`[-0.20, +0.20]`** |
| **Annualized Fee Drag** | `~3.0%` | **`<= 1.2%`** |
| **Calendar-Year Consistency** | Negative in high-vol bear regimes | Positive in **`>= 75%`** of calendar years (including 2020 & 2022) |

---

## 8. Concrete Implementation Roadmap in `toolchain/` ##

Each layer maps cleanly onto existing scripts without modifying the C++ transform math:

1. **Phase 1 — Liquidity, Cooldown & Daily Ranking ([portfolio-backtest.py](../toolchain/portfolio-backtest.py)):**
   - Add `--min-addv 20000000` (20-day dollar volume from OHLCV), `--max-daily-entries 4`, `--max-concurrent 25`, `--reentry-cooldown 5`, and the Layer-3 composite conviction score $S_i(t)$ with `H-PDE-PRT` / `H-PDE-MPT` family weights.
2. **Phase 2 — Causal Walk-Forward Eligibility & `STOP-HUNTER` Exclusion ([portfolio-backtest.py](../toolchain/portfolio-backtest.py), [trading.py](../toolchain/trading.py)):**
   - Track rolling exponentially decayed $R$-multiple PF and `whipsaw_pct` strictly causally per symbol; gate out probation/`STOP-HUNTER` symbols dynamically.
3. **Phase 3 — Volatility-Parity Sizing & Macro Regime Throttle ([portfolio-backtest.py](../toolchain/portfolio-backtest.py), [place-order.py](../toolchain/place-order.py)):**
   - Add `Q_vol` ($\sigma_{\text{target}} = 12\%$), `SPY` 20-day vol throttle $L_{\text{regime}}(t)$, and `SMA_200(SPY)` bear-tape `LONG REVERSAL` gate.
4. **Phase 4 — Rolling `SPY` Beta Hedge, Sector Caps & Drawdown Circuit Breaker ([portfolio-backtest.py](../toolchain/portfolio-backtest.py), [place-order.py](../toolchain/place-order.py)):**
   - Integrate trailing 60-day `SPY` beta tracking, the `0.10`-deadband `SPY` hedge leg, `25%` gross / `15%` net GICS sector caps, and the `8%` / `12%` portfolio drawdown de-escalation rules.
