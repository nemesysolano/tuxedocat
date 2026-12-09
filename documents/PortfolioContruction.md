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

1. **Phase 1 — Liquidity, Cooldown & Daily Ranking ([select-portfolio.py](../toolchain/select-portfolio.py), [portfolio-backtest.py](../toolchain/portfolio-backtest.py)) — Implemented:**
   - Layer 1 Finviz liquid universe hygiene (`select-portfolio.py`) + causal `--min-price 10.0`, `--max-daily-entries 4`, `--max-concurrent 25`, `--max-portfolio-heat 0.15`, `--reentry-cooldown 5`, and the Layer-3 composite conviction score $S_i(t)$ with `H-PDE-PRT` / `H-PDE-MPT` family weights.
2. **Phase 2 — Causal Walk-Forward Eligibility & `STOP-HUNTER` Exclusion ([ensemble.py](../toolchain/ensemble.py), [trading.py](../toolchain/trading.py), [portfolio-backtest.py](../toolchain/portfolio-backtest.py)) — Implemented:**
   - Tracks rolling exponentially decayed $R$-multiple PF ($\gamma = 0.90$), Empirical Bayes $\hat{E}_{\text{Bayes}}(t)$ ($N_0 = 5, \mu_0 = 0$), and causal `whipsaw_pct` strictly over `baseline` streams while excluding `baseline` transactions from execution; gates out probation/`STOP-HUNTER` symbols dynamically.
3. **Phase 3 — Volatility-Parity Sizing & Macro Regime Throttle ([portfolio-backtest.py](../toolchain/portfolio-backtest.py)) — Implemented:**
   - Dual `Q_vol` ($\sigma_{\text{target}} = 12\%, M_{\text{eff}} = 15$) + `Q_stop` + `Q_cap` sizing, causal market-proxy 20-day vol throttle $L_{\text{regime}}(t)$, and `SMA_200` bear-tape `LONG REVERSAL` gate (configurable via `--no-regime-overlay`).
4. **Phase 4 — Exposure Band, Sector & Correlation Throttling, Drawdown Circuit Breaker ([portfolio-backtest.py](../toolchain/portfolio-backtest.py)) — Implemented (SPY Hedge Pending Live Integration in [place-order.py](../toolchain/place-order.py)):**
   - Dynamic net-exposure band (`--max-net-exposure`), optional GICS sector gross/net caps (`--sector-csv`), strictly causal 60-day pairwise return correlation cluster throttling (`--corr-threshold 0.65`, `--max-corr-cluster 4`), and the `8%` / `12%` MTM drawdown circuit breaker.

---

## 9. Shared-Capital Portfolio Simulator (`toolchain/portfolio-backtest.py`) ##

[portfolio-backtest.py](../toolchain/portfolio-backtest.py) implements a **single shared-capital daily mark-to-market (MTM) portfolio simulator** combining Layers 2–6 on top of `results/ensemble/` (`Hyperbolic-Only 4` transform filters, with `baseline` used strictly for Layer 2 eligibility state and excluded from trading).

### 9.1 How Each Layer Is Wired ###

- **Layer 2 (`--layer2-mode`):**
  - `causal` *(default — zero lookahead)*: Simulates each symbol's `baseline` streams once during parallel cache build and evaluates decayed PF, $\hat{E}_{\text{Bayes}}$, and `whipsaw_pct` at every decision date using only baseline trades resolved on or before that date (`exit_date <= t`, `check_end_date <= t`). Enforces Cold-Start PDE confirmation (`0.50x` risk), Active (`1.0x`), High-Conviction (`1.25x`), and Probation exclusion.
  - `prescreen`: Also applies the full-history baseline eligibility screen (matching the live watchlist in `ensemble.py`/`trading.py`; useful for inspecting the current live cohort, but contains full-sample selection bias on historical backtests).
  - `off`: Disables Layer 2 gating for A/B comparisons.
