# Portfolio Backtest & Daily Order Blotter Guide (`portfolio-backtest.py`)

This guide documents how to run, configure, stress-test, and operate [`toolchain/portfolio-backtest.py`](../toolchain/portfolio-backtest.py) — the strictly causal, shared-capital institutional portfolio simulator implementing **Layers 2–6** of [PortfolioContruction.md](PortfolioContruction.md) on top of the **3-sleeve orthogonal engine** (**Complex + Quaternion PDE `h5`**, **Cross-Sectional `6-1-sharpe` Momentum**, and **Monthly `5d` Residual Mean Reversion**) plus **Idle-Cash 3M T-Bill Sweep (`SGOV`/`BIL` proxy)**.

---

## 1. Prerequisites & Upstream Data Pipeline

`portfolio-backtest.py` consumes the per-symbol signal CSVs produced by the C++ `bin/tuxedocat` ensemble run (default directory: `results/ensemble/`).

1. **Liquid Universe & GICS Sectors (Layer 1):**
   Run `toolchain/select-portfolio.py` to generate the Layer 1 liquid universe and GICS sector mapping ([`results/sectors.csv`](../results/sectors.csv)):
   ```bash
   pydevs/bin/python3 toolchain/select-portfolio.py --tier core --sectors-csv results/sectors.csv
   ```
2. **Split-Adjusted Quotes & C++ Signal Generation:**
   Ensure quotes in SQL Server `QUOTE` are split-adjusted (`Adjustment.SPLIT` in [`toolchain/alpaca-quotes.py`](../toolchain/alpaca-quotes.py)) and `results/ensemble/` has been populated by `bin/tuxedocat` across the 3 generators (`normalized-z`, `estimated-stdev`, `log-variance`) and 6 folders (`baseline` + `h5`: 4 Complex Hyperbolic + `hyperbolic-quaternion-pde-matrix-product`).
   - `baseline` CSVs are used **strictly** for causal Layer 2 walk-forward eligibility (`exit_date <= t`) and are **never traded**.
   - On the first run, `portfolio-backtest.py` builds a binary cache at `results/ensemble/.signal_sum_cache_v3_l2_l5_continuous_h5.pkl`. Subsequent runs load in ~2 seconds.
   - **Important:** Pass `--refresh-cache` once whenever you regenerate CSVs in `results/ensemble/`.

---

## 2. Operating Modes & Sample Commands

All commands below are run from the repository root using `pydevs/bin/python3`.

### 2.1 Standalone PDE Backtest (Default — Lowest Drawdown)

Runs the default strictly causal shared-capital backtest (`$15,000` capital, `M7_PARAMETRIC` barriers with physical `base_σ` & `exp(μ·W)`, `hyperbolic-pde-prime-ratio` confirmation, `MinW = 20`, `MinHVol = 10%`, `--l2-min-pf 1.00`, bear-regime gated shorts, Alpaca fees + `5 bps` slippage) with GICS sector caps:

```bash
pydevs/bin/python3 toolchain/portfolio-backtest.py \
  --sector-csv results/sectors.csv \
  --max-sector-gross 0.30 \
  --max-sector-net 0.25 \
  --output-csv results/portfolio-backtest.csv \
  --output-trades results/portfolio-trades.csv \
  --output-equity results/portfolio-equity.csv
```

After regenerating `results/ensemble/` CSVs, add `--refresh-cache`:

```bash
pydevs/bin/python3 toolchain/portfolio-backtest.py \
  --refresh-cache \
  --sector-csv results/sectors.csv \
  --max-sector-gross 0.30 \
  --max-sector-net 0.25 \
  --output-equity results/portfolio-equity.csv
```

### 2.2 Dual-Sleeve Backtest (PDE + Orthogonal Cross-Sectional Momentum)

Enables the second alpha sleeve (`6-1-sharpe` cross-sectional risk-adjusted momentum, `35%` equity budget, top `10` stocks, `21`-day rebalance, `ρ = +0.083` daily return correlation vs. PDE) sharing the exact same capital, heat cap, GICS sector limits, correlation throttle, and drawdown circuit breaker:

```bash
pydevs/bin/python3 toolchain/portfolio-backtest.py \
  --enable-momentum-sleeve \
  --mom-mode 6-1-sharpe \
  --mom-alloc 0.35 \
  --mom-top-k 10 \
  --mom-rebalance-days 21 \
  --sector-csv results/sectors.csv \
  --max-sector-gross 0.30 \
  --max-sector-net 0.25 \
  --output-csv results/portfolio-backtest-dual.csv \
  --output-trades results/portfolio-trades-dual.csv \
  --output-equity results/portfolio-equity-dual.csv
```

### 2.3 16-Scenario Production Stress Test (`--stress-test`)

Evaluates 16 independent scenarios in one command:
- **5 Walk-Forward Splits:** Full Sample, In-Sample (`<= 2021-12-31`), Out-of-Sample Holdout (`>= 2022-01-01`), Post-Warmup A (`2019–2022`), Post-Warmup B (`2023–2026`)
- **5 Slippage Sensitivity Levels:** `0`, `5`, `10`, `15`, and `25 bps` per leg
- **6 Parameter Stability Plateau Checks:** `corr_threshold ∈ {0.55, 0.75}`, `vol_m_eff ∈ {6, 12}`, and conservative/aggressive sizing pairs (`5% / 1%` vs. `12% / 2.5%`)

```bash
# Standalone PDE 16-scenario stress test
pydevs/bin/python3 toolchain/portfolio-backtest.py \
  --stress-test \
  --sector-csv results/sectors.csv \
  --max-sector-gross 0.30 \
  --max-sector-net 0.25 \
  --stress-csv results/portfolio-stress-test.csv

# Dual-Sleeve (PDE + Momentum) 16-scenario stress test
pydevs/bin/python3 toolchain/portfolio-backtest.py \
  --enable-momentum-sleeve \
  --stress-test \
  --sector-csv results/sectors.csv \
  --max-sector-gross 0.30 \
  --max-sector-net 0.25 \
  --stress-csv results/portfolio-stress-test-dual-sleeve.csv
```

### 2.4 Daily Production Order Blotter (`--emit-today-orders`)

Single-source-of-truth daily order emitter. Runs the latest decision bar (or `--as-of-date YYYY-MM-DD`) through the exact same Layers 2–6 gates as the backtester, accounting for your currently open live positions (`--positions-csv`) and live account high-water mark (`--peak-equity`) so slot, heat, GICS sector, correlation, and drawdown circuit-breaker rules match production 1:1.

```bash
# 1) Standalone PDE (default, --l2-min-pf 1.00) + today's RTH order blotter
pydevs/bin/python3 toolchain/portfolio-backtest.py --emit-today-orders \
  --sector-csv results/sectors.csv --max-sector-gross 0.30 --max-sector-net 0.25

# 2) Dual-Sleeve (PDE + 35% Orthogonal Momentum) + today's RTH order blotter
pydevs/bin/python3 toolchain/portfolio-backtest.py --enable-momentum-sleeve --emit-today-orders \
  --sector-csv results/sectors.csv --max-sector-gross 0.30 --max-sector-net 0.25

# 3) Live account state integration (with open positions from fetch-positions.py and account equity/HWM)
pydevs/bin/python3 toolchain/portfolio-backtest.py \
  --emit-today-orders \
  --capital 18450.00 \
  --peak-equity 19200.00 \
  --positions-csv results/open-positions.csv \
  --sector-csv results/sectors.csv \
  --max-sector-gross 0.30 \
  --max-sector-net 0.25 \
  --orders-csv results/today-orders.csv
```

### 2.5 Common A/B Research & Diagnostic Commands