- **Layer 3 (Conviction Ranking & Concurrent Heat Caps):** Ranks bar-$t$ candidates by $S_i(t)$, admits at most `--max-daily-entries` (`4`) new positions/day up to `--max-concurrent` (`25`), and caps aggregate open stop-risk heat at `--max-portfolio-heat` (`15%` of MTM equity, trimming shares if partial heat remains).
- **Layer 4 (Volatility-Targeted + Stop-Risk + Notional Sizing):** Sizes each entry as $Q^* = \lfloor L_{\text{regime}} \cdot \min(Q_{\text{stop}}, Q_{\text{vol}}, Q_{\text{cap}})\rfloor$ using strictly causal trailing 20-day realized volatility ($\sigma_{\text{target}} = 12\%$, $M_{\text{eff}} = 15$, vol floor `8%`).
- **Layer 5 (Exposure, Sector, Correlation, Regime & Drawdown Controls):**
  - **Causal Correlation Cluster Throttling (`--corr-threshold 0.65 --max-corr-cluster 4`):** Rejects any entry if $\ge 4$ currently open positions have signed trailing 60-day return correlation $d_i d_j \rho_{60}(i,j;t) \ge 0.65$ (acts as a dynamic statistical sector cap without external metadata).
  - **Optional GICS Sector Caps (`--sector-csv path/to/sectors.csv`):** Enforces `--max-sector-gross 0.25` and `--max-sector-net 0.15` when a `symbol,sector` CSV is provided.
  - **Net-Exposure Band (`--max-net-exposure 0.50`):** Bounds $|\text{GrossLong} - \text{GrossShort}| / E_t$.
  - **Macro Regime Overlay (`--no-regime-overlay` to disable):** Uses `SPY` if present, otherwise a strictly causal equal-weight market proxy across the universe for 20-day vol scaling and `SMA_200` bear-tape gating.
  - **MTM Drawdown Circuit Breaker (`--dd-tier1 8.0 --dd-tier2 12.0`):** Halves risk and caps concurrent slots at `12` above `8%` DD; cuts risk to `0.25x` and restricts entries to PDE-confirmed or High-Conviction setups above `12%` DD until MTM equity closes back above its 20-day EMA.
- **Layer 6 (Execution Realism & MTM Reporting):** Applies Stage 1 `REVERSAL` inflection gating (`tau* / W <= 0.85`), Stage 2 kinematic SL cushion, `t + 1` open-inside-channel / gap-past-stop aborts, `5`-day post-SL same-direction cooldown (`--reentry-cooldown 5`), full Alpaca fees + `5 bps` slippage (`--apply-fees` enabled by default), and daily MTM valuation for true **CAGR, Sharpe, Sortino, Calmar, Realized Vol, Market Beta, Annualized Fee Drag, and Calendar-Year Returns**.

### 9.2 CLI Usage Examples ###

First run builds a fast cache (`results/ensemble/.signal_sum_cache_v3_l2_l5_continuous_h4.pkl`); subsequent runs complete in ~10–15 seconds.

```bash
# 1. Recommended strictly causal shared-capital backtest (highest Sharpe: 0.773, PF 1.817, Max DD 8.20%)
pydevs/bin/python3 toolchain/portfolio-backtest.py \
  --layer2-mode causal \
  --direction-mode long-only \
  --require-filter hyperbolic-pde-prime-ratio \
  --max-net-exposure 0 \
  --no-regime-overlay \
  --max-position-pct 0.10 \
  --risk-pct 0.02 \
  --vol-m-eff 8 \
  --max-portfolio-heat 0.25 \
  --leverage-cap 1.5 \
  --output-csv documents/portfolio-backtest.csv \
  --output-trades documents/portfolio-trades.csv \
  --output-equity documents/portfolio-equity.csv

# 2. Two-way strictly causal backtest with bear-regime shorts (7/9 = 77.8% positive active years, Sharpe 0.728)
pydevs/bin/python3 toolchain/portfolio-backtest.py \
  --layer2-mode causal \
  --direction-mode both \
  --short-regime bear-sma50 \
  --require-filter hyperbolic-pde-prime-ratio \
  --max-net-exposure 0 \
  --no-regime-overlay \
  --max-position-pct 0.10 \
  --risk-pct 0.02 \
  --vol-m-eff 8 \
  --max-portfolio-heat 0.25 \
  --leverage-cap 1.5

# 3. With external GICS sector mapping CSV (columns: symbol,sector)
pydevs/bin/python3 toolchain/portfolio-backtest.py \
  --layer2-mode causal \
  --direction-mode long-only \
  --require-filter hyperbolic-pde-prime-ratio \
  --max-net-exposure 0 \
  --no-regime-overlay \
  --sector-csv documents/sectors.csv \
  --max-sector-gross 0.25 \
  --max-sector-net 0.15

# 4. Run production robustness stress test (walk-forward splits, 0-25 bps slippage, parameter plateau)
pydevs/bin/python3 toolchain/portfolio-backtest.py --stress-test --stress-csv documents/portfolio-stress-test.csv

# 5. Emit daily ranked Core-session order blotter (respecting live open positions, DD tier, heat, sectors & correlation)
pydevs/bin/python3 toolchain/portfolio-backtest.py \
  --emit-today-orders \
  --capital 15000 \
  --peak-equity 15000 \
  --positions-csv documents/positions.csv \
  --sector-csv documents/sectors.csv \
  --orders-csv documents/today-orders.csv

# 6. Refresh Layer 1 universe + export GICS sectors (symbol,sector,industry -> documents/sectors.csv)
toolchain/select-portfolio --tier core --sectors-csv documents/sectors.csv

# 7. Force cache rebuild after regenerating results/ensemble/
pydevs/bin/python3 toolchain/portfolio-backtest.py --refresh-cache
```