```bash
# Out-of-sample holdout window only (baseline history before 2022 remains visible causally)
pydevs/bin/python3 toolchain/portfolio-backtest.py \
  --start-date 2022-01-01 \
  --sector-csv results/sectors.csv --max-sector-gross 0.30 --max-sector-net 0.25

# Compare stricter Layer 2 PF threshold (1.10 vs default 1.00) or disable Layer 2
pydevs/bin/python3 toolchain/portfolio-backtest.py --l2-min-pf 1.10
pydevs/bin/python3 toolchain/portfolio-backtest.py --layer2-mode off

# Compare legacy swing barriers vs default M7_PARAMETRIC barriers
pydevs/bin/python3 toolchain/portfolio-backtest.py --barrier-mode legacy

# Optional: download clean RTH 4H bars (2 bars/day -> alpaca_4h.csv) for future 4H C++ ensemble runs
pydevs/bin/python3 toolchain/alpaca-quotes.py --timeframe 4H --full-refresh-years 10
```

---

## 3. Verified Benchmark Reference (`$15,000` Capital, 1,404 Split-Adjusted Symbols)

Both default Standalone PDE and Dual-Sleeve configurations pass **16/16** stress-test scenarios cleanly positive:

| Metric / Scenario | Standalone PDE (`--l2-min-pf 1.00`) | Dual-Sleeve (`--enable-momentum-sleeve`) |
| :--- | :---: | :---: |
| **Full Sample (`2017–2026`)** | `216` trd · PF `1.909` · **`+128.07%`** (`+8.82%` CAGR) | **`935` trd (4.3×)** · `52.1%` WR · PF `1.470` · `+111.98%` (`+8.01%` CAGR) |
| **Full Sample Sharpe / Calmar** | **`+0.887`** / **`+0.923`** | `+0.777` / `+0.534` |
| **Full Sample MTM Max DD** | **`9.56%`** | `15.00%` |
| **OOS Holdout (`2022–2026`)** | `109` trd · `+36.85%` · Sharpe `+0.685` · Max DD `9.49%` | **`579` trd** · **`+61.02%` (`+10.14%` CAGR)** · **Sharpe `+0.862`** · Max DD `12.55%` |
| **Post-Warmup B (`2023–2026`)** | `85` trd · `+42.50%` · Sharpe `+1.049` · **Max DD `7.63%`** | **`510` trd** · **`+71.62%` (`+14.72%` CAGR)** · **Sharpe `+1.249`** · **Calmar `+1.316`** |
| **25 bps / leg (5× Slippage)** | `+100.30%` · PF `1.748` · Sharpe `+0.770` | `+65.21%` · PF `1.323` · Sharpe `+0.584` |

**Choosing a Mode:**
- Use **Standalone PDE (default)** to prioritize institutional minimum drawdown (`9.56%` Max DD, `Calmar +0.923`, `PF 1.909`, low `0.21%/yr` fee drag).
- Add **`--enable-momentum-sleeve`** to maximize trade breadth (`~96` trades/year vs. `~22/yr`) and recent OOS compounding (`2022–2026` Sharpe `+0.862`, `2023–2026` Sharpe `+1.249`).

---

## 4. Complete CLI Flag Reference

### 4.1 Inputs, Cache & Date Window

| Flag | Default | Description |
| :--- | :--- | :--- |
| `--ensemble-dir` | `results/ensemble` | Root directory containing generator/filter CSV folders. |
| `--transform-mode` | `continuous` | `continuous` (mean coherence $R^2$, drift, forward $z_{\text{pred}}$) or `binary`. |
| `--filter-mode` | `all` | Used in `binary` mode (`all`, `intersection`, or a single filter name). |
| `--refresh-cache` | `False` | Rebuild `.signal_sum_cache_*.pkl` from raw CSVs (required after refreshing `results/ensemble/`). |
| `--start-date` | `None` | Inclusive backtest start date (`YYYY-MM-DD`); earlier `baseline` history remains causally visible for Layer 2. |
| `--end-date` | `None` | Inclusive backtest end date (`YYYY-MM-DD`). |
| `--capital` | `15000.0` | Initial shared capital (or live account equity for `--emit-today-orders`) in USD. |

### 4.2 Layer 2 — Causal Walk-Forward Eligibility

| Flag | Default | Description |
| :--- | :--- | :--- |
| `--layer2-mode` | `causal` | `causal` (zero-hindsight expanding-window baseline gating), `prescreen` (full-history screen + causal), or `off`. |
| `--l2-min-pf` | `1.00` | Minimum exponentially decayed ($\gamma = 0.90$) baseline Profit Factor to stay Active. |
| `--directional-layer2` | `False` | Track Layer 2 baseline PF separately for `LONG` vs. `SHORT` trades. |
| `--no-cold-start` | Cold start enabled | Block entries when a symbol has `< 4` resolved baseline trades. |

### 4.3 Orthogonal Alpha Sleeves #2 & #3 and Idle-Cash T-Bill Sweep

| Flag | Default | Description |
| :--- | :--- | :--- |
| `--enable-momentum-sleeve` / `--no-momentum-sleeve` | `True` | Enable/disable Sleeve #2 (Cross-Sectional `6-1-sharpe` Momentum) sharing portfolio capital and all risk limits. |
| `--mom-mode` | `6-1-sharpe` | Ranking formula: `6-1-sharpe` (risk-adjusted 6m-skip-1m return), `12-1-raw`, or `52w-high`. |
| `--mom-alloc` | `0.35` | Maximum notional allocation to the momentum sleeve as a fraction of MTM equity (`35%`). |
| `--mom-top-k` | `10` | Maximum concurrent top-ranked momentum positions. |
| `--mom-rebalance-days` | `21` | Rebalance and time-stop cadence in trading days (`21` = monthly). |
| `--enable-mr-sleeve` / `--no-mr-sleeve` | `True` | Enable/disable Sleeve #3 (Non-Overlapping Monthly Residual Mean Reversion / Market-Dip / Low-Vol Quality). |
| `--mr-mode` | `resid` | Sleeve #3 mode: `resid` (monthly 5-day residual pullback bounce), `mkt-dip` (`5d <= -2%` market-dip reversal), or `low-vol` (42-day defensive quality). |
| `--mr-alloc` / `--mr-top-k` | `0.25` / `5` | Maximum notional allocation (`25%`) and concurrent slots (`5`) for Sleeve #3. |
| `--mr-lookback` / `--mr-hold-days` / `--mr-z-min` | `5` / `5` / `2.0` | Pullback lookback, max hold / time-stop (trading days), and minimum oversold excess-return z-score. |
| `--cash-yield-mode` / `--cash-yield-rate` | `tbill` / `0.04` | Idle-cash Treasury sweep (`SGOV`/`BIL` proxy) on positive uninvested cash: `tbill` (historical annual US 3M T-bill net yield), `fixed`, or `off`. Also reports true Excess Sharpe vs. 3M T-bill. |

### 4.4 Signal Quality, Horizon & Barrier Pricing

| Flag | Default | Description |
| :--- | :--- | :--- |
| `--barrier-mode` | `m7` | `m7` (`M7_PARAMETRIC`: physical `base_σ * sqrt(W)` + expected return + `exp(μ·W)`) or `legacy` (`x_min`/`x_max`). |
| `--vol-blend-alpha` | `1.0` | M7 scale blend $\alpha \in [0, 1]$ between swing range and parametric `base_σ * sqrt(W)` (`1.0` = pure parametric). |
| `--m7-k-tp` | `1.0` | Take-profit volatility multiplier added to expected move in `m7` mode. |
| `--no-drift-barriers` | Drift enabled | Disable GBM `exp(μ·W)` drift adjustment on TP/SL barriers. |
| `--require-filter` | `any` | Comma-separated filter name(s) required to confirm PDE entry (`any` = all-filter signed consensus `sign(sum(all signals))`). |
| `--min-abs-sum` | `3` | Minimum `|sum(signal)|` across the 3 generators (`3` = unanimous consensus). |
| `--min-filter-votes` | `5` | Minimum `|sum(all filter signals)|` net signed consensus votes across all transform filters. |
| `--min-window-size` | `20` | Minimum signal horizon `W` in bars (`20` = 1 trading month; `0` disables). |
| `--min-horizon-vol` | `0.10` | Minimum physical horizon volatility scale `base_σ * sqrt(W)` (`0.10` = `10%`; `0` disables). |
| `--min-r2` | `0.50` | Minimum mean QR coherence $R^2$ in `continuous` mode. |
| `--max-coeff-drift` | `6.0` | Maximum structural-break operator coefficient drift. |
| `--min-pred-z` | `-0.50` | Minimum direction-aligned forward Fourier synthesis z-score. |
| `--no-require-binary-confirm` | Confirm required | Allow continuous-mode trades with zero strict binary confirmations. |
| `--reason-mode` | `all` | Filter by signal reason: `all`, `reversal-only`, or `continuation-only`. |
| `--min-price` | `10.0` | Layer 1 causal minimum decision close price in USD. |
| `--max-stock-vol` | `0.60` | Maximum causal 20-day annualized single-stock volatility (`60%`; `0` disables). |