### 9.3 Key CLI Flags Reference ###

| Flag | Default | Layer | Purpose |
| :--- | :---: | :---: | :--- |
| `--capital` | `15000.0` | All | Initial shared capital in USD (`$15k` minimal viable whole-share floor) |
| `--layer2-mode` | `causal` | L2 | `causal` (zero hindsight), `prescreen` (full-history baseline screen + causal), or `off` |
| `--directional-layer2` | `False` | L2 | Evaluate Layer 2 baseline eligibility separately for LONG vs SHORT (A/B testable) |
| `--no-cold-start` | `False` | L2 | Block Cold-Start entries (`N < 4` baseline trades) until Layer 2 has `>= 4` resolved trades |
| `--require-filter` | `None` | L3 | Comma-separated filter(s) required to confirm entry (e.g. `hyperbolic-pde-prime-ratio`) |
| `--reason-mode` | `all` | L3 | `all`, `reversal-only`, or `continuation-only` |
| `--max-concurrent` | `25` | L3 | Maximum concurrent open positions |
| `--max-daily-entries` | `4` | L3 | Maximum new entries admitted per trading day (`0` disables) |
| `--max-portfolio-heat` | `0.15` | L3 | Maximum aggregate open stop-risk heat as fraction of MTM equity (`0` disables) |
| `--max-position-pct` | `0.05` | L4 | Maximum notional cap per position (`5%` default; `10%` recommended with `H-PDE-PRT` gate) |
| `--risk-pct` | `0.01` | L4 | Base stop-loss equity risk per trade (`1%` default; `2%` recommended with `H-PDE-PRT` gate) |
| `--target-vol` / `--vol-m-eff` | `0.12` / `15` | L4 | Volatility-parity sizing target (`--no-vol-target` disables) |
| `--max-net-exposure` | `0.50` | L5 | Cap on `|GrossLong - GrossShort| / equity` (`0` disables) |
| `--short-regime` | `bear-sma50` | L5 | Macro gate for `SHORT` entries: `bear-sma50` (default: `Mkt < SMA50 & ret20 < 0`), `bear-sma200`, or `all` |
| `--sector-csv` | `None` | L5 | Optional `symbol,sector` CSV for `--max-sector-gross` (`0.25`) and `--max-sector-net` (`0.15`) |
| `--corr-threshold` / `--max-corr-cluster` | `0.65` / `4` | L5 | Causal 60-day signed correlation cluster cap (`--no-corr-throttle` disables) |
| `--no-regime-overlay` | `False` | L5 | Disables macro 20-day vol throttle and `SMA_200` bear-tape gate |
| `--dd-tier1` / `--dd-tier2` | `8.0` / `12.0` | L5 | MTM drawdown circuit-breaker thresholds in `%` (`--no-dd-breaker` disables) |
| `--direction-mode` | `both` | L6 | `both` (default, paired with `bear-sma50` short gate) or `long-only` |
| `--timeout` | `None` | L6 | Optional time-stop horizon (`w`, `2w`, `3w`, `4w`; keep `None` to preserve right-tail winners) |
| `--reentry-cooldown` | `5` | L6 | Trading-day cooldown after an `SL` exit in the same direction |
| `--apply-fees` / `--no-fees` | `True` | L6 | Includes full Alpaca brokerage fees and `5 bps` per-leg slippage |
| `--output-csv` / `--output-trades` / `--output-equity` | `documents/portfolio-*.csv` | L6 | Summary metrics, trade log, and daily MTM equity curve CSVs |

### 9.4 Empirical Shared-Capital Verification (`2017-03-10` to `2026-12-07`, `9.74` yrs, `1,223` Layer 1 Symbols, `\$15,000`, Full Fees) ###

| Configuration (All Strictly Causal Unless Noted) | Trades | Win Rate | PF | Total Ret | CAGR | Ann Vol | Sharpe | MTM Max DD | Calmar | Beta | Pos Active Yrs |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **1. Layer 1 Only** (`L2–L6 OFF`, Both, `\$100k`) | 2,580 | 34.7% | 1.039 | +16.07% | +1.54% | 8.82% | +0.218 | 17.41% | +0.089 | +0.15 | 50.0% |
| **2. L2 Causal + L3–L6** (Long-Only, All 4 Filters, `5%/1%`) | 521 | 34.4% | 1.242 | +15.52% | +1.49% | 4.16% | +0.378 | 7.94% | +0.188 | +0.12 | 55.6% (`5/9`) |
| **3. + `--require-filter hyperbolic-pde-prime-ratio`** (Long, `5%/1%`) | 248 | 40.7% | 1.800 | +22.84% | +2.13% | 2.96% | +0.729 | **4.57%** | +0.467 | +0.09 | 66.7% (`6/9`) |
| **4. Long + `H-PDE-PRT` Scaled** (`10%` pos, `2%` risk, `M_eff=8`) | **250** | **41.2%** | **1.817** | **+47.33%** | **+4.06%** | **5.34%** | **+0.773** | **8.20%** | **+0.494** | **+0.15** | **66.7% (`6/9`)** |
| **5. Both + `--short-regime bear-sma50` + `H-PDE-PRT` Scaled** (`10%/2%`) | **316** | **40.5%** | **1.567** | **+44.39%** | **+3.84%** | **5.39%** | **+0.728** | **9.10%** | **+0.422** | **+0.13** | **77.8% (`7/9`)** |

**Empirical A/B Findings (What Helped vs. What Hurt):**

1. **Requiring `hyperbolic-pde-prime-ratio` Confirmation Was the #1 Sharpe Lever:** Strictly causal Sharpe jumped from **`+0.378` → `+0.773`** (**+104%**), Profit Factor jumped from **`1.242` → `1.817`**, Win Rate jumped from **`34.4%` → `41.2%`**, and total return tripled from **`+15.52%` → `+47.33%`** (`+4.06%` CAGR at only `5.34%` vol and `8.20%` MTM max DD).
2. **Bear-Regime-Gated Shorts (`--short-regime bear-sma50`) Fixed the Short Leg:** Restricting shorts to `Mkt < SMA50 & ret20 < 0` lifted positive active calendar years to **`7/9` (`77.8%`, exceeding the `>= 75%` institutional target)** while keeping `PF = 1.567`, `Sharpe = +0.728`, `Beta = +0.133`, and `Max DD = 9.10%`.
3. **What A/B Testing Rejected (Keep Disabled by Default):**
   - **Time-stops (`--timeout 2w`/`3w`):** Collapsed PF from `1.253` → `1.007` (`Sharpe 0.029`) by prematurely cutting right-tail winners before TP.
   - **Splitting Layer 2 by direction (`--directional-layer2`):** Collapsed PF from `1.253` → `1.004` by halving baseline sample counts per symbol; combined-direction Layer 2 better measures whether a stock's microstructure respects NIG barriers.
   - **Macro vol throttling (`--no-regime-overlay` beats default):** Scaling down during high-vol dislocations cut sizing during the strategy's strongest alpha regime (`2020`: `+21.94%` long-only, `+24.77%` with bear-sma50 shorts).