### 4.5 Layer 3 & Layer 4 — Admission, Heat & Sizing

| Flag | Default | Description |
| :--- | :--- | :--- |
| `--max-concurrent` | `25` | Maximum concurrent open positions across the portfolio. |
| `--max-daily-entries` | `4` | Maximum new PDE admissions per trading day (`0` disables). |
| `--max-portfolio-heat` | `0.25` | Maximum aggregate open stop-loss risk as a fraction of MTM equity (`25%`; `0` disables). |
| `--leverage-cap` | `1.5` | Maximum gross portfolio notional / MTM equity (`1.5x`). |
| `--max-position-pct` | `0.10` | Maximum notional fraction per trade (`10%`). |
| `--risk-pct` | `0.02` | Base stop-loss risk fraction of equity per trade (`2.0%`). |
| `--target-vol` | `0.12` | Annualized portfolio volatility target (`12%`). |
| `--vol-m-eff` | `8.0` | Effective independent positions $M_{\text{eff}}$ in vol-parity sizing. |
| `--no-vol-target` | Vol target enabled | Disable the volatility-parity sizing ceiling. |
| `--mnig4f-mode` | `tilt` | 4-Factor Cross-Sectional 4D MNIG engine (`r_idio, r_sec, r_mkt, Δln σ_mkt`) on PDE sleeve: `tilt` (default, conviction risk sizing), `tilt-rescue` (tilt + idiosyncratic-leader LONG rescue), `gate` (strict regime veto), or `off`. |
| `--mnig4f-window` | `60` | Causal trailing lookback bars for Bessel-free 4D MNIG EM fit. |
| `--mnig4f-high-mult` / `--mnig4f-low-mult` | `1.25` / `0.75` | Risk-sizing multipliers on high-conviction (`LONG` with `mkt_drift < 0` or `SHORT` with `w_shock >= 1.25`) vs. complement/rescued setups. |

### 4.6 Layer 5 & Layer 6 — Exposure, Sector, Correlation, Regime, Drawdown & Costs

| Flag | Default | Description |
| :--- | :--- | :--- |
| `--short-regime` | `bear-sma200` | Macro gate for `SHORT` entries (trades always follow signal direction in both directions): `bear-sma200` (`Mkt < SMA200`), `bear-sma50`, or `all`. |
| `--long-rev-bear-gate` | `sma200-neg20` | Falling-knife veto for `LONG REVERSAL`: `sma200-neg20`, `sma200`, or `off`. |
| `--max-net-exposure` | `0.0` | Maximum `|GrossLong - GrossShort| / equity` (`0.0` disables; e.g., `0.50` caps directional skew). |
| `--sector-csv` | `None` | Path to `symbol,sector` CSV (e.g. `results/sectors.csv`) enabling GICS sector caps. |
| `--max-sector-gross` | `0.25` | Maximum gross notional per GICS sector (recommended `0.30` with `results/sectors.csv`). |
| `--max-sector-net` | `0.15` | Maximum net notional per GICS sector (recommended `0.25` with `results/sectors.csv`). |
| `--corr-window` / `--corr-threshold` / `--max-corr-cluster` | `60` / `0.65` / `4` | Reject entries when `>= 4` open positions have signed 60-day return correlation `>= 0.65`. Disable via `--no-corr-throttle`. |
| `--enable-regime-overlay` / `--no-regime-overlay` | `False` | Optional macro volatility sizing throttle (off by default — A/B tests showed vol throttling hurts dislocation alpha). |
| `--dd-tier1` / `--dd-tier2` / `--no-dd-breaker` | `8.0` / `12.0` / Enabled | MTM drawdown circuit breaker: Tier 1 (`8%`) halves risk & caps concurrent slots at `12`; Tier 2 (`12%`) cuts risk to `0.25x` & requires PDE/High-Conviction until MTM equity reclaims its 20-day EMA. |
| `--reentry-cooldown` | `5` | Trading-day cooldown after a stop-out in the same symbol & direction (`0` disables). |
| `--no-reversal-kinematics` | Enabled | Disable Stage 1 `REVERSAL` inflection gate and Stage 2 kinematic SL cushion. |
| `--timeout` | `None` | Optional time stop: `w`, `2w`, `3w`, or `4w`. |
| `--compound` / `--no-compound` | `True` | Compound position sizing on live MTM equity vs. fixed initial capital. |
| `--apply-fees` / `--no-fees` / `--slippage-bps` | `True` / `5.0` | Subtract Alpaca regulatory/clearing fees + per-leg execution slippage (`5 bps` default). |

### 4.7 Output & Production Tool Flags

| Flag | Default | Description |
| :--- | :--- | :--- |
| `--output-csv` | `results/portfolio-backtest.csv` | Single-row summary performance CSV. |
| `--output-trades` | `results/portfolio-trades.csv` | Detailed trade-by-trade execution log (includes `sleeve`, entry/exit dates, barriers, fees, P&L). |
| `--output-equity` | `None` | Optional daily MTM equity curve CSV (`Date`, `MTM Equity ($)`, `Open Positions`, `Gross/Net Exposure (%)`, `Heat (%)`, `Drawdown (%)`). |
| `--stress-test` / `--stress-csv` | `False` / `results/portfolio-stress-test.csv` | Run the 16-scenario walk-forward, slippage, and plateau validation suite. |
| `--emit-today-orders` / `--orders-csv` | `False` / `results/today-orders.csv` | Emit ranked RTH bracket orders for `--as-of-date` (default: latest bar in universe). |
| `--as-of-date` | Latest bar | Decision close date (`YYYY-MM-DD`) for `--emit-today-orders`. |
| `--positions-csv` | `None` | Live open positions CSV (from `toolchain/fetch-positions.py`) for heat/sector/correlation accounting. |
| `--peak-equity` | `--capital` | Live account high-water mark ($) for the drawdown circuit breaker in `--emit-today-orders`. |

---

## 5. Daily Production Runbook (RTH Bracket Execution)

When running daily between market sessions (using clean daily RTH close bars):

1. **Refresh Quotes & Signals:** Append the latest daily split-adjusted RTH bars with `alpaca-quotes.py`, load into SQL Server, and run `bin/tuxedocat` to update `results/ensemble/`.
2. **Fetch Live Positions:** Snapshot current Alpaca positions via `toolchain/fetch-positions.py` into `results/open-positions.csv`.
3. **Emit Ranked Daily Orders (with `--refresh-cache`):**
   ```bash
   pydevs/bin/python3 toolchain/portfolio-backtest.py \
     --refresh-cache \
     --emit-today-orders \
     --capital <LIVE_ACCOUNT_EQUITY> \
     --peak-equity <ACCOUNT_HIGH_WATER_MARK> \
     --positions-csv results/open-positions.csv \
     --sector-csv results/sectors.csv \
     --max-sector-gross 0.30 \
     --max-sector-net 0.25 \
     --orders-csv results/today-orders.csv
   ```
   *(Add `--enable-momentum-sleeve` if operating the Dual-Sleeve book.)*
4. **Execute Core-Session RTH Limit Brackets (`9:31 AM ET`, `extended_hours=False`):**
   Each row in `results/today-orders.csv` specifies `Sleeve`, `Symbol`, `Side`, `Qty`, `LimitCollar ($)` (`±0.50%` collar around `RefClose`), `TP ($)`, `SL ($)`, `Risk ($)`, `Sector`, and `OpenGuard` (`SL < Open < TP`). Abort any order whose regular-session opening print violates `OpenGuard` (overnight gap past stop or target).
