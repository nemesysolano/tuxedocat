#!/usr/bin/env python3
"""
ALPACA DAILY ENSEMBLE INSTITUTIONAL PORTFOLIO BACKTESTER (CAUSAL)

Shared-capital portfolio simulator implementing Layers 2-6 of documents/PortfolioContruction.md
on top of the Hyperbolic-Only 4 signal engine:
  - Layer 2: Strictly causal walk-forward baseline eligibility (decayed PF, Empirical Bayes E(R),
             whipsaw rate, Cold-Start PDE confirmation, Active/High-Conviction/Probation tiers)
             with baseline transactions strictly excluded from portfolio execution.
  - Layer 3: Cross-sectional Composite Conviction Score S_i(t), filter-family priors,
             daily admission cap (K_max), concurrent position cap (M_max), and concurrent
             stop-risk portfolio heat ceiling.
  - Layer 4: Dual Volatility-Parity (sigma_target = 12%, M_eff = 15) + Stop-Risk + Notional
             position sizing scaled by macro regime volatility.
  - Layer 5: Dynamic net-exposure band, optional GICS sector gross/net caps, strictly causal
             60-day pairwise return correlation cluster throttling, macro volatility & SMA_200
             bear-tape REVERSAL gate, and 8% / 12% MTM drawdown circuit breaker.
  - Layer 6: Open-inside-channel / gap-past-stop guard, stop-out re-entry cooldown, full Alpaca
             brokerage fees + slippage, and daily mark-to-market institutional reporting (CAGR,
             Sharpe, Sortino, Calmar, Max DD, Beta, Annualized Fee Drag, Calendar-Year Table).
"""

import argparse
import csv
import datetime
import math
import os
import pickle
import sys
from collections import Counter, defaultdict
from multiprocessing import Pool, cpu_count
from pathlib import Path

import numpy as np
import pandas as pd

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(SCRIPT_DIR))

from ensemble import (
    INITIAL_CAPITAL,
    RISK_PCT,
    MAX_LEVERAGE,
    MIN_RECORDS,
    MIN_RR_RATIO,
    MIN_TP_PCT,
    SLIPPAGE_BPS,
    GENERATOR_NAMES,
    FILTER_NAMES,
    PLAY_BASELINE_FILTER,
    PLAY_HYPERBOLIC_GENERAL_FILTER,
    PLAY_HYPERBOLIC_PRIME_RATIO_FILTER,
    PLAY_HYPERBOLIC_PDE_MATRIX_PRODUCT_FILTER,
    PLAY_HYPERBOLIC_PDE_PRIME_RATIO_FILTER,
    PLAY_HYPERBOLIC_QUATERNION_GENERAL_FILTER,
    PLAY_HYPERBOLIC_QUATERNION_MATRIX_PRODUCT_FILTER,
    PLAY_HYPERBOLIC_QUATERNION_PRIME_RATIO_FILTER,
    PLAY_HYPERBOLIC_QUATERNION_PDE_MATRIX_PRODUCT_FILTER,
    PLAY_HYPERBOLIC_QUATERNION_PDE_PRIME_RATIO_FILTER,
    LAYER2_DECAY_GAMMA,
    LAYER2_BAYES_PRIOR_N0,
    LAYER2_BAYES_PRIOR_MU0,
    LAYER2_MIN_RESOLVED,
    LAYER2_MIN_PF,
    LAYER2_HIGH_CONV_PF,
    LAYER2_MAX_WHIPSAW_PCT,
    LAYER2_COLD_START_RISK,
    LAYER2_HIGH_CONV_RISK,
    PDE_CONFIRM_FILTERS,
    REVERSAL_MAX_TURNAROUND_RATIO,
    REVERSAL_MAX_OVERSHOOT_SL_RATIO,
    REVERSAL_SL_CUSHION_FRAC,
    CONTINUOUS_TAIL_RISK_SL_SCALE,
    CONTINUOUS_HIGH_FREQ_NU,
    DEFAULT_BARRIER_MODE,
    DEFAULT_VOL_BLEND_ALPHA,
    DEFAULT_M7_K_TP,
    DEFAULT_M7_MIN_RR,
    SPLIT_WINDOW_MAX_RATIO,
    compute_weighted_velocity_series,
    compute_causal_base_sigma_series,
    compute_base_sigma_at_bar,
    is_split_discontinuity,
    compute_trailing_split_mask,
    has_trailing_split_discontinuity,
    compute_optimal_leverage,
    compute_alpaca_fees_and_costs,
    compute_barriers,
    score_signal_candidate,
)

# ==============================================================================
# PORTFOLIO CONSTRUCTION DEFAULTS (PortfolioContruction.md Layers 2-6)
# ==============================================================================

DEFAULT_MAX_POSITION_PCT = 0.10       # Layer 4: Max 10% notional per trade (A/B optimal w/ H-PDE-PRT)
DEFAULT_RISK_PCT = 0.02               # Layer 4: Base 2.0% stop-risk per trade (A/B optimal w/ H-PDE-PRT)
DEFAULT_MAX_CONCURRENT = 25           # Layer 3: Max concurrent open positions
DEFAULT_MAX_DAILY_ENTRIES = 4         # Layer 3: Max new admissions per trading day
DEFAULT_MAX_PORTFOLIO_HEAT = 0.25     # Layer 3: Max aggregate open stop-risk heat (25% of equity)
DEFAULT_LEVERAGE_CAP = 1.5            # Layer 3: Max gross portfolio notional / equity (1.5x)
DEFAULT_MIN_ABS_SUM = 3               # Layer 3: Unanimous 3-generator ensemble consensus (pass 1 or 2 to relax)
DEFAULT_MIN_FILTER_VOTES = 5          # Layer 3: Minimum |sum(all filter signals)| net signed consensus votes across all filters
DEFAULT_MIN_WINDOW_SIZE = 20          # Layer 3: Minimum signal horizon W in bars (20 = 1 trading month; 0 disables)
DEFAULT_MIN_HORIZON_VOL = 0.10        # Layer 3: Minimum physical horizon vol scale base_sigma * sqrt(W) (0.10 = 10%; 0 disables)
DEFAULT_L2_MIN_PF = 1.00              # Layer 2: Minimum exponentially decayed baseline Profit Factor (A/B optimal: 1.00)
DEFAULT_ENABLE_MOMENTUM_SLEEVE = True   # Orthogonal Sleeve #2: Cross-sectional risk-adjusted momentum (default ON)
DEFAULT_MOM_ALLOC = 0.35              # Orthogonal Sleeve #2: Max notional allocation fraction of equity (35%)
DEFAULT_MOM_TOP_K = 10                # Orthogonal Sleeve #2: Max concurrent top-ranked momentum names
DEFAULT_MOM_REBALANCE_DAYS = 21       # Orthogonal Sleeve #2: Rebalance & time-stop cadence in trading days (monthly)
DEFAULT_MOM_MODE = "6-1-sharpe"       # Orthogonal Sleeve #2: '6-1-sharpe' (positive IS & OOS), '12-1-raw', or '52w-high'
DEFAULT_ENABLE_MR_SLEEVE = True       # Orthogonal Sleeve #3: Non-overlapping Monthly Residual Mean Reversion (default ON)
DEFAULT_MR_MODE = "resid"             # Orthogonal Sleeve #3 mode: 'resid' (monthly 5d residual MR), 'mkt-dip' (5d<-2% dip), or 'low-vol' (42d)
DEFAULT_MR_ALLOC = 0.25               # Orthogonal Sleeve #3: Max notional allocation fraction of equity (25%)
DEFAULT_MR_TOP_K = 5                  # Orthogonal Sleeve #3: Max concurrent Sleeve #3 positions
DEFAULT_MR_LOOKBACK = 5               # Orthogonal Sleeve #3: Pullback lookback window in trading days ('resid'/'mkt-dip')
DEFAULT_MR_HOLD_DAYS = 5              # Orthogonal Sleeve #3: Max holding horizon / time-stop in trading days (5d for 'resid')
DEFAULT_MR_Z_MIN = 2.0                # Orthogonal Sleeve #3: Minimum oversold z-score threshold ('resid'/'mkt-dip')
DEFAULT_MR_MKT_DIP = -0.02            # Orthogonal Sleeve #3: Market 5d drawdown threshold for 'mkt-dip' (-2.0%)
DEFAULT_MR_MAX_VOL = 0.25             # Orthogonal Sleeve #3: Max 20d annualized vol cap for 'low-vol' defensive quality (25%)
DEFAULT_CASH_YIELD_MODE = "tbill"     # Idle-cash Treasury sweep: 'tbill' (historical 3M T-bill net yield), 'fixed', or 'off'
DEFAULT_CASH_YIELD_RATE = 0.04        # Annualized cash yield used only when --cash-yield-mode fixed (4.0%)
DEFAULT_MNIG4F_MODE = "tilt"          # Layer 3/4 4-Factor 4D MNIG engine: 'tilt' (default), 'tilt-rescue', 'gate', or 'off'
DEFAULT_MNIG4F_WINDOW = 60            # Causal trailing bars for Bessel-free 4D MNIG EM fit
DEFAULT_MNIG4F_HIGH_MULT = 1.25       # Risk multiplier on high-conviction 4-factor regime setups
DEFAULT_MNIG4F_LOW_MULT = 0.75        # Risk multiplier on non-high-conviction (or rescued) setups
DEFAULT_ACH_OSC_MODE = "gate"         # Layer 3 4-Oscillator Signed ACH(q') engine: 'gate' (default), 'gate-rsi', 'tilt', or 'off'
DEFAULT_ACH_OSC_WINDOW = 60           # Causal trailing bars for 4-oscillator Signed ACH(q') fit
DEFAULT_ACH_OSC_VOL_MAX = 0.65        # Max ACH spherical vol-expansion probability P(q'_vol <= q'_{t,vol}) allowed in 'gate'/'gate-rsi'
DEFAULT_ACH_OSC_RSI_MAX = 0.60        # Max ACH RSI-reversal probability allowed in 'gate-rsi' mode

# Tsay Ch. 11 Strictly Causal State-Space / Kalman Filter Defaults
DEFAULT_ENABLE_KALMAN_SV = True            # Ch. 11.3: Harvey-Ruiz-Shephard QML Stochastic Volatility Kalman Filter (R = pi^2/8)
DEFAULT_KALMAN_SV_Q = 0.040                # Ch. 11.3: Log-vol random-walk process variance Q (wide plateau 0.025..0.060)
DEFAULT_ENABLE_KALMAN_TVP_BETA_MR = True   # Ch. 11.4: Time-Varying Beta (TVP-beta) residual for Sleeve #3 MEAN_REV
DEFAULT_KALMAN_BETA_Q = 3e-4               # Ch. 11.4: Beta random-walk process variance q_beta (wide plateau 3e-5..1e-3)
DEFAULT_KALMAN_BETA_KAPPA = 0.002          # Ch. 11.4: Gentle prior mean-reversion of beta toward 1.0
DEFAULT_ENABLE_KALMAN_LLT_BEAR = True      # Ch. 11.2.2: Local Linear Trend (LLT) hybrid bear regime (SMA200 OR nu_m < 0)
DEFAULT_KALMAN_LLT_Q_SLOPE = 5e-6          # Ch. 11.2.2: LLT slope process variance q_slope (wide plateau 2e-6..1e-5)

_KALMAN_HRS_R_OBS = (math.pi * math.pi) / 8.0   # Exact Var(ln|Z|) for Z ~ N(0,1)
_KALMAN_HRS_E_LN_ABS_Z = -0.6351814227307392    # Exact E[ln|Z|] = -(gamma + ln 2) / 2

# Monte Carlo Robustness Defaults (Stationary Block Bootstrap + PSR / DSR + Trade Reshuffle)
DEFAULT_ENABLE_MONTE_CARLO = True
DEFAULT_MC_SAMPLES = 2000
DEFAULT_MC_BLOCK_LEN = 20
DEFAULT_MC_TRIALS = 101
DEFAULT_MC_TRIAL_SR_STD = 0.095                 # Annualized cross-trial Sharpe dispersion for DSR deflation

# Historical annualized US 3-Month T-Bill yield (SGOV/BIL proxy, net of ~10 bps ETF expense ratio)
HISTORICAL_TBILL_NET_YIELD = {
    2016: 0.0025,
    2017: 0.0085,
    2018: 0.0185,
    2019: 0.0200,
    2020: 0.0030,
    2021: 0.0002,
    2022: 0.0195,
    2023: 0.0500,
    2024: 0.0505,
    2025: 0.0420,
    2026: 0.0375,
}


def get_annual_cash_yield(date_str: str, cash_yield_mode: str = DEFAULT_CASH_YIELD_MODE,
                          cash_yield_rate: float = DEFAULT_CASH_YIELD_RATE) -> float:
    """Return annualized risk-free carry rate for idle uninvested cash."""
    if cash_yield_mode == "off":
        return 0.0
    if cash_yield_mode == "fixed":
        return max(0.0, float(cash_yield_rate))
    try:
        yr = int(str(date_str)[:4])
    except (ValueError, TypeError):
        yr = 2026
    return float(HISTORICAL_TBILL_NET_YIELD.get(yr, 0.035))
DEFAULT_TARGET_VOL = 0.12             # Layer 4: 12% annualized portfolio vol target
DEFAULT_VOL_M_EFF = 8.0               # Layer 4: Target effective independent positions (A/B optimal)
DEFAULT_VOL_FLOOR = 0.08              # Layer 4: Annualized single-stock vol floor (8%)
DEFAULT_MAX_NET_EXPOSURE = 0.0        # Layer 5: 0 disables net cap (default for long-only; pass 0.50 for both)
DEFAULT_MAX_SECTOR_GROSS = 0.25       # Layer 5: <= 25% gross notional per sector
DEFAULT_MAX_SECTOR_NET = 0.15         # Layer 5: <= 15% net notional per sector
DEFAULT_CORR_WINDOW = 60              # Layer 5: Trailing 60-day causal correlation window
DEFAULT_CORR_THRESHOLD = 0.65         # Layer 5: Same-direction correlation cluster threshold
DEFAULT_MAX_CORR_CLUSTER = 4          # Layer 5: Max open positions correlated >= threshold
DEFAULT_ENABLE_REGIME_OVERLAY = False # Layer 5: Off by default (A/B proved vol throttling hurts dislocation alpha)
DEFAULT_SHORT_REGIME = "bear-sma200"  # Layer 5: Allow SHORT entries only in true macro bear tapes (Mkt < SMA200)
DEFAULT_LONG_REV_BEAR_GATE = "sma200-neg20"  # Layer 5: Veto LONG REVERSAL falling knives when Mkt < SMA200 & ret20 < 0
DEFAULT_MAX_STOCK_VOL = 0.60          # Layer 1/4: Cap annualized single-stock trailing 20d vol at 60% (0 disables)
DEFAULT_REQUIRE_FILTER = "any"        # Layer 3: Use all-filter signed consensus sign(sum(all signals)) by default (or pass filter name(s))
DEFAULT_DD_TIER1_PCT = 8.0            # Layer 5: DD >= 8% halves risk & caps concurrent to 12
DEFAULT_DD_TIER2_PCT = 12.0           # Layer 5: DD >= 12% throttles risk to 0.25x & requires PDE/High-Conviction
DEFAULT_REENTRY_COOLDOWN = 5          # Layer 6: 5-day cooldown after SL in same direction

DEFAULT_MIN_R2 = 0.50                 # Minimum mean QR coherence R^2 in continuous transform mode
DEFAULT_MAX_COEFF_DRIFT = 6.0         # Maximum structural-break coefficient drift
DEFAULT_MIN_PRED_Z = -0.50            # Veto trades when forward Fourier synthesis opposes direction
DEFAULT_MIN_PRICE = 10.0              # Layer 1: Causal minimum decision close price ($)
DEFAULT_ENABLE_VOLUME_GATE = True     # Layer 3: Combined Volume Gate (LMSW_20 > 0 || VW_DIV_20 > 0)
DEFAULT_VOLUME_GATE_WINDOW = 20       # Layer 3: Tactical volume-return covariance window L (days)
DEFAULT_VOLUME_GATE_BASELINE = 60     # Layer 3: Causal log-volume baseline window B (days) for LMSW

TRANSFORM_FILTER_NAMES = (
    # "gaussian-general",
    PLAY_HYPERBOLIC_GENERAL_FILTER,
    # "gaussian-matrix-product",
    # "hyperbolic-matrix-product",
    # "gaussian-prime-ratio",
    PLAY_HYPERBOLIC_PRIME_RATIO_FILTER,
    # "gaussian-pde-matrix-product",
    PLAY_HYPERBOLIC_PDE_MATRIX_PRODUCT_FILTER,
    # "gaussian-pde-prime-ratio",
    PLAY_HYPERBOLIC_PDE_PRIME_RATIO_FILTER,
    # "gaussian-quaternion-general",
    # PLAY_HYPERBOLIC_QUATERNION_GENERAL_FILTER,
    # "gaussian-quaternion-matrix-product",
    # "hyperbolic-quaternion-matrix-product",
    # "gaussian-quaternion-prime-ratio",
    # PLAY_HYPERBOLIC_QUATERNION_PRIME_RATIO_FILTER,
    # "gaussian-quaternion-pde-matrix-product",
    PLAY_HYPERBOLIC_QUATERNION_PDE_MATRIX_PRODUCT_FILTER,
    # "gaussian-quaternion-pde-prime-ratio",
    # PLAY_HYPERBOLIC_QUATERNION_PDE_PRIME_RATIO_FILTER,
)

TRANSFORM_FAMILY_PAIRS = ()

FILTER_FAMILY_WEIGHTS = {
    PLAY_HYPERBOLIC_PDE_PRIME_RATIO_FILTER: 1.25,
    PLAY_HYPERBOLIC_QUATERNION_PDE_PRIME_RATIO_FILTER: 1.25,
    PLAY_HYPERBOLIC_PDE_MATRIX_PRODUCT_FILTER: 1.20,
    PLAY_HYPERBOLIC_QUATERNION_PDE_MATRIX_PRODUCT_FILTER: 1.20,
    PLAY_HYPERBOLIC_PRIME_RATIO_FILTER: 1.05,
    PLAY_HYPERBOLIC_QUATERNION_PRIME_RATIO_FILTER: 1.05,
    PLAY_HYPERBOLIC_QUATERNION_MATRIX_PRODUCT_FILTER: 1.00,
    PLAY_HYPERBOLIC_QUATERNION_GENERAL_FILTER: 0.95,
    PLAY_HYPERBOLIC_GENERAL_FILTER: 0.90,
}

FILTER_SET_A = (PLAY_HYPERBOLIC_GENERAL_FILTER,)
FILTER_SET_B = ("gaussian-general",)

CACHE_SCHEMA_VERSION = "v3_l2_l5_vol"


def compute_volume_gate_series(
    closes: np.ndarray,
    volumes: np.ndarray,
    window: int = DEFAULT_VOLUME_GATE_WINDOW,
    baseline_window: int = DEFAULT_VOLUME_GATE_BASELINE,
) -> tuple:
    """
    Strictly-causal O(N) combined Volume Gate (see documents/VolumeGate.md):
      1. LMSW_L(t): Llorente-Michaely-Saar-Wang (2002) normalized sum(r_k * (ln V_k - mean_B(ln V))).
      2. VW_DIV_L(t): Ane-Geman (2000) Volume-Clock Drift Divergence (mu_V - mean_L(r)) / sigma_L.
    Returns (lmsw, vw_div) float64 arrays of length N. Bars without valid volume return NaN (fail-open).
    """
    c = np.asarray(closes, dtype=np.float64)
    n = len(c)
    nan_arr = np.full(n, np.nan, dtype=np.float64)
    if volumes is None or len(volumes) != n or n < max(window, 15):
        return nan_arr, nan_arr.copy()
    v = np.asarray(volumes, dtype=np.float64)
    if not np.any(v > 0.0):
        return nan_arr, nan_arr.copy()

    w = max(int(window), 2)
    b = max(int(baseline_window), w)

    def _rsum(arr: np.ndarray, win: int) -> np.ndarray:
        cs = np.concatenate(([0.0], np.cumsum(arr)))
        idx = np.arange(len(arr))
        lo = np.maximum(0, idx - win + 1)
        return cs[idx + 1] - cs[lo]

    ret = np.zeros(n, dtype=np.float64)
    ret[1:] = np.log(np.maximum(c[1:], 1e-9) / np.maximum(c[:-1], 1e-9))

    v_pos = np.where(np.isfinite(v) & (v > 0.0), v, 0.0)
    is_pos = (v_pos > 0.0).astype(np.float64)
    log_v = np.where(v_pos > 0.0, np.log(np.maximum(v_pos, 1.0)), 0.0)

    r_w = _rsum(ret, w)
    r_sq_w = _rsum(ret * ret, w)
    vol_w = np.sqrt(np.maximum(r_sq_w / float(w) - (r_w / float(w)) ** 2, 1e-10))

    sum_v_w = _rsum(v_pos, w)
    sum_vr_w = _rsum(v_pos * ret, w)
    vw_mean_w = np.divide(sum_vr_w, sum_v_w, out=np.zeros(n, dtype=np.float64), where=sum_v_w > 0.0)
    vw_div = (vw_mean_w - (r_w / float(w))) / np.maximum(vol_w, 1e-5)

    lv_cnt = _rsum(is_pos, b)
    lv_mean_b = np.divide(_rsum(log_v, b), lv_cnt, out=np.zeros(n, dtype=np.float64), where=lv_cnt > 10.0)
    abn_lv = np.where((v_pos > 0.0) & (lv_cnt > 10.0), log_v - lv_mean_b, 0.0)
    lmsw = _rsum(ret * abn_lv, w) / np.maximum(vol_w * math.sqrt(float(w)), 1e-5)

    valid = (sum_v_w > 0.0) & (lv_cnt > 10.0)
    lmsw_out = np.where(valid, lmsw, np.nan)
    vw_div_out = np.where(valid, vw_div, np.nan)
    return lmsw_out, vw_div_out


# ==============================================================================
# LAYER 2 — CAUSAL WALK-FORWARD BASELINE ELIGIBILITY HELPERS
# ==============================================================================


def compute_layer2_state_by_date(
    events,
    up_to_date: str = None,
    direction_filter: int = None,
    allow_cold_start: bool = True,
    min_pf: float = DEFAULT_L2_MIN_PF,
) -> dict:
    """
    Compute Layer 2 causal walk-forward eligibility metrics strictly prior to/on up_to_date.
    Each event tuple is (exit_date_str, check_end_date_str, r_mult, hit_sl, is_whipsaw[, direction]).
    When direction_filter in {1, -1} is provided and events contain direction (6-tuples),
    evaluates eligibility strictly over baseline trades in that same direction.
    """
    if direction_filter in (1, -1):
        ev_src = [ev for ev in events if (len(ev) < 6 or ev[5] == direction_filter)]
    else:
        ev_src = events

    if up_to_date is None:
        r_vals = [float(ev[2]) for ev in ev_src]
        sl_events = [ev for ev in ev_src if ev[3]]
    else:
        r_vals = [float(ev[2]) for ev in ev_src if ev[0] <= up_to_date]
        sl_events = [ev for ev in ev_src if ev[3] and ev[1] <= up_to_date]

    n_trades = len(r_vals)
    sl_total = len(sl_events)
    sl_whipsaw = sum(1 for ev in sl_events if ev[4])
    whipsaw_pct = (sl_whipsaw / sl_total) * 100.0 if sl_total > 0 else 0.0

    pos_w = 0.0
    neg_w = 0.0
    for idx_r, r_val in enumerate(r_vals):
        w = LAYER2_DECAY_GAMMA ** (n_trades - 1 - idx_r)
        if r_val > 0.0:
            pos_w += w * r_val
        elif r_val < 0.0:
            neg_w += w * (-r_val)
    pf = (pos_w / (neg_w + 1e-9)) if pos_w > 0.0 else 0.0
    e_bayes = (sum(r_vals) + LAYER2_BAYES_PRIOR_N0 * LAYER2_BAYES_PRIOR_MU0) / (
        n_trades + LAYER2_BAYES_PRIOR_N0
    )

    if n_trades < LAYER2_MIN_RESOLVED:
        if allow_cold_start:
            eligible = True
            tier = "COLD_START"
            require_pde = True
            risk_mult = LAYER2_COLD_START_RISK
        else:
            eligible = False
            tier = "COLD_START_BLOCKED"
            require_pde = True
            risk_mult = 0.0
    elif (
        pf >= min_pf
        and e_bayes > 0.0
        and whipsaw_pct < LAYER2_MAX_WHIPSAW_PCT
    ):
        eligible = True
        tier = "HIGH_CONVICTION" if pf >= LAYER2_HIGH_CONV_PF else "ACTIVE"
        require_pde = False
        risk_mult = LAYER2_HIGH_CONV_RISK if pf >= LAYER2_HIGH_CONV_PF else 1.0
    else:
        eligible = False
        tier = "PROBATION"
        require_pde = False
        risk_mult = 0.0

    return {
        "eligible": eligible,
        "tier": tier,
        "require_pde": require_pde,
        "risk_mult": risk_mult,
        "n_trades": n_trades,
        "pf": pf,
        "e_bayes": e_bayes,
        "whipsaw_pct": whipsaw_pct,
    }


def simulate_baseline_events_from_arrays(
    timestamps: np.ndarray,
    opens: np.ndarray,
    highs: np.ndarray,
    lows: np.ndarray,
    closes: np.ndarray,
    baseline_by_bar: dict,
    drift_barriers: bool = True,
    min_price: float = DEFAULT_MIN_PRICE,
) -> list:
    """
    Simulate non-overlapping baseline trades across all baseline generator streams to build
    each symbol's chronological Layer 2 eligibility history:
      [(exit_date, check_end_date, r_mult, hit_sl, is_whipsaw), ...]
    Baseline transactions are NEVER traded in the portfolio; they feed Layer 2 state only.
    """
    n = len(timestamps)
    if n < MIN_RECORDS or not baseline_by_bar:
        return []

    capital = float(INITIAL_CAPITAL)
    active_until = -1
    events = []

    for t in sorted(baseline_by_bar.keys()):
        if t <= active_until or t + 1 >= n:
            continue
        if capital <= 0.0:
            break

        dec_price = float(closes[t])
        if not np.isfinite(dec_price) or dec_price <= 0.0 or dec_price < min_price:
            continue

        cands = baseline_by_bar[t]
        dir_counts = Counter(c[0] for c in cands)
        total_cands = max(len(cands), 1)
        best = None
        best_score = -1.0

        for direction, w, x_min_val, x_max_val, delta, mu, sigma, r_val in cands:
            tp_price, sl_price = compute_barriers(
                direction,
                dec_price,
                x_min_val,
                x_max_val,
                delta,
                mu=mu,
                window_size=w,
                apply_drift_shift=drift_barriers,
            )
            if tp_price is None or sl_price is None:
                continue
            tp_dist = direction * (tp_price - dec_price)
            sl_dist = direction * (dec_price - sl_price)
            if (
                sl_dist <= 0.0
                or tp_dist <= 0.0
                or (tp_dist / sl_dist) < MIN_RR_RATIO
                or (tp_dist / dec_price) < MIN_TP_PCT
            ):
                continue

            r_sq = r_val * r_val
            lev = compute_optimal_leverage(
                direction=direction,
                entry_price=dec_price,
                sl_price=sl_price,
                tp_price=tp_price,
                x_min=x_min_val,
                x_max=x_max_val,
                delta=delta,
                mu=mu,
                sigma=sigma,
                r_sq=r_sq,
                max_leverage=MAX_LEVERAGE,
            )
            shares = float(math.floor(min(
                (capital * RISK_PCT * lev) / sl_dist,
                (capital * 0.25 * lev) / dec_price,
            )))
            if shares < 1.0:
                continue

            unit_fee = compute_alpaca_fees_and_costs(1.0, dec_price, tp_price, direction)
            pos_fee = compute_alpaca_fees_and_costs(shares, dec_price, tp_price, direction)
            if delta < max(unit_fee["per_share_cost"], pos_fee["per_share_cost"]):
                continue

            sc = score_signal_candidate(
                direction=direction,
                entry_price=dec_price,
                tp_price=tp_price,
                sl_price=sl_price,
                x_min=x_min_val,
                x_max=x_max_val,
                delta=delta,
                mu=mu,
                sigma=sigma,
                r_sq=r_sq,
                window_size=w,
                consensus_ratio=dir_counts[direction] / total_cands,
                filter_agreement_ratio=1.0,
                selectivity=0.5,
            )
            if sc > best_score:
                best_score = sc
                best = (direction, w, tp_price, sl_price, shares)

        if best is None:
            continue

        direction, w, tp_price, sl_price, shares = best
        entry_price = float(opens[t + 1])
        if not np.isfinite(entry_price) or entry_price <= 0.0:
            continue
        if is_split_discontinuity(dec_price, entry_price, float(highs[t + 1]), float(lows[t + 1])):
            continue
        # Open-inside-channel / gap-past-stop guard
        if direction * (tp_price - entry_price) <= 0.0 or direction * (entry_price - sl_price) <= 0.0:
            continue

        exit_idx = n - 1
        exit_price = float(closes[n - 1])
        exit_reason = "TIMEOUT"

        for idx in range(t + 1, n):
            bo = float(opens[idx])
            bh = float(highs[idx])
            bl = float(lows[idx])
            bc = float(closes[idx])
            if idx > (t + 1) and is_split_discontinuity(float(closes[idx - 1]), bo, bh, bl):
                exit_idx = idx - 1
                exit_price = float(closes[idx - 1])
                exit_reason = "TIMEOUT"
                break
            if direction == 1:
                if bo <= sl_price:
                    exit_idx, exit_price, exit_reason = idx, bo, "SL"; break
                if bo >= tp_price:
                    exit_idx, exit_price, exit_reason = idx, bo, "TP"; break
                if bl <= sl_price:
                    exit_idx, exit_price, exit_reason = idx, sl_price, "SL"; break
                if bh >= tp_price:
                    exit_idx, exit_price, exit_reason = idx, tp_price, "TP"; break
            else:
                if bo >= sl_price:
                    exit_idx, exit_price, exit_reason = idx, bo, "SL"; break
                if bo <= tp_price:
                    exit_idx, exit_price, exit_reason = idx, bo, "TP"; break
                if bh >= sl_price:
                    exit_idx, exit_price, exit_reason = idx, sl_price, "SL"; break
                if bl <= tp_price:
                    exit_idx, exit_price, exit_reason = idx, tp_price, "TP"; break
            if idx == n - 1:
                exit_idx, exit_price, exit_reason = idx, bc, "TIMEOUT"; break

        fees = compute_alpaca_fees_and_costs(shares, entry_price, exit_price, direction)["total_cost"]
        net_pnl = shares * (exit_price - entry_price) * direction - fees
        risk_dollars = max(shares * abs(entry_price - sl_price), 1e-6)
        r_mult = net_pnl / risk_dollars

        hit_sl = (exit_reason == "SL")
        is_whipsaw = False
        check_end_idx = exit_idx
        if hit_sl:
            check_end_idx = min(max(t + int(w), exit_idx), n - 1)
            for k_w in range(exit_idx + 1, check_end_idx + 1):
                if (direction == 1 and highs[k_w] >= tp_price) or (direction == -1 and lows[k_w] <= tp_price):
                    is_whipsaw = True
                    break

        events.append((
            str(timestamps[exit_idx]),
            str(timestamps[check_end_idx]),
            float(r_mult),
            bool(hit_sl),
            bool(is_whipsaw),
            int(direction),
        ))
        capital += net_pnl
        active_until = exit_idx

    return events


def compute_causal_vol20_and_returns(closes: np.ndarray):
    """
    Strictly causal daily simple returns (split-clipped at +-25%) and trailing 20-day
    annualized realized volatility (using closes up to and including bar t).
    """
    n = len(closes)
    ret1 = np.zeros(n, dtype=np.float32)
    vol20 = np.full(n, 0.25, dtype=np.float32)
    if n < 2:
        return ret1, vol20

    prev = closes[:-1]
    curr = closes[1:]
    valid = (prev > 0.0) & (curr > 0.0) & np.isfinite(prev) & np.isfinite(curr)
    raw_r = np.zeros(n - 1, dtype=np.float64)
    raw_r[valid] = (curr[valid] - prev[valid]) / prev[valid]
    # Mask split jumps > 300% or drops > 75%
    ratio = np.ones(n - 1, dtype=np.float64)
    ratio[valid] = np.maximum(curr[valid] / prev[valid], prev[valid] / curr[valid])
    raw_r[ratio >= 4.0] = 0.0
    ret1[1:] = np.clip(raw_r, -0.25, 0.25).astype(np.float32)

    # Vectorized rolling 20-day std via cumsum
    r64 = ret1.astype(np.float64)
    cs = np.concatenate(([0.0], np.cumsum(r64)))
    cs2 = np.concatenate(([0.0], np.cumsum(r64 * r64)))
    win = 20
    if n > win:
        idx = np.arange(win, n)
        sum_r = cs[idx + 1] - cs[idx + 1 - win]
        sum_r2 = cs2[idx + 1] - cs2[idx + 1 - win]
        var = np.maximum((sum_r2 - (sum_r * sum_r) / win) / (win - 1), 1e-10)
        vol20[idx] = np.clip(np.sqrt(var) * math.sqrt(252.0), 0.05, 2.50).astype(np.float32)
    return ret1, vol20


# ==============================================================================
# DATA DISCOVERY & PARALLEL SYMBOL LOADING
# ==============================================================================


def fast_discover_symbol_files(
    input_dir: Path,
    filter_mode: str = "all",
    transform_mode: str = "continuous",
    include_baseline: bool = True,
) -> dict:
    """Fast directory scan using os.listdir to avoid per-file stat() overhead on external volumes."""
    symbol_map = defaultdict(list)
    if transform_mode == "continuous":
        active_filters = FILTER_NAMES  # baseline + active transform filters
    elif filter_mode == "all":
        active_filters = FILTER_NAMES if include_baseline else TRANSFORM_FILTER_NAMES
    elif filter_mode == "intersection":
        base_set = list(FILTER_SET_A) + list(FILTER_SET_B)
        if include_baseline:
            base_set.append(PLAY_BASELINE_FILTER)
        active_filters = tuple(dict.fromkeys(base_set))
    elif "+" in filter_mode or "," in filter_mode:
        sep = "+" if "+" in filter_mode else ","
        parts = [f.strip() for f in filter_mode.split(sep) if f.strip() in FILTER_NAMES]
        if include_baseline and PLAY_BASELINE_FILTER not in parts:
            parts.append(PLAY_BASELINE_FILTER)
        active_filters = tuple(parts)
    else:
        parts = [filter_mode] if filter_mode in FILTER_NAMES else list(TRANSFORM_FILTER_NAMES)
        if include_baseline and PLAY_BASELINE_FILTER not in parts:
            parts.append(PLAY_BASELINE_FILTER)
        active_filters = tuple(parts)

    for gen_name in GENERATOR_NAMES:
        gen_dir = input_dir / gen_name
        if not gen_dir.is_dir():
            continue
        for fil_name in active_filters:
            fil_dir = gen_dir / fil_name
            if not fil_dir.is_dir():
                continue
            fil_dir_str = str(fil_dir)
            for fname in os.listdir(fil_dir_str):
                if fname.endswith(".csv") and not fname.startswith("._"):
                    sym = fname[:-4]
                    symbol_map[sym].append((gen_name, fil_name, os.path.join(fil_dir_str, fname)))
    return symbol_map


def _parse_active_signals_from_csv(csv_path: str, ts_to_idx: dict, candidate_bars: set = None) -> dict:
    """
    Returns {t_idx: (direction, w, x_min, x_max, delta, mu, sigma, r_sq, reason)} for active signal rows.
    """
    out = {}
    try:
        with open(csv_path, "r", encoding="utf-8") as f:
            header_line = f.readline()
            if not header_line:
                return out
            cols = [c.strip().lower() for c in header_line.split(",")]
            col_idx = {c: i for i, c in enumerate(cols)}
            i_ts = col_idx["timestamp"]
            i_mu = col_idx.get("μ", -1)
            i_sigma = col_idx.get("σ", -1)
            i_delta = col_idx.get("δ", -1)
            i_sig = col_idx["signal"]
            i_reason = col_idx.get("reason", -1)
            i_win = col_idx["window_size"]
            i_r = col_idx.get("r", -1)
            i_r2 = col_idx.get("r_squared", -1)
            i_xmin = col_idx["x_min"]
            i_xmax = col_idx["x_max"]

            for line in f:
                if ",0," in line:
                    parts = line.rstrip("\r\n").split(",")
                    if len(parts) <= i_xmax or parts[i_sig] == "0":
                        continue
                else:
                    parts = line.rstrip("\r\n").split(",")
                    if len(parts) <= i_xmax:
                        continue
                sig_str = parts[i_sig]
                if sig_str in ("1", "-1", "1.0", "-1.0"):
                    t_idx = ts_to_idx.get(parts[i_ts][:10])
                    if t_idx is None:
                        continue
                    if candidate_bars is not None and t_idx not in candidate_bars:
                        continue
                    w = int(float(parts[i_win]))
                    if w < 1:
                        continue
                    r_val = float(parts[i_r]) if i_r >= 0 and parts[i_r] else 0.0
                    r2_raw = float(parts[i_r2]) if i_r2 >= 0 and len(parts) > i_r2 and parts[i_r2] else 0.0
                    r_sq_val = float(np.clip(r2_raw, 0.0, 1.0)) if (np.isfinite(r2_raw) and r2_raw > 0.0) else (r_val * r_val)
                    reason_str = (
                        parts[i_reason].strip().upper()
                        if i_reason >= 0 and len(parts) > i_reason and parts[i_reason].strip().upper() in ("REVERSAL", "CONTINUATION")
                        else "CONTINUATION"
                    )
                    out[t_idx] = (
                        int(float(sig_str)),
                        w,
                        float(parts[i_xmin]),
                        float(parts[i_xmax]),
                        float(parts[i_delta]) if i_delta >= 0 and parts[i_delta] else 0.0,
                        float(parts[i_mu]) if i_mu >= 0 and parts[i_mu] else 0.0,
                        float(parts[i_sigma]) if i_sigma >= 0 and parts[i_sigma] else 0.01,
                        r_sq_val,
                        reason_str,
                    )
    except Exception:
        return {}
    return out


def load_symbol_ensemble_sum_task(task_tuple):
    """
    Binary-mode parallel loader: loads OHLC, builds Layer 2 baseline events strictly from
    'baseline' CSVs, and aggregates tradable binary signals ONLY from non-baseline transform filters.
    """
    sym, symbol_entries = task_tuple
    if not symbol_entries:
        return None

    timestamps = None
    opens = highs = lows = closes = volumes = None
    ts_to_idx = None
    n = 0

    baseline_by_bar = defaultdict(list)
    active_by_bar = defaultdict(list)
    non_baseline_entries = [(g, f, p) for (g, f, p) in symbol_entries if f != PLAY_BASELINE_FILTER]
    total_models = max(len(non_baseline_entries), 1)

    # Order baseline first so base OHLC is initialized cleanly
    ordered_entries = sorted(symbol_entries, key=lambda x: (0 if x[1] == PLAY_BASELINE_FILTER else 1, x[0], x[1]))

    for gen_name, fil_name, csv_path in ordered_entries:
        try:
            with open(csv_path, "r", encoding="utf-8") as f:
                header_line = f.readline()
                if not header_line:
                    continue
                cols = [c.strip().lower() for c in header_line.split(",")]
                col_idx = {c: i for i, c in enumerate(cols)}
                i_ts = col_idx["timestamp"]
                i_open = col_idx["open"]
                i_high = col_idx["high"]
                i_low = col_idx["low"]
                i_close = col_idx["close"]
                i_vol = col_idx.get("volume", -1)
                i_mu = col_idx.get("μ", -1)
                i_sigma = col_idx.get("σ", -1)
                i_delta = col_idx.get("δ", -1)
                i_sig = col_idx["signal"]
                i_reason = col_idx.get("reason", -1)
                i_win = col_idx["window_size"]
                i_r = col_idx.get("r", -1)
                i_r2 = col_idx.get("r_squared", -1)
                i_xmin = col_idx["x_min"]
                i_xmax = col_idx["x_max"]

                if timestamps is None:
                    rows = []
                    for line in f:
                        parts = line.rstrip("\r\n").split(",")
                        if len(parts) > i_xmax:
                            rows.append(parts)
                    if len(rows) < MIN_RECORDS:
                        continue
                    rows.sort(key=lambda r: r[i_ts])
                    n = len(rows)
                    timestamps = np.array([r[i_ts][:10] for r in rows], dtype="U10")
                    opens = np.array([float(r[i_open]) for r in rows], dtype=np.float64)
                    highs = np.array([float(r[i_high]) for r in rows], dtype=np.float64)
                    lows = np.array([float(r[i_low]) for r in rows], dtype=np.float64)
                    closes = np.array([float(r[i_close]) for r in rows], dtype=np.float64)
                    volumes = np.array(
                        [float(r[i_vol]) if (i_vol >= 0 and len(r) > i_vol and r[i_vol]) else 0.0 for r in rows],
                        dtype=np.float64,
                    )
                    ts_to_idx = {timestamps[idx]: idx for idx in range(n)}
                    row_iter = enumerate(rows)
                else:
                    def _iter_rows(fh):
                        for line in fh:
                            if ",0," in line:
                                parts = line.rstrip("\r\n").split(",")
                                if len(parts) <= i_xmax or parts[i_sig] == "0":
                                    continue
                            else:
                                parts = line.rstrip("\r\n").split(",")
                                if len(parts) <= i_xmax:
                                    continue
                            t_idx = ts_to_idx.get(parts[i_ts][:10])
                            if t_idx is not None:
                                yield t_idx, parts
                    row_iter = _iter_rows(f)

                for idx, parts in row_iter:
                    sig_str = parts[i_sig]
                    if sig_str not in ("1", "-1", "1.0", "-1.0"):
                        continue
                    w = int(float(parts[i_win]))
                    if w < 1:
                        continue
                    d_val = int(float(sig_str))
                    x_min_v = float(parts[i_xmin])
                    x_max_v = float(parts[i_xmax])
                    delta_v = float(parts[i_delta]) if i_delta >= 0 and parts[i_delta] else 0.0
                    mu_v = float(parts[i_mu]) if i_mu >= 0 and parts[i_mu] else 0.0
                    sigma_v = float(parts[i_sigma]) if i_sigma >= 0 and parts[i_sigma] else 0.01
                    r_val = float(parts[i_r]) if i_r >= 0 and parts[i_r] else 0.0
                    r2_raw = float(parts[i_r2]) if i_r2 >= 0 and len(parts) > i_r2 and parts[i_r2] else 0.0
                    r_sq_val = float(np.clip(r2_raw, 0.0, 1.0)) if (np.isfinite(r2_raw) and r2_raw > 0.0) else (r_val * r_val)
                    reason_str = (
                        parts[i_reason].strip().upper()
                        if i_reason >= 0 and len(parts) > i_reason and parts[i_reason].strip().upper() in ("REVERSAL", "CONTINUATION")
                        else "CONTINUATION"
                    )
                    if fil_name == PLAY_BASELINE_FILTER:
                        baseline_by_bar[idx].append((d_val, w, x_min_v, x_max_v, delta_v, mu_v, sigma_v, r_val))
                    else:
                        active_by_bar[idx].append((d_val, w, x_min_v, x_max_v, delta_v, mu_v, sigma_v, r_sq_val, gen_name, fil_name, reason_str))
        except Exception:
            continue

    if timestamps is None or not active_by_bar:
        return None

    ret1, vol20 = compute_causal_vol20_and_returns(closes)
    baseline_events = simulate_baseline_events_from_arrays(
        timestamps, opens, highs, lows, closes, baseline_by_bar
    )

    aggregated_signals = {}
    for t_idx, model_list in active_by_bar.items():
        sig_sum = sum(m[0] for m in model_list)
        if sig_sum == 0:
            continue
        direction = 1 if sig_sum > 0 else -1
        agreeing = [m for m in model_list if m[0] == direction]
        if not agreeing:
            continue

        best_fil = max(
            (m[9] for m in agreeing),
            key=lambda fn: FILTER_FAMILY_WEIGHTS.get(fn, 1.0),
        )
        pde_confirmed = any(m[9] in PDE_CONFIRM_FILTERS for m in agreeing)
        reasons = Counter(m[10] for m in agreeing)
        dom_reason = reasons.most_common(1)[0][0] if reasons else "CONTINUATION"

        aggregated_signals[t_idx] = {
            "direction": direction,
            "reason": dom_reason,
            "best_filter": best_fil,
            "pde_confirmed": pde_confirmed,
            "signal_sum": gen_sig_sum,
            "abs_sum": abs(gen_sig_sum),
            "filter_signal_sum": filter_sig_sum,
            "abs_filter_signal_sum": abs(filter_sig_sum),
            "agreeing_models": len(agreeing),
            "total_models": total_models,
            "gens_agreeing": len(set(m[8] for m in agreeing)),
            "window_size": max(int(round(float(np.mean([m[1] for m in agreeing])))), 1),
            "x_min": float(np.mean([m[2] for m in agreeing])),
            "x_max": float(np.mean([m[3] for m in agreeing])),
            "delta": float(np.mean([m[4] for m in agreeing])),
            "mu": float(np.mean([m[5] for m in agreeing])),
            "sigma": float(np.mean([m[6] for m in agreeing])),
            "r_sq": float(np.mean([m[7] for m in agreeing])),
            "has_transform_state": False,
        }

    if not aggregated_signals:
        return None

    return {
        "symbol": sym,
        "n": n,
        "timestamps": timestamps,
        "opens": opens,
        "highs": highs,
        "lows": lows,
        "closes": closes,
        "volumes": volumes,
        "ret1": ret1,
        "vol20": vol20,
        "ts_to_idx": ts_to_idx,
        "baseline_events": baseline_events,
        "signals_by_bar": aggregated_signals,
    }


def load_symbol_continuous_transform_task(task_tuple):
    """
    Continuous-mode parallel loader:
      1. Loads base OHLC + raw generator signals from 'baseline' CSVs (used strictly to anchor
         timestamps, compute Layer 2 causal baseline_events, and locate active bars).
      2. Joins the continuous transform state across active non-baseline transform filters
         (Hyperbolic-Only 4), tracking best confirming filter & Formulation C PDE confirmation.
      3. Precomputes causal 20-day annualized volatility and daily return series.
    """
    sym, symbol_entries = task_tuple
    if not symbol_entries:
        return None

    by_gen = defaultdict(dict)
    for gen_name, fil_name, csv_path in symbol_entries:
        by_gen[gen_name][fil_name] = csv_path

    timestamps = None
    opens = highs = lows = closes = volumes = None
    ts_to_idx = None
    vel_arr = None
    n = 0

    gen_active = {}          # (gen_name, t_idx) -> (direction, w, x_min, x_max, delta, mu, sigma, r_val, reason)
    baseline_by_bar = defaultdict(list)
    bars_by_gen = defaultdict(set)

    for gen_name, fil_map in by_gen.items():
        base_path = fil_map.get(PLAY_BASELINE_FILTER)
        if base_path is None:
            continue
        try:
            with open(base_path, "r", encoding="utf-8", buffering=262144) as f:
                header_line = f.readline()
                if not header_line:
                    continue
                cols = [c.strip().lower() for c in header_line.split(",")]
                col_idx = {c: i for i, c in enumerate(cols)}
                i_ts = col_idx["timestamp"]
                i_open = col_idx["open"]
                i_high = col_idx["high"]
                i_low = col_idx["low"]
                i_close = col_idx["close"]
                i_vol = col_idx.get("volume", -1)
                i_mu = col_idx.get("μ", -1)
                i_sigma = col_idx.get("σ", -1)
                i_delta = col_idx.get("δ", -1)
                i_sig = col_idx["signal"]
                i_reason = col_idx.get("reason", -1)
                i_acc = col_idx.get("acceleration", -1)
                i_win = col_idx["window_size"]
                i_r = col_idx.get("r", -1)
                i_xmin = col_idx["x_min"]
                i_xmax = col_idx["x_max"]

                if timestamps is None:
                    rows = []
                    for line in f:
                        parts = line.rstrip("\r\n").split(",")
                        if len(parts) > i_xmax:
                            rows.append(parts)
                    if len(rows) < MIN_RECORDS:
                        continue
                    rows.sort(key=lambda r: r[i_ts])
                    n = len(rows)
                    timestamps = np.array([r[i_ts][:10] for r in rows], dtype="U10")
                    opens = np.array([float(r[i_open]) for r in rows], dtype=np.float64)
                    highs = np.array([float(r[i_high]) for r in rows], dtype=np.float64)
                    lows = np.array([float(r[i_low]) for r in rows], dtype=np.float64)
                    closes = np.array([float(r[i_close]) for r in rows], dtype=np.float64)
                    volumes = np.array(
                        [float(r[i_vol]) if (i_vol >= 0 and len(r) > i_vol and r[i_vol]) else 0.0 for r in rows],
                        dtype=np.float64,
                    )
                    ts_to_idx = {timestamps[idx]: idx for idx in range(n)}
                    vel_arr = compute_weighted_velocity_series(closes)
                    row_iter = enumerate(rows)
                else:
                    def _iter_base(fh):
                        for line in fh:
                            if ",0,NONE," in line:
                                continue
                            if ",0," in line:
                                parts = line.rstrip("\r\n").split(",")
                                if len(parts) <= i_xmax or parts[i_sig] == "0":
                                    continue
                            else:
                                parts = line.rstrip("\r\n").split(",")
                                if len(parts) <= i_xmax:
                                    continue
                            t_idx = ts_to_idx.get(parts[i_ts][:10])
                            if t_idx is not None:
                                yield t_idx, parts
                    row_iter = _iter_base(f)

                for idx, parts in row_iter:
                    sig_str = parts[i_sig]
                    if sig_str not in ("1", "-1", "1.0", "-1.0"):
                        continue
                    w = int(float(parts[i_win]))
                    if w < 1:
                        continue
                    d_val = int(float(sig_str))
                    x_min_v = float(parts[i_xmin])
                    x_max_v = float(parts[i_xmax])
                    delta_v = float(parts[i_delta]) if i_delta >= 0 and parts[i_delta] else 0.0
                    mu_v = float(parts[i_mu]) if i_mu >= 0 and parts[i_mu] else 0.0
                    sigma_v = float(parts[i_sigma]) if i_sigma >= 0 and parts[i_sigma] else 0.01
                    r_val = float(parts[i_r]) if i_r >= 0 and parts[i_r] else 0.0
                    raw_reason = parts[i_reason].strip().upper() if i_reason >= 0 and len(parts) > i_reason else ""
                    if raw_reason in ("REVERSAL", "CONTINUATION"):
                        reason_str = raw_reason
                    else:
                        v_val = float(vel_arr[idx]) if vel_arr is not None and np.isfinite(vel_arr[idx]) else 0.0
                        a_val = float(parts[i_acc]) if i_acc >= 0 and len(parts) > i_acc and parts[i_acc] else 0.0
                        reason_str = "REVERSAL" if (d_val * v_val < 0.0 and d_val * a_val > 0.0) else "CONTINUATION"

                    gen_active[(gen_name, idx)] = (
                        d_val, w, x_min_v, x_max_v, delta_v, mu_v, sigma_v, r_val, reason_str
                    )
                    baseline_by_bar[idx].append((d_val, w, x_min_v, x_max_v, delta_v, mu_v, sigma_v, r_val))
                    bars_by_gen[gen_name].add(idx)
        except Exception:
            continue

    if timestamps is None or not gen_active:
        return None

    ret1, vol20 = compute_causal_vol20_and_returns(closes)
    baseline_events = simulate_baseline_events_from_arrays(
        timestamps, opens, highs, lows, closes, baseline_by_bar
    )

    # Parse continuous transform diagnostics from active non-baseline transform filters
    tstate_by_gen_bar = defaultdict(dict)
    for gen_name, target_bars in bars_by_gen.items():
        if not target_bars:
            continue
        target_date_to_idx = {timestamps[idx]: idx for idx in target_bars}
        fil_map = by_gen[gen_name]
        for fil_name in TRANSFORM_FILTER_NAMES:
            csv_path = fil_map.get(fil_name)
            if csv_path is None:
                continue
            try:
                with open(csv_path, "r", encoding="utf-8", buffering=262144) as f:
                    header_line = f.readline()
                    if not header_line:
                        continue
                    cols = [c.strip().lower() for c in header_line.split(",")]
                    col_idx = {c: i for i, c in enumerate(cols)}
                    if "r_squared" not in col_idx or "spectral_centroid" not in col_idx:
                        continue
                    i_ts = col_idx["timestamp"]
                    i_sig = col_idx["signal"]
                    i_p = col_idx["p"]
                    i_r2 = col_idx["r_squared"]
                    i_pred = col_idx["predicted_return"]
                    i_weyl = col_idx["weyl_bias"]
                    i_spec = col_idx["spectral_centroid"]
                    i_drift = col_idx["coeff_drift"]
                    max_col = max(i_ts, i_sig, i_p, i_r2, i_pred, i_weyl, i_spec, i_drift)
                    fast_ts = (i_ts == 1)

                    for line in f:
                        if fast_ts:
                            c1 = line.find(",")
                            if c1 < 0:
                                continue
                            t_idx = target_date_to_idx.get(line[c1 + 1 : c1 + 11])
                            if t_idx is None:
                                continue
                            parts = line.rstrip("\r\n").split(",")
                            if len(parts) <= max_col:
                                continue
                        else:
                            parts = line.rstrip("\r\n").split(",")
                            if len(parts) <= max_col:
                                continue
                            t_idx = target_date_to_idx.get(parts[i_ts][:10])
                            if t_idx is None:
                                continue
                        spec_c = float(parts[i_spec])
                        if not np.isfinite(spec_c) or spec_c <= 0.0:
                            continue
                        r2_val = float(parts[i_r2])
                        r2_pos = float(np.clip(r2_val, 0.0, 1.0)) if np.isfinite(r2_val) else 0.0
                        p_val = float(parts[i_p])
                        p_clean = float(np.clip(p_val, 0.0, 1.0)) if np.isfinite(p_val) else 0.5
                        pred_r = float(parts[i_pred])
                        pred_clean = pred_r if np.isfinite(pred_r) else 0.0
                        weyl_b = float(parts[i_weyl])
                        weyl_clean = weyl_b if np.isfinite(weyl_b) else 0.0
                        drift_v = float(parts[i_drift])
                        drift_clean = max(0.0, drift_v) if np.isfinite(drift_v) else 0.0
                        sig_str = parts[i_sig]
                        bin_dir = int(float(sig_str)) if sig_str in ("1", "-1", "1.0", "-1.0") else 0
                        tstate_by_gen_bar[(gen_name, t_idx)][fil_name] = (
                            r2_pos, p_clean, pred_clean, weyl_clean, spec_c, drift_clean, bin_dir
                        )
            except Exception:
                continue

    active_by_bar = defaultdict(list)
    for (gen_name, t_idx), info in gen_active.items():
        f_map = tstate_by_gen_bar.get((gen_name, t_idx))
        if not f_map:
            continue
        active_by_bar[t_idx].append((gen_name, info, f_map))

    if not active_by_bar:
        return None

    present_transform_filters = {f for (_, f, _) in symbol_entries if f != PLAY_BASELINE_FILTER}
    total_models = max(len(GENERATOR_NAMES) * max(len(present_transform_filters), 1), 1)
    aggregated_signals = {}

    for t_idx, entries in active_by_bar.items():
        gen_sig_sum = sum(e[1][0] for e in entries)
        # Net signed vote across ALL (generator, transform_filter) binary signals
        filter_sig_sum = 0
        for _, _, f_map in entries:
            for st in f_map.values():
                filter_sig_sum += st[6]
        eff_sum = filter_sig_sum if filter_sig_sum != 0 else gen_sig_sum
        if eff_sum == 0:
            continue
        direction = 1 if eff_sum > 0 else -1
        agreeing = [e for e in entries if e[1][0] == direction]
        if not agreeing:
            continue

        w_mean = int(round(float(np.mean([e[1][1] for e in agreeing]))))
        x_min_mean = float(np.mean([e[1][2] for e in agreeing]))
        x_max_mean = float(np.mean([e[1][3] for e in agreeing]))
        delta_mean = float(np.mean([e[1][4] for e in agreeing]))
        mu_mean = float(np.mean([e[1][5] for e in agreeing]))
        sigma_mean = float(np.mean([e[1][6] for e in agreeing]))
        reasons = Counter(e[1][8] for e in agreeing)
        dom_reason = reasons.most_common(1)[0][0] if reasons else "CONTINUATION"
        gens_agreeing = len(agreeing)

        all_states = []
        r2_tail_diffs = []
        p_tail_diffs = []
        bin_confirms = 0
        confirmed_filters = set()
        present_filters = set()

        for _, _, f_map in agreeing:
            for fil_name, st in f_map.items():
                all_states.append(st)
                present_filters.add(fil_name)
                if st[6] == direction:
                    bin_confirms += 1
                    confirmed_filters.add(fil_name)
            for g_fil, h_fil in TRANSFORM_FAMILY_PAIRS:
                if g_fil in f_map and h_fil in f_map:
                    r2_tail_diffs.append(f_map[h_fil][0] - f_map[g_fil][0])
                    p_tail_diffs.append(abs(f_map[h_fil][1] - f_map[g_fil][1]))

        if not all_states:
            continue

        r2_arr = np.array([st[0] for st in all_states], dtype=np.float64)
        p_arr = np.array([st[1] for st in all_states], dtype=np.float64)
        pred_arr = np.array([st[2] for st in all_states], dtype=np.float64)
        weyl_arr = np.array([st[3] for st in all_states], dtype=np.float64)
        spec_arr = np.array([st[4] for st in all_states], dtype=np.float64)
        drift_arr = np.array([st[5] for st in all_states], dtype=np.float64)

        mean_r2 = float(np.mean(r2_arr))
        max_r2 = float(np.max(r2_arr))
        w_sum = float(np.sum(r2_arr))
        if w_sum > 1e-9:
            w_norm = r2_arr / w_sum
            mean_p = float(np.sum(w_norm * p_arr))
            pred_return = float(np.sum(w_norm * pred_arr))
            weyl_bias = float(np.sum(w_norm * weyl_arr))
            spectral_centroid = float(np.sum(w_norm * spec_arr))
        else:
            mean_p = float(np.mean(p_arr))
            pred_return = 0.0
            weyl_bias = 0.0
            spectral_centroid = float(np.mean(spec_arr))

        coeff_drift = float(np.mean(drift_arr))
        delta_r2_tail = float(np.mean(r2_tail_diffs)) if r2_tail_diffs else 0.0
        delta_p_tail = float(np.mean(p_tail_diffs)) if p_tail_diffs else 0.0
        tail_risk_index = max(0.0, delta_r2_tail) + 0.5 * delta_p_tail

        candidate_fils = confirmed_filters if confirmed_filters else present_filters
        best_filter = max(candidate_fils, key=lambda fn: FILTER_FAMILY_WEIGHTS.get(fn, 1.0))
        pde_confirmed = any(fn in PDE_CONFIRM_FILTERS for fn in confirmed_filters)

        aggregated_signals[t_idx] = {
            "direction": direction,
            "reason": dom_reason,
            "best_filter": best_filter,
            "confirmed_filters": tuple(sorted(confirmed_filters)),
            "pde_confirmed": pde_confirmed,
            "signal_sum": gen_sig_sum,
            "abs_sum": abs(gen_sig_sum),
            "filter_signal_sum": filter_sig_sum,
            "abs_filter_signal_sum": abs(filter_sig_sum),
            "agreeing_models": len(all_states),
            "total_models": total_models,
            "gens_agreeing": gens_agreeing,
            "window_size": max(w_mean, 1),
            "x_min": x_min_mean,
            "x_max": x_max_mean,
            "delta": delta_mean,
            "mu": mu_mean,
            "sigma": sigma_mean,
            "r_sq": mean_r2,
            "max_r_sq": max_r2,
            "mean_p": mean_p,
            "pred_return": pred_return,
            "weyl_bias": weyl_bias,
            "spectral_centroid": spectral_centroid,
            "coeff_drift": coeff_drift,
            "tail_risk_index": tail_risk_index,
            "binary_confirmations": bin_confirms,
            "has_transform_state": True,
        }

    if not aggregated_signals:
        return None

    return {
        "symbol": sym,
        "n": n,
        "timestamps": timestamps,
        "opens": opens,
        "highs": highs,
        "lows": lows,
        "closes": closes,
        "volumes": volumes,
        "ret1": ret1,
        "vol20": vol20,
        "ts_to_idx": ts_to_idx,
        "baseline_events": baseline_events,
        "signals_by_bar": aggregated_signals,
    }


def load_sector_map(sector_csv: str) -> dict:
    """Load optional symbol -> sector mapping from CSV (columns: symbol, sector)."""
    if not sector_csv:
        return {}
    path = Path(sector_csv)
    if not path.is_file():
        print(f"[WARN] Sector CSV not found: {sector_csv}; skipping GICS sector caps.")
        return {}
    mapping = {}
    with open(path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            return {}
        fmap = {c.strip().lower(): c for c in reader.fieldnames}
        sym_col = fmap.get("symbol") or fmap.get("ticker")
        sec_col = fmap.get("sector") or fmap.get("gics_sector")
        if not sym_col or not sec_col:
            return {}
        for row in reader:
            sym = str(row.get(sym_col, "")).strip().upper()
            sec = str(row.get(sec_col, "")).strip()
            if sym and sec:
                mapping[sym] = sec
    return mapping


def simulate_trade_path(sym_data: dict, t: int, direction: int, tp_price: float, sl_price: float, timeout_bars: int = None):
    n = sym_data["n"]
    opens = sym_data["opens"]
    highs = sym_data["highs"]
    lows = sym_data["lows"]
    closes = sym_data["closes"]

    max_idx = n if timeout_bars is None else min(n, t + 1 + timeout_bars)

    for idx in range(t + 1, max_idx):
        b_open = opens[idx]
        b_high = highs[idx]
        b_low = lows[idx]
        b_close = closes[idx]

        if idx > (t + 1) and is_split_discontinuity(closes[idx - 1], b_open, b_high, b_low):
            return idx - 1, closes[idx - 1], "TIMEOUT_SPLIT", (idx - 1 - (t + 1)) + 1

        if direction == 1:
            if b_open <= sl_price:
                return idx, b_open, "SL", (idx - (t + 1)) + 1
            if b_open >= tp_price:
                return idx, b_open, "TP", (idx - (t + 1)) + 1
            if b_low <= sl_price:
                return idx, sl_price, "SL", (idx - (t + 1)) + 1
            if b_high >= tp_price:
                return idx, tp_price, "TP", (idx - (t + 1)) + 1
        else:
            if b_open >= sl_price:
                return idx, b_open, "SL", (idx - (t + 1)) + 1
            if b_open <= tp_price:
                return idx, b_open, "TP", (idx - (t + 1)) + 1
            if b_high >= sl_price:
                return idx, sl_price, "SL", (idx - (t + 1)) + 1
            if b_low <= tp_price:
                return idx, tp_price, "TP", (idx - (t + 1)) + 1

        if idx == max_idx - 1:
            return idx, b_close, "TIMEOUT", (idx - (t + 1)) + 1

    return max_idx - 1, closes[max_idx - 1], "TIMEOUT", (max_idx - 1 - (t + 1)) + 1


# ==============================================================================
# SHARED-CAPITAL INSTITUTIONAL PORTFOLIO ENGINE (LAYERS 2-6)
# ==============================================================================


def build_aligned_market_matrices(symbols_dict: dict, sorted_dates: list):
    """
    Build dense date-aligned close and daily-return matrices (float32, ~15-30 MB for 1,200 symbols)
    plus a strictly causal equal-weight market proxy index (returns, 20d annualized vol, 200d SMA).
    """
    n_syms = len(symbols_dict)
    n_dates = len(sorted_dates)
    date_to_gidx = {d: i for i, d in enumerate(sorted_dates)}
    sym_list = sorted(symbols_dict.keys())
    sym_to_row = {s: i for i, s in enumerate(sym_list)}

    close_mat = np.full((n_syms, n_dates), np.nan, dtype=np.float64)
    ret_mat = np.full((n_syms, n_dates), np.nan, dtype=np.float32)

    for row_i, sym in enumerate(sym_list):
        sdata = symbols_dict[sym]
        ts_arr = sdata["timestamps"]
        closes = sdata["closes"]
        ret1 = sdata["ret1"]
        g_indices = np.fromiter((date_to_gidx[str(d)] for d in ts_arr), dtype=np.int32, count=len(ts_arr))
        close_mat[row_i, g_indices] = closes
        ret_mat[row_i, g_indices] = ret1
        # Forward-fill missing holiday/halt close prices causally for MTM valuation
        valid_mask = np.isfinite(close_mat[row_i])
        if valid_mask.any():
            first_v = int(np.argmax(valid_mask))
            last_val = close_mat[row_i, first_v]
            for j in range(first_v + 1, n_dates):
                v = close_mat[row_i, j]
                if np.isfinite(v):
                    last_val = v
                else:
                    close_mat[row_i, j] = last_val

    # Strictly causal market proxy: use SPY if loaded, else equal-weight universe mean daily return
    if "SPY" in sym_to_row:
        mkt_ret = np.nan_to_num(ret_mat[sym_to_row["SPY"]].astype(np.float64), nan=0.0)
    else:
        with np.errstate(all="ignore"):
            mkt_ret = np.nanmean(ret_mat.astype(np.float64), axis=0)
        mkt_ret = np.nan_to_num(mkt_ret, nan=0.0)
        mkt_ret = np.clip(mkt_ret, -0.15, 0.15)

    mkt_index = np.cumprod(1.0 + mkt_ret) * 100.0
    mkt_vol20 = np.full(n_dates, 0.15, dtype=np.float64)
    mkt_sma50 = np.copy(mkt_index)
    mkt_sma200 = np.copy(mkt_index)
    mkt_ret20 = np.zeros(n_dates, dtype=np.float64)

    for j in range(20, n_dates):
        seg = mkt_ret[j - 19 : j + 1]
        mkt_vol20[j] = max(float(np.std(seg, ddof=1)) * math.sqrt(252.0), 0.05)
        if mkt_index[j - 20] > 0.0:
            mkt_ret20[j] = (mkt_index[j] / mkt_index[j - 20]) - 1.0
    for j in range(1, n_dates):
        s50 = max(0, j - 49)
        mkt_sma50[j] = float(np.mean(mkt_index[s50 : j + 1]))
        s200 = max(0, j - 199)
        mkt_sma200[j] = float(np.mean(mkt_index[s200 : j + 1]))

    return (
        sym_to_row,
        date_to_gidx,
        close_mat,
        ret_mat,
        mkt_ret,
        mkt_index,
        mkt_vol20,
        mkt_sma50,
        mkt_sma200,
        mkt_ret20,
    )


def compute_kalman_hrs_sv_map(symbols_dict: dict, q_proc: float = DEFAULT_KALMAN_SV_Q) -> dict:
    """
    Tsay Ch. 11.3: Harvey-Ruiz-Shephard (1994) QML Kalman Filter for Stochastic Volatility:
        y_t = ln|r_t| - E[ln|Z|] = h_t + eps_t,   Var(eps_t) = pi^2 / 8  (parameter-free)
        h_t = h_{t-1} + eta_t,                    Var(eta_t) = q_proc
    Log-domain filtering compresses single-day fat-tail return outliers (unlike r_t^2 EWMA)
    while tracking persistent volatility regimes with exact Jensen bias correction +0.5*P_{t|t}.
    Returns dict[sym] -> float32 annualized filtered volatility array (strictly causal).
    """
    r_obs = _KALMAN_HRS_R_OBS
    e_ln_abs_z = _KALMAN_HRS_E_LN_ABS_Z
    q_val = max(float(q_proc), 1e-6)
    sqrt252 = math.sqrt(252.0)
    h_init = math.log(0.25 / sqrt252)
    out = {}

    for sym, sdata in symbols_dict.items():
        r1 = sdata["ret1"].astype(np.float64)
        n = len(r1)
        kf_vol = np.full(n, 0.25, dtype=np.float32)
        h_f = h_init
        P_f = 0.50
        for t in range(1, n):
            ar = abs(float(r1[t]))
            P_pr = P_f + q_val
            if ar > 1e-6:
                yt = math.log(ar) - e_ln_abs_z
                v = yt - h_f
                F = P_pr + r_obs
                K = P_pr / F
                h_f = h_f + K * v
                P_f = (1.0 - K) * P_pr
            else:
                P_f = min(P_pr, 1.0)
            sig_ann = math.exp(h_f + 0.5 * P_f) * sqrt252
            kf_vol[t] = float(min(max(sig_ann, 0.05), 2.50))
        out[sym] = kf_vol
    return out


def compute_kalman_tvp_beta_matrix(
    ret_mat: np.ndarray,
    mkt_ret: np.ndarray,
    q_beta: float = DEFAULT_KALMAN_BETA_Q,
    kappa: float = DEFAULT_KALMAN_BETA_KAPPA,
    lam_r: float = 0.96,
) -> np.ndarray:
    """
    Tsay Ch. 11.4: Strictly causal scalar Time-Varying Beta (TVP-beta) state-space filter:
        r_{i,t} = beta_{i,t} * r_{m,t} + eps_{i,t},                   eps ~ N(0, R_{i,t})
        beta_{i,t} = (1 - kappa) * beta_{i,t-1} + kappa * 1 + eta_t,  eta ~ N(0, q_beta)
    Adaptive causal measurement noise R_{i,t} = lam_r * R_{i,t-1} + (1 - lam_r) * v_{i,t-1}^2.
    Returns float32 matrix beta_filt of shape (N_syms, N_dates).
    """
    n_syms, n_dates = ret_mat.shape
    beta_filt = np.ones((n_syms, n_dates), dtype=np.float32)
    b = np.ones(n_syms, dtype=np.float64)
    P = np.full(n_syms, 0.25, dtype=np.float64)
    R = np.full(n_syms, 0.02 * 0.02, dtype=np.float64)
    q_b = max(float(q_beta), 1e-8)
    one_m_k = 1.0 - float(kappa)
    one_m_k2 = one_m_k * one_m_k
    one_m_l = 1.0 - float(lam_r)

    for j in range(n_dates):
        rm = float(mkt_ret[j])
        b_pr = one_m_k * b + float(kappa)
        P_pr = np.minimum(one_m_k2 * P + q_b, 1.0)
        r_col = ret_mat[:, j].astype(np.float64)
        ok = np.isfinite(r_col)
        if np.any(ok):
            v = r_col[ok] - b_pr[ok] * rm
            F = (rm * rm) * P_pr[ok] + R[ok]
            K = (P_pr[ok] * rm) / np.maximum(F, 1e-12)
            b[ok] = np.clip(b_pr[ok] + K * v, -0.5, 3.0)
            P[ok] = np.maximum((1.0 - K * rm) * P_pr[ok], 1e-6)
            R[ok] = np.clip(lam_r * R[ok] + one_m_l * (v * v), 0.004 ** 2, 0.15 ** 2)
        b[~ok] = b_pr[~ok]
        P[~ok] = P_pr[~ok]
        beta_filt[:, j] = b.astype(np.float32)
    return beta_filt


def compute_kalman_llt_macro_bear(
    mkt_index: np.ndarray,
    q_level: float = 0.02,
    q_slope: float = DEFAULT_KALMAN_LLT_Q_SLOPE,
    r_obs: float = 1.0,
) -> np.ndarray:
    """
    Tsay Ch. 11.2.2: Strictly causal Local Linear Trend (LLT) state-space filter on ln(mkt_index):
        y_t  = mu_t + eps_t
        mu_t = mu_{t-1} + nu_{t-1} + eta_{mu,t}
        nu_t = nu_{t-1} + eta_{nu,t}
    Returns boolean bear-slope mask (nu_{t|t} < 0.0) of shape (N_dates,).
    """
    n = len(mkt_index)
    if n == 0:
        return np.zeros(0, dtype=bool)
    log_px = np.log(np.maximum(mkt_index.astype(np.float64), 1e-6))
    bear_mask = np.zeros(n, dtype=bool)
    mu = float(log_px[0]) if np.isfinite(log_px[0]) else 0.0
    nu = 0.0
    P00, P01, P11 = 1.0, 0.0, 1e-4
    q_s = max(float(q_slope), 1e-9)

    for t in range(n):
        yt = float(log_px[t])
        mu_pr = mu + nu
        nu_pr = nu
        p00 = P00 + 2.0 * P01 + P11 + q_level
        p01 = P01 + P11
        p11 = P11 + q_s
        if np.isfinite(yt):
            v = yt - mu_pr
            F_norm = p00 + r_obs
            K0 = p00 / F_norm
            K1 = p01 / F_norm
            mu = mu_pr + K0 * v
            nu = nu_pr + K1 * v
            P00 = max((1.0 - K0) * p00, 1e-12)
            P01 = (1.0 - K0) * p01
            P11 = max(p11 - K1 * p01, 1e-12)
        else:
            mu, nu = mu_pr, nu_pr
            P00, P01, P11 = min(p00, 10.0), p01, min(p11, 1.0)
        bear_mask[t] = (nu < 0.0)
    return bear_mask


def build_kalman_portfolio_state(
    symbols_dict: dict,
    ret_mat: np.ndarray,
    mkt_ret: np.ndarray,
    mkt_index: np.ndarray,
    enable_kalman_sv: bool = DEFAULT_ENABLE_KALMAN_SV,
    kalman_sv_q: float = DEFAULT_KALMAN_SV_Q,
    enable_kalman_tvp_beta_mr: bool = DEFAULT_ENABLE_KALMAN_TVP_BETA_MR,
    kalman_beta_q: float = DEFAULT_KALMAN_BETA_Q,
    enable_kalman_llt_bear: bool = DEFAULT_ENABLE_KALMAN_LLT_BEAR,
    kalman_llt_q_slope: float = DEFAULT_KALMAN_LLT_Q_SLOPE,
) -> dict:
    """Build (or skip when disabled) the 3 strictly causal Tsay Ch. 11 Kalman state arrays."""
    return {
        "sv_vol_map": compute_kalman_hrs_sv_map(symbols_dict, q_proc=kalman_sv_q) if enable_kalman_sv else None,
        "beta_filt": compute_kalman_tvp_beta_matrix(ret_mat, mkt_ret, q_beta=kalman_beta_q) if enable_kalman_tvp_beta_mr else None,
        "llt_bear_mask": compute_kalman_llt_macro_bear(mkt_index, q_slope=kalman_llt_q_slope) if enable_kalman_llt_bear else None,
    }


def _fit_mnig4d_em(X: np.ndarray, eps_shrink: float = 0.05, n_iter: int = 15):
    """
    Bessel-free exact EM estimator for 4D Multivariate Normal Inverse Gaussian
    (lambda = -1/2, delta = 1, p = 4) in H ~= R^4 (see QuaternionTransform.md).
    """
    m = len(X)
    xbar = np.mean(X, axis=0)
    mu = xbar.copy()
    xc = X - xbar[None, :]
    S = (xc.T @ xc) / m
    diag_s = np.diag(np.maximum(np.diag(S), 1e-10))
    S = (1.0 - eps_shrink) * S + eps_shrink * diag_s
    gskew = np.zeros(4, dtype=np.float64)
    gbar = 1.0

    for _ in range(n_iter):
        S_inv = np.linalg.inv(S)
        D = X - mu[None, :]
        chi = 1.0 + np.maximum(np.einsum("ij,jk,ik->i", D, S_inv, D), 0.0)
        psi = max(gbar * gbar + float(gskew @ S_inv @ gskew), 1e-10)
        z = np.sqrt(chi * psi)
        denom = z * z + 3.0 * z + 3.0
        eta = chi * (z + 1.0) / denom
        delta_i = (z * z * z + 6.0 * z * z + 15.0 * z + 15.0) / (chi * denom)

        eta_bar = float(np.mean(eta))
        del_bar = float(np.mean(delta_i))

        gbar = min(max(1.0 / max(eta_bar, 1e-4), 0.05), 50.0)
        denom_ed = max(eta_bar * del_bar - 1.0, 1e-4)
        gskew = np.mean(delta_i[:, None] * (xbar[None, :] - X), axis=0) / denom_ed
        mu = xbar - eta_bar * gskew

        D_new = X - mu[None, :]
        S_em = ((D_new.T * delta_i) @ D_new) / m - eta_bar * np.outer(gskew, gskew)
        S_em = 0.5 * (S_em + S_em.T)
        ev, evec = np.linalg.eigh(S_em)
        S_em = (evec * np.maximum(ev, 1e-10)) @ evec.T
        S = (1.0 - eps_shrink) * S_em + eps_shrink * np.diag(np.diag(S_em))

    return mu, S, gskew, gbar


class FourFactorMNIGEngine:
    """
    Strictly causal 4-Factor Cross-Sectional Quaternion MNIG engine:
      q_{i,t}^4F = (r_idio, r_sector_excess, r_mkt, d_logvol_mkt) in R^4.
    Lazily fits Bessel-free 4D MNIG EM on [g_idx - window, g_idx - 1] and caches
    (sym, g_idx) results so repeated stress-test runs incur zero recomputation.
    """

    def __init__(
        self,
        sym_to_row: dict,
        ret_mat: np.ndarray,
        sector_map: dict = None,
        window: int = DEFAULT_MNIG4F_WINDOW,
        eps_shrink: float = 0.05,
        n_iter: int = 15,
    ):
        self.sym_to_row = sym_to_row
        self.window = max(int(window), 30)
        self.eps_shrink = float(eps_shrink)
        self.n_iter = max(int(n_iter), 8)
        self._memo = {}

        # Load fallback peer sector map from results/sectors.csv if caller did not pass --sector-csv
        peer_map = dict(sector_map) if sector_map else {}
        if not peer_map:
            default_sec_csv = REPO_ROOT / "results/sectors.csv"
            if default_sec_csv.is_file():
                peer_map = load_sector_map(str(default_sec_csv))

        n_syms, n_dates = ret_mat.shape
        raw_ret = ret_mat.astype(np.float64)
        valid_r = np.isfinite(raw_ret) & (raw_ret > -0.49) & (raw_ret < 0.50)
        log_ret = np.full((n_syms, n_dates), np.nan, dtype=np.float64)
        log_ret[valid_r] = np.log1p(raw_ret[valid_r])
        self.log_ret = log_ret

        # Causal equal-weight market log-return and 10d vol-of-vol shock
        with np.errstate(all="ignore"):
            mkt_cnt = np.sum(valid_r, axis=0)
            mkt_lr = np.where(mkt_cnt >= 50, np.nanmean(log_ret, axis=0), np.nan)
        self.mkt_lr = mkt_lr

        vol10 = np.full(n_dates, np.nan, dtype=np.float64)
        for j in range(10, n_dates):
            seg = mkt_lr[j - 9 : j + 1]
            if np.all(np.isfinite(seg)):
                vol10[j] = max(float(np.std(seg)), 1e-4)
        dlogvol = np.full(n_dates, np.nan, dtype=np.float64)
        for j in range(11, n_dates):
            if np.isfinite(vol10[j]) and np.isfinite(vol10[j - 1]):
                dlogvol[j] = math.log(vol10[j] / vol10[j - 1])
        self.mkt_dlogvol = dlogvol

        # Precompute sector sums & counts per date for O(1) leave-one-out sector mean
        sectors = sorted(set(peer_map.values()))
        sec_to_idx = {s: idx for idx, s in enumerate(sectors)}
        self.row_to_sec = np.full(n_syms, -1, dtype=np.int32)
        for sym, row_i in sym_to_row.items():
            s = peer_map.get(sym)
            if s in sec_to_idx:
                self.row_to_sec[row_i] = sec_to_idx[s]

        n_secs = len(sectors)
        self.sec_sum = np.zeros((n_secs, n_dates), dtype=np.float64)
        self.sec_cnt = np.zeros((n_secs, n_dates), dtype=np.int32)
        for s_idx in range(n_secs):
            rows_s = np.where(self.row_to_sec == s_idx)[0]
            if len(rows_s) == 0:
                continue
            sub_lr = log_ret[rows_s]
            sub_v = np.isfinite(sub_lr)
            self.sec_cnt[s_idx] = np.sum(sub_v, axis=0)
            self.sec_sum[s_idx] = np.where(self.sec_cnt[s_idx] > 0, np.nansum(sub_lr, axis=0), 0.0)

    def evaluate(self, sym: str, g_idx: int):
        """Return (drift_idio, drift_sec, drift_mkt, w_shock, maha2) strictly causally at g_idx."""
        key = (sym, g_idx)
        if key in self._memo:
            return self._memo[key]

        row_i = self.sym_to_row.get(sym)
        if row_i is None or g_idx < self.window + 12:
            self._memo[key] = None
            return None
        s_idx = int(self.row_to_sec[row_i])
        if s_idx < 0:
            self._memo[key] = None
            return None

        j0 = g_idx - self.window
        j1 = g_idx + 1  # inclusive of g_idx; [j0:g_idx] is fit window, g_idx is out-of-sample shock bar
        rs = self.log_ret[row_i, j0:j1]
        rm = self.mkt_lr[j0:j1]
        dv = self.mkt_dlogvol[j0:j1]
        sc_sum = self.sec_sum[s_idx, j0:j1]
        sc_cnt = self.sec_cnt[s_idx, j0:j1]

        ok = np.isfinite(rs) & np.isfinite(rm) & np.isfinite(dv) & (sc_cnt >= 3)
        if not ok[-1] or int(np.sum(ok[:-1])) < max(30, self.window // 2):
            self._memo[key] = None
            return None

        sec_raw = np.where(ok, (sc_sum - np.where(ok, rs, 0.0)) / np.maximum(sc_cnt - 1, 1), np.nan)
        X_all = np.column_stack([rs - sec_raw, sec_raw - rm, rm, dv])
        X_p = X_all[:-1][ok[:-1]]
        x_t = X_all[-1]

        try:
            mu, S, gskew, gbar = _fit_mnig4d_em(X_p, eps_shrink=self.eps_shrink, n_iter=self.n_iter)
            S_inv = np.linalg.inv(S)
            d_t = x_t - mu
            maha2 = max(float(d_t @ S_inv @ d_t), 0.0)
            chi_t = 1.0 + maha2
            beta = S_inv @ gskew
            psi = max(gbar * gbar + float(gskew @ beta), 1e-10)
            alpha = math.sqrt(psi)
            z_t = alpha * math.sqrt(chi_t)
            w_post = chi_t * (z_t + 1.0) / (z_t * z_t + 3.0 * z_t + 3.0)
            w_prior = 1.0 / max(gbar, 1e-4)
            w_shock = w_post / max(w_prior, 1e-6)

            e_vec = mu + w_prior * gskew
            var_vec = np.maximum(w_prior * np.diag(S) + (1.0 / (gbar ** 3)) * (gskew ** 2), 1e-12)
            drift_z = e_vec / np.sqrt(var_vec)
            res = (float(drift_z[0]), float(drift_z[1]), float(drift_z[2]), float(w_shock), float(maha2))
        except Exception:
            res = None

        self._memo[key] = res
        return res

    def assess_candidate(
        self,
        sym: str,
        g_idx: int,
        direction: int,
        mode: str,
        high_mult: float = DEFAULT_MNIG4F_HIGH_MULT,
        low_mult: float = DEFAULT_MNIG4F_LOW_MULT,
    ):
        """Return (allow, risk_mult, score_bonus, can_rescue, tag)."""
        if mode == "off":
            return True, 1.0, 0.0, False, "OFF"
        st = self.evaluate(sym, g_idx)
        if st is None:
            return True, 1.0, 0.0, False, "4F_NA"
        drift_idio, _drift_sec, drift_mkt, w_shock, _maha2 = st
        is_high = (drift_mkt < 0.0) if direction == 1 else (w_shock >= 1.25)
        can_rescue = (direction == 1) and (drift_idio > 0.0) and (drift_mkt < 0.0)
        if mode == "gate":
            return is_high, 1.0, (0.10 if is_high else 0.0), False, ("4F_PASS" if is_high else "4F_VETO")
        if mode == "tilt":
            return True, (high_mult if is_high else low_mult), (0.10 if is_high else 0.0), False, ("4F_HIGH" if is_high else "4F_LOW")
        if mode == "tilt-rescue":
            return True, (high_mult if is_high else low_mult), (0.10 if is_high else 0.0), can_rescue, ("4F_HIGH" if is_high else "4F_LOW")
        return True, 1.0, 0.0, False, "OFF"


def _wilder_ema(arr: np.ndarray, span: int) -> np.ndarray:
    """Pure-NumPy Wilder exponential moving average (alpha = 1 / span, adjust=False)."""
    alpha = 1.0 / float(span)
    one_m = 1.0 - alpha
    out = np.empty(len(arr), dtype=np.float64)
    if len(arr) == 0:
        return out
    out[0] = float(arr[0])
    for i in range(1, len(arr)):
        out[i] = alpha * float(arr[i]) + one_m * out[i - 1]
    return out


def _make_ach_fib_sphere(n_pts: int = 64) -> np.ndarray:
    idx = np.arange(n_pts, dtype=np.float64) + 0.5
    cos_t = 1.0 - 2.0 * idx / n_pts
    sin_t = np.sqrt(np.maximum(0.0, 1.0 - cos_t * cos_t))
    golden = np.pi * (1.0 + np.sqrt(5.0)) * idx
    return np.column_stack([sin_t * np.cos(golden), sin_t * np.sin(golden), cos_t])


_ACH_FIB_S2 = _make_ach_fib_sphere(64)
_ACH_E0 = np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float64)  # RSI14
_ACH_E2 = np.array([0.0, 0.0, 1.0, 0.0], dtype=np.float64)  # ln(ATR14 / ATR60)


def _ach_f_rho(phi: float, rho: float) -> float:
    c = math.cos(phi)
    ct = max(-1.0, min(1.0, (c - rho) / (1.0 - rho * c)))
    th = math.acos(ct)
    s = math.sin(th)
    return (th - s * ct + (2.0 / 3.0) * rho * (s * s * s)) / math.pi


def _ach_hemisphere_prob(w: np.ndarray, S: np.ndarray, b: np.ndarray) -> float:
    bSb = min(float(b @ S @ b), 0.999999)
    wSw = float(w @ S @ w)
    if wSw <= 1e-18:
        return 0.5
    u = float(w @ S @ b) / (math.sqrt(wSw) * math.sqrt(1.0 - bSb))
    u2 = u * u
    return 0.5 + (math.atan(u) + (u * (u2 + 5.0 / 3.0)) / ((1.0 + u2) ** 2)) / math.pi


def _ach_cap_prob(
    w: np.ndarray,
    tau: float,
    L: np.ndarray,
    b_hat: np.ndarray,
    B_perp: np.ndarray,
    rho: float,
    S: np.ndarray,
    b: np.ndarray,
) -> float:
    """Exact-ray Mobius spherical-cap tail probability P(w^T q' > tau) under Signed ACH(Sigma, beta, 1)."""
    if tau >= 1.0 - 1e-12:
        return 0.0
    if tau <= -1.0 + 1e-12:
        return 1.0
    if abs(tau) < 1e-12:
        return _ach_hemisphere_prob(w, S, b)
    if tau < 0.0:
        return 1.0 - _ach_cap_prob(-w, -tau, L, b_hat, B_perp, rho, S, b)

    D = _ACH_FIB_S2 @ B_perp.T
    p0 = L @ b_hat
    Pd = D @ L.T
    l0 = float(w @ p0)
    ld = Pd @ w
    n00 = float(p0 @ p0)
    n0d = Pd @ p0
    ndd = np.einsum("ij,ij->i", Pd, Pd)

    t2 = tau * tau
    A = l0 * l0 - t2 * n00
    B = l0 * ld - t2 * n0d
    C = ld * ld - t2 * ndd

    inf_val = float("inf")
    half_pi = 0.5 * math.pi
    total = 0.0
    for i in range(len(_ACH_FIB_S2)):
        bi = float(B[i])
        ci = float(C[i])
        ldi = float(ld[i])
        if abs(l0) < 1e-15:
            if ldi <= 0.0:
                continue
            lin_lo, lin_hi = -inf_val, inf_val
        elif l0 > 0.0:
            lin_lo, lin_hi = -ldi / l0, inf_val
        else:
            lin_lo, lin_hi = -inf_val, -ldi / l0
        disc = bi * bi - A * ci
        if abs(A) < 1e-15:
            if abs(bi) < 1e-15:
                if ci <= 0.0:
                    continue
                ivs = ((-inf_val, inf_val),)
            elif bi > 0.0:
                ivs = ((-ci / (2.0 * bi), inf_val),)
            else:
                ivs = ((-inf_val, -ci / (2.0 * bi)),)
        elif A > 0.0:
            if disc <= 0.0:
                ivs = ((-inf_val, inf_val),)
            else:
                sd = math.sqrt(disc)
                ivs = ((-inf_val, (-bi - sd) / A), ((-bi + sd) / A, inf_val))
        else:
            if disc <= 0.0:
                continue
            sd = math.sqrt(disc)
            ivs = (((-bi + sd) / A, (-bi - sd) / A),)
        for qlo, qhi in ivs:
            alo = qlo if qlo > lin_lo else lin_lo
            bhi = qhi if qhi < lin_hi else lin_hi
            if bhi > alo:
                phi1 = 0.0 if math.isinf(bhi) and bhi > 0 else (math.pi if math.isinf(bhi) else half_pi - math.atan(bhi))
                phi2 = math.pi if math.isinf(alo) and alo < 0 else (0.0 if math.isinf(alo) else half_pi - math.atan(alo))
                total += _ach_f_rho(phi2, rho) - _ach_f_rho(phi1, rho)
    return min(max(total / len(_ACH_FIB_S2), 0.0), 1.0)


def _fit_ach4d(Q: np.ndarray, eps_shrink: float = 0.05, n_outer: int = 10):
    """Regularized Tyler scatter + damped-Newton Signed ACH(Sigma, beta, 1) MLE on S^3."""
    M = len(Q)
    S = np.eye(4, dtype=np.float64)
    I4 = np.eye(4, dtype=np.float64)
    for _ in range(8):
        S_inv = np.linalg.inv(S)
        quad = np.maximum(np.einsum("ij,jk,ik->i", Q, S_inv, Q), 1e-12)
        St = (1.0 - eps_shrink) * (4.0 / M) * ((Q.T / quad) @ Q) + eps_shrink * I4
        S = 4.0 * St / float(np.trace(St))

    S_inv = np.linalg.inv(S)
    a = np.sqrt(np.maximum(np.einsum("ij,jk,ik->i", Q, S_inv, Q), 1e-12))
    b = 0.25 * (S_inv @ np.mean(Q / a[:, None], axis=0))
    bSb = float(b @ S @ b)
    if bSb > 0.5:
        b *= math.sqrt(0.5 / bSb)

    def _ll(S_mat, b_vec, a_vec):
        s_val = float(b_vec @ S_mat @ b_vec)
        if s_val >= 0.995:
            return -1e30
        d_vec = a_vec - (Q @ b_vec)
        if np.any(d_vec <= 1e-10):
            return -1e30
        return 2.5 * M * math.log(1.0 - s_val) - 4.0 * float(np.sum(np.log(d_vec)))

    for _ in range(n_outer):
        S_inv = np.linalg.inv(S)
        a = np.sqrt(np.maximum(np.einsum("ij,jk,ik->i", Q, S_inv, Q), 1e-12))
        for _ in range(3):
            bSb = float(b @ S @ b)
            d = np.maximum(a - (Q @ b), 1e-10)
            Sb = S @ b
            g = -(5.0 * M / (1.0 - bSb)) * Sb + 4.0 * np.sum(Q / d[:, None], axis=0)
            H = -(5.0 * M / (1.0 - bSb)) * S - (10.0 * M / ((1.0 - bSb) ** 2)) * np.outer(Sb, Sb) + 4.0 * ((Q.T / (d * d)) @ Q)
            ev, evec = np.linalg.eigh(-H)
            step = evec @ ((evec.T @ g) / np.maximum(ev, 0.05 * M))
            ll0 = _ll(S, b, a)
            al = 1.0
            accepted = False
            while al >= 0.03125:
                b_new = b + al * step
                if float(b_new @ S @ b_new) < 0.96 and _ll(S, b_new, a) >= ll0 - 1e-12:
                    b = b_new
                    accepted = True
                    break
                al *= 0.5
            if not accepted or np.linalg.norm(al * step) < 1e-5:
                break
        d = np.maximum(a - (Q @ b), 1e-10)
        w_q = 1.0 / (a * d)
        H_mat = (1.0 - eps_shrink) * (4.0 / M) * ((Q.T * w_q) @ Q) + eps_shrink * I4
        Hb = H_mat @ b
        h = float(b @ Hb)
        if h > 1e-14:
            s_star = (-(1.0 + h) + math.sqrt((1.0 + h) ** 2 + 16.0 * h)) / 8.0
            S_tilde = H_mat - (5.0 * (1.0 - s_star) / ((1.0 + 4.0 * s_star) ** 2)) * np.outer(Hb, Hb)
        else:
            S_tilde = H_mat
        scale = 4.0 / float(np.trace(S_tilde))
        S = scale * S_tilde
        b = b / math.sqrt(scale)
    return S, b


def _compute_osc_quartet_series(opens: np.ndarray, highs: np.ndarray, lows: np.ndarray, closes: np.ndarray):
    """Causal 4-oscillator vector: (RSI14, ADX14, ln(ATR14 / ATR60), Wick_Asym)."""
    eps = 1e-12
    dc = np.diff(closes, prepend=closes[0])
    au = _wilder_ema(np.maximum(dc, 0.0), 14)
    ad = _wilder_ema(np.maximum(-dc, 0.0), 14)
    rsi14 = 100.0 * au / (au + ad + eps)

    prev_c = np.roll(closes, 1)
    prev_c[0] = closes[0]
    tr = np.maximum(highs - lows, np.maximum(np.abs(highs - prev_c), np.abs(lows - prev_c)))
    atr14 = _wilder_ema(tr, 14)
    atr60 = _wilder_ema(tr, 60)

    dh = highs - np.roll(highs, 1)
    dl = np.roll(lows, 1) - lows
    dm_p = np.where((dh > dl) & (dh > 0.0), dh, 0.0)
    dm_m = np.where((dl > dh) & (dl > 0.0), dl, 0.0)
    dm_p[0] = 0.0
    dm_m[0] = 0.0
    di_p = _wilder_ema(dm_p, 14) / (atr14 + eps)
    di_m = _wilder_ema(dm_m, 14) / (atr14 + eps)
    dx = 100.0 * np.abs(di_p - di_m) / (di_p + di_m + eps)
    adx14 = _wilder_ema(dx, 14)

    vol_ratio = np.log((atr14 + eps) / (atr60 + eps))
    body_hi = np.maximum(opens, closes)
    body_lo = np.minimum(opens, closes)
    rng_hl = np.maximum(highs - lows, eps)
    wick_asym = ((highs - body_hi) - (body_lo - lows)) / rng_hl

    X = np.column_stack([rsi14, adx14, vol_ratio, wick_asym])
    valid = np.all(np.isfinite(X), axis=1)
    valid[:65] = False
    return X, valid


class OscillatorACHEngine:
    """
    Strictly causal Layer-3 Signed ACH(q') engine on the near-orthogonal OHLC 4-oscillator quaternion:
        x_t = (RSI14_t, ADX14_t, ln(ATR14_t / ATR60_t), Wick_Asym_t)
        z_t = (x_t - mu_60) / sigma_60,    q'_t = z_t / ||z_t||_2 in S^3.
    Evaluated lazily and memoized per (sym, t) only on PDE candidate bars, shared across stress-test runs.
    Spherical normalization separates isolated ATR volatility blowouts (large q'_vol -> vetoed) from
    high-conviction multi-oscillator breakouts (moderate q'_vol because ||z_t||_2 is large -> kept).
    """

    def __init__(self, symbols_dict: dict, window: int = DEFAULT_ACH_OSC_WINDOW, eps_shrink: float = 0.05, n_outer: int = 10):
        self.symbols_dict = symbols_dict
        self.window = max(int(window), 30)
        self.eps_shrink = float(eps_shrink)
        self.n_outer = int(n_outer)
        self._osc_cache = {}
        self._memo = {}

    def _get_osc(self, sym: str):
        cached = self._osc_cache.get(sym)
        if cached is not None:
            return cached
        sdata = self.symbols_dict.get(sym)
        if sdata is None or sdata.get("n", 0) < self.window + 70:
            self._osc_cache[sym] = (None, None)
            return None, None
        res = _compute_osc_quartet_series(sdata["opens"], sdata["highs"], sdata["lows"], sdata["closes"])
        self._osc_cache[sym] = res
        return res

    def evaluate(self, sym: str, t: int):
        """Return (ach_vol_exp, ach_p_rsi_gt, r_intensity) strictly causally at bar t."""
        key = (sym, int(t))
        if key in self._memo:
            return self._memo[key]
        X_osc, valid = self._get_osc(sym)
        if X_osc is None or t < self.window + 70 or t >= len(valid) or not valid[t]:
            self._memo[key] = None
            return None
        mask_p = valid[t - self.window : t]
        if int(np.sum(mask_p)) < max(35, self.window // 2):
            self._memo[key] = None
            return None

        X_p = X_osc[t - self.window : t][mask_p]
        means = np.mean(X_p, axis=0)
        stds = np.maximum(np.std(X_p, axis=0), 1e-6)
        Z_p = (X_p - means[None, :]) / stds[None, :]
        z_t = (X_osc[t] - means) / stds
        r_int = float(np.linalg.norm(z_t))
        if r_int <= 1e-8:
            self._memo[key] = None
            return None
        q_t = z_t / r_int

        z_norms = np.linalg.norm(Z_p, axis=1)
        z_ok = z_norms > 1e-8
        if int(np.sum(z_ok)) < 30:
            self._memo[key] = None
            return None
        Q_p = Z_p[z_ok] / z_norms[z_ok, None]

        try:
            S_a, b_a = _fit_ach4d(Q_p, eps_shrink=self.eps_shrink, n_outer=self.n_outer)
            ev, evec = np.linalg.eigh(S_a)
            L_a = (evec * np.sqrt(np.maximum(ev, 1e-12))) @ evec.T
            b_tilde = L_a @ b_a
            rho_a = float(np.linalg.norm(b_tilde))
            b_hat = (b_tilde / rho_a) if rho_a > 1e-10 else np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float64)
            rho_a = min(rho_a, 0.99) if rho_a > 1e-10 else 0.0
            U_svd, _, _ = np.linalg.svd(np.eye(4) - np.outer(b_hat, b_hat))
            B_perp = U_svd[:, :3]

            ach_p_vol_gt = _ach_cap_prob(_ACH_E2, float(q_t[2]), L_a, b_hat, B_perp, rho_a, S_a, b_a)
            ach_p_rsi_gt = _ach_cap_prob(_ACH_E0, float(q_t[0]), L_a, b_hat, B_perp, rho_a, S_a, b_a)
            res = (1.0 - ach_p_vol_gt, ach_p_rsi_gt, r_int)
        except Exception:
            res = None

        self._memo[key] = res
        return res

    def assess_candidate(
        self,
        sym: str,
        t: int,
        direction: int,
        mode: str = DEFAULT_ACH_OSC_MODE,
        vol_max: float = DEFAULT_ACH_OSC_VOL_MAX,
        rsi_max: float = DEFAULT_ACH_OSC_RSI_MAX,
    ):
        """Return (allow, risk_mult, score_bonus, tag)."""
        if mode == "off":
            return True, 1.0, 0.0, "OFF"
        st = self.evaluate(sym, t)
        if st is None:
            return True, 1.0, 0.0, "ACH_NA"
        ach_vol_exp, ach_p_rsi_gt, _r_int = st
        ach_rsi_mom = (1.0 - ach_p_rsi_gt) if direction == 1 else ach_p_rsi_gt
        ach_rsi_rev = 1.0 - ach_rsi_mom
        if mode == "gate":
            if ach_vol_exp >= vol_max:
                return False, 0.0, 0.0, "ACH_VOL_VETO"
            return True, 1.0, 0.0, "ACH_PASS"
        if mode == "gate-rsi":
            if ach_vol_exp >= vol_max or ach_rsi_rev >= rsi_max:
                return False, 0.0, 0.0, "ACH_JOINT_VETO"
            return True, 1.0, 0.0, "ACH_PASS"
        if mode == "tilt":
            if ach_vol_exp >= vol_max:
                return True, 0.65, -0.25, "ACH_VOL_LOW"
            if ach_vol_exp < 0.50:
                return True, 1.08, 0.10, "ACH_VOL_HIGH"
            return True, 1.0, 0.0, "ACH_NEUT"
        return True, 1.0, 0.0, "OFF"


def count_correlated_open_positions(
    cand_row: int,
    cand_dir: int,
    open_positions: list,
    sym_to_row: dict,
    ret_mat: np.ndarray,
    g_idx: int,
    corr_window: int,
    corr_threshold: float,
) -> int:
    """
    Count currently open positions whose strictly causal trailing return correlation
    (signed by relative trade direction d_i * d_j * rho) >= corr_threshold.
    """
    if not open_positions or g_idx < 15:
        return 0
    s0 = max(0, g_idx - corr_window + 1)
    a = ret_mat[cand_row, s0 : g_idx + 1]
    a_fin = np.isfinite(a)
    if int(np.sum(a_fin)) < 15:
        return 0

    open_rows = [sym_to_row[p["sym"]] for p in open_positions]
    open_dirs = [p["direction"] for p in open_positions]
    B = ret_mat[open_rows, s0 : g_idx + 1]

    count = 0
    for k in range(len(open_rows)):
        b = B[k]
        mask = a_fin & np.isfinite(b)
        if int(np.sum(mask)) < 15:
            continue
        av = a[mask].astype(np.float64)
        bv = b[mask].astype(np.float64)
        ac = av - av.mean()
        bc = bv - bv.mean()
        denom = math.sqrt(float(np.dot(ac, ac) * np.dot(bc, bc)))
        if denom <= 1e-12:
            continue
        rho = float(np.dot(ac, bc)) / denom
        signed_rho = (cand_dir * open_dirs[k]) * rho
        if signed_rho >= corr_threshold:
            count += 1
    return count


def compute_institutional_metrics(equity_curve: list, mkt_ret: np.ndarray, date_to_gidx: dict,
                                  closed_trades: list, initial_capital: float) -> dict:
    """Compute true daily MTM institutional metrics: CAGR, Sharpe, Sortino, Calmar, Beta, Fee Drag, Yearly Table."""
    if len(equity_curve) < 2:
        return {}

    dates = [row[0] for row in equity_curve]
    mtm_eq = np.array([row[1] for row in equity_curve], dtype=np.float64)
    open_cnts = np.array([row[3] for row in equity_curve], dtype=np.float64)
    gross_pcts = np.array([row[4] for row in equity_curve], dtype=np.float64)
    net_pcts = np.array([row[5] for row in equity_curve], dtype=np.float64)
    heat_pcts = np.array([row[6] for row in equity_curve], dtype=np.float64)

    d0 = datetime.date.fromisoformat(dates[0])
    d1 = datetime.date.fromisoformat(dates[-1])
    years = max((d1 - d0).days / 365.25, 1.0 / 252.0)

    final_eq = float(mtm_eq[-1])
    total_ret = (final_eq / initial_capital) - 1.0
    cagr = ((max(final_eq, 1.0) / initial_capital) ** (1.0 / years) - 1.0) * 100.0 if final_eq > 0 else -100.0

    # Daily MTM simple returns & excess returns over historical 3-Month T-bill rate
    prev_eq = np.maximum(mtm_eq[:-1], 1e-6)
    daily_rets = (mtm_eq[1:] - mtm_eq[:-1]) / prev_eq
    daily_std = float(np.std(daily_rets, ddof=1)) if len(daily_rets) > 1 else 0.0
    ann_vol = daily_std * math.sqrt(252.0) * 100.0
    sharpe = (float(np.mean(daily_rets)) / daily_std) * math.sqrt(252.0) if daily_std > 1e-12 else 0.0

    rf_daily = np.array(
        [HISTORICAL_TBILL_NET_YIELD.get(int(d[:4]), 0.035) / 252.0 for d in dates[1:]],
        dtype=np.float64,
    )
    excess_rets = daily_rets - rf_daily
    excess_std = float(np.std(excess_rets, ddof=1)) if len(excess_rets) > 1 else 0.0
    excess_sharpe = (float(np.mean(excess_rets)) / excess_std) * math.sqrt(252.0) if excess_std > 1e-12 else 0.0

    downside = daily_rets[daily_rets < 0.0]
    down_std = float(np.sqrt(np.mean(downside * downside))) if len(downside) > 0 else 0.0
    sortino = (float(np.mean(daily_rets)) / down_std) * math.sqrt(252.0) if down_std > 1e-12 else 0.0

    running_peak = np.maximum.accumulate(mtm_eq)
    dd_series = np.where(running_peak > 0.0, (running_peak - mtm_eq) / running_peak * 100.0, 0.0)
    mtm_max_dd = float(np.max(dd_series))
    calmar = (cagr / mtm_max_dd) if mtm_max_dd > 1e-6 else 0.0

    # Realized portfolio beta vs causal market proxy
    g_idxs = np.array([date_to_gidx[d] for d in dates[1:]], dtype=np.int32)
    m_rets = mkt_ret[g_idxs]
    m_var = float(np.var(m_rets, ddof=1)) if len(m_rets) > 1 else 0.0
    if m_var > 1e-12:
        cov = float(np.cov(daily_rets, m_rets, ddof=1)[0, 1])
        realized_beta = cov / m_var
    else:
        realized_beta = 0.0

    total_fees = sum(t["fees"] for t in closed_trades)
    avg_eq = float(np.mean(mtm_eq))
    ann_fee_drag = ((total_fees / max(avg_eq, 1.0)) / years) * 100.0

    # Calendar-year breakdown
    trades_by_year = defaultdict(list)
    for tr in closed_trades:
        trades_by_year[str(tr["exit_date"])[:4]].append(tr)

    yearly_rows = []
    years_unique = sorted({d[:4] for d in dates})
    pos_years = 0
    for yr in years_unique:
        idxs = [i for i, d in enumerate(dates) if d[:4] == yr]
        if not idxs:
            continue
        start_i = max(0, idxs[0] - 1)
        end_i = idxs[-1]
        eq_start = mtm_eq[start_i]
        eq_end = mtm_eq[end_i]
        yr_ret = ((eq_end / max(eq_start, 1e-6)) - 1.0) * 100.0
        yr_slice = mtm_eq[idxs[0] : end_i + 1]
        yr_peak = np.maximum.accumulate(yr_slice)
        yr_dd = float(np.max(np.where(yr_peak > 0.0, (yr_peak - yr_slice) / yr_peak * 100.0, 0.0)))
        yr_trades = trades_by_year.get(yr, [])
        yr_wins = sum(1 for tr in yr_trades if tr["net_pnl"] > 0.0)
        yr_wr = (yr_wins / len(yr_trades) * 100.0) if yr_trades else 0.0
        if yr_ret > 0.0:
            pos_years += 1
        yearly_rows.append({
            "Year": yr,
            "Return (%)": round(yr_ret, 2),
            "Max DD (%)": round(yr_dd, 2),
            "Trades": len(yr_trades),
            "Win Rate (%)": round(yr_wr, 1),
            "End Equity ($)": round(float(eq_end), 2),
        })

    pos_year_pct = (pos_years / max(len(yearly_rows), 1)) * 100.0

    return {
        "start_date": dates[0],
        "end_date": dates[-1],
        "years": years,
        "cagr_pct": cagr,
        "ann_vol_pct": ann_vol,
        "sharpe": sharpe,
        "excess_sharpe": excess_sharpe,
        "sortino": sortino,
        "mtm_max_dd": mtm_max_dd,
        "calmar": calmar,
        "realized_beta": realized_beta,
        "ann_fee_drag_pct": ann_fee_drag,
        "avg_open": float(np.mean(open_cnts)),
        "max_open": int(np.max(open_cnts)),
        "avg_gross_pct": float(np.mean(gross_pcts)),
        "avg_net_pct": float(np.mean(net_pcts)),
        "avg_heat_pct": float(np.mean(heat_pcts)),
        "max_heat_pct": float(np.max(heat_pcts)),
        "pos_year_pct": pos_year_pct,
        "yearly_rows": yearly_rows,
        "final_mtm_equity": final_eq,
        "total_mtm_ret_pct": total_ret * 100.0,
    }


def compute_monte_carlo_robustness(
    equity_curve: list,
    closed_trades: list,
    initial_capital: float,
    n_boot: int = DEFAULT_MC_SAMPLES,
    block_len: int = DEFAULT_MC_BLOCK_LEN,
    n_trials: int = DEFAULT_MC_TRIALS,
    trial_sr_std: float = DEFAULT_MC_TRIAL_SR_STD,
    seed: int = 20261220,
) -> dict:
    """
    Monte Carlo robustness audit (Politis & Romano 1994 stationary block bootstrap +
    Bailey & Lopez de Prado 2012/2014 PSR/DSR + trade-order reshuffle) computed directly
    from the realized daily MTM equity curve and closed trade log.
    """
    if len(equity_curve) < 30 or n_boot < 100:
        return {}

    from statistics import NormalDist

    mtm_eq = np.array([row[1] for row in equity_curve], dtype=np.float64)
    prev_eq = np.maximum(mtm_eq[:-1], 1e-6)
    daily_rets = (mtm_eq[1:] - mtm_eq[:-1]) / prev_eq
    T = len(daily_rets)
    if T < 20:
        return {}

    rng = np.random.default_rng(int(seed))
    n_b = int(n_boot)
    L = max(int(block_len), 1)
    p_jump = 1.0 / float(L)

    # Stationary block bootstrap index matrix (n_b x T)
    idx = np.empty((n_b, T), dtype=np.int32)
    idx[:, 0] = rng.integers(0, T, size=n_b)
    for t in range(1, T):
        jump = rng.random(n_b) < p_jump
        nxt = idx[:, t - 1] + 1
        nxt[nxt >= T] = 0
        idx[:, t] = np.where(jump, rng.integers(0, T, size=n_b), nxt)

    R = daily_rets[idx]
    eq_paths = np.cumprod(1.0 + R, axis=1)
    cagr_b = (eq_paths[:, -1] ** (252.0 / float(T)) - 1.0) * 100.0
    sd_b = R.std(axis=1, ddof=1)
    sharpe_b = np.where(sd_b > 1e-12, (R.mean(axis=1) / sd_b) * math.sqrt(252.0), 0.0)
    peak_b = np.maximum.accumulate(eq_paths, axis=1)
    dd_b = ((peak_b - eq_paths) / np.maximum(peak_b, 1e-12)).max(axis=1) * 100.0

    # Probabilistic & Deflated Sharpe Ratio (Bailey & Lopez de Prado 2012/2014)
    r_sd = float(daily_rets.std(ddof=1))
    sr_d = (float(daily_rets.mean()) / r_sd) if r_sd > 1e-12 else 0.0
    z_r = (daily_rets - float(daily_rets.mean())) / max(r_sd, 1e-12)
    skew = float(np.mean(z_r ** 3))
    kurt = float(np.mean(z_r ** 4))

    def _psr(sr_daily, bench_daily):
        denom = math.sqrt(max(1.0 - skew * sr_daily + ((kurt - 1.0) / 4.0) * (sr_daily ** 2), 1e-12))
        z_val = (sr_daily - bench_daily) * math.sqrt(max(T - 1, 1)) / denom
        return 0.5 * (1.0 + math.erf(z_val / math.sqrt(2.0))) * 100.0

    psr_pct = _psr(sr_d, 0.0)
    nt = max(int(n_trials), 2)
    nd = NormalDist()
    euler_g = 0.5772156649015329
    sd_trials_d = float(trial_sr_std) / math.sqrt(252.0)
    sr_star_d = sd_trials_d * ((1.0 - euler_g) * nd.inv_cdf(1.0 - 1.0 / nt) + euler_g * nd.inv_cdf(1.0 - 1.0 / (nt * math.e)))
    dsr_pct = _psr(sr_d, sr_star_d)

    # Trade-order reshuffle (path-luck stress on closed-trade sequence)
    realized_seq_dd = 0.0
    perm_dd_q = (0.0, 0.0, 0.0, 0.0)
    if closed_trades and len(closed_trades) >= 10:
        eq_at = {row[0]: row[1] for row in equity_curve}
        ordered = sorted(closed_trades, key=lambda tr: str(tr.get("exit_date", "")))
        tr_ret = np.array(
            [float(tr["net_pnl"]) / max(float(eq_at.get(tr.get("entry_date"), initial_capital)), 1.0) for tr in ordered],
            dtype=np.float64,
        )
        n_tr = len(tr_ret)
        eq_seq = np.cumprod(1.0 + tr_ret)
        pk_seq = np.maximum.accumulate(eq_seq)
        realized_seq_dd = float(((pk_seq - eq_seq) / np.maximum(pk_seq, 1e-12)).max()) * 100.0

        perm_dd = np.empty(n_b, dtype=np.float64)
        for i in range(n_b):
            seq = tr_ret[rng.permutation(n_tr)]
            eq_p = np.cumprod(1.0 + seq)
            pk_p = np.maximum.accumulate(eq_p)
            perm_dd[i] = float(((pk_p - eq_p) / np.maximum(pk_p, 1e-12)).max()) * 100.0
        perm_dd_q = tuple(float(np.percentile(perm_dd, q)) for q in (5, 50, 95, 99))

    return {
        "n_boot": n_b,
        "block_len": L,
        "n_trials": nt,
        "sr_star": sr_star_d * math.sqrt(252.0),
        "skew": skew,
        "kurt": kurt,
        "psr_pct": psr_pct,
        "dsr_pct": dsr_pct,
        "sharpe_p05": float(np.percentile(sharpe_b, 5)),
        "sharpe_p50": float(np.percentile(sharpe_b, 50)),
        "sharpe_p95": float(np.percentile(sharpe_b, 95)),
        "cagr_p05": float(np.percentile(cagr_b, 5)),
        "cagr_p50": float(np.percentile(cagr_b, 50)),
        "cagr_p95": float(np.percentile(cagr_b, 95)),
        "p_cagr_neg_pct": float(np.mean(cagr_b < 0.0)) * 100.0,
        "dd_p05": float(np.percentile(dd_b, 5)),
        "dd_p50": float(np.percentile(dd_b, 50)),
        "dd_p95": float(np.percentile(dd_b, 95)),
        "p_dd_gt_15_pct": float(np.mean(dd_b > 15.0)) * 100.0,
        "p_dd_gt_20_pct": float(np.mean(dd_b > 20.0)) * 100.0,
        "realized_seq_dd": realized_seq_dd,
        "perm_dd_p05": perm_dd_q[0],
        "perm_dd_p50": perm_dd_q[1],
        "perm_dd_p95": perm_dd_q[2],
        "perm_dd_p99": perm_dd_q[3],
    }


def compute_causal_sma(closes: np.ndarray, window: int = 60) -> np.ndarray:
    """Strictly causal trailing simple moving average (matches Generator.cpp simple_moving_moments(60))."""
    n = len(closes)
    if n == 0:
        return np.empty(0, dtype=np.float64)
    cs = np.concatenate(([0.0], np.cumsum(closes, dtype=np.float64)))
    idx = np.arange(n, dtype=np.int64)
    s0 = np.maximum(0, idx - (window - 1))
    counts = (idx + 1 - s0).astype(np.float64)
    return (cs[idx + 1] - cs[s0]) / counts


def run_portfolio_backtest(
    symbols_dict: dict,
    max_position_pct: float = DEFAULT_MAX_POSITION_PCT,
    max_concurrent: int = DEFAULT_MAX_CONCURRENT,
    max_daily_entries: int = DEFAULT_MAX_DAILY_ENTRIES,
    max_portfolio_heat: float = DEFAULT_MAX_PORTFOLIO_HEAT,
    portfolio_leverage_cap: float = DEFAULT_LEVERAGE_CAP,
    min_abs_sum: int = DEFAULT_MIN_ABS_SUM,
    min_filter_votes: int = DEFAULT_MIN_FILTER_VOTES,
    min_window_size: int = DEFAULT_MIN_WINDOW_SIZE,
    min_horizon_vol: float = DEFAULT_MIN_HORIZON_VOL,
    compound: bool = True,
    apply_fees: bool = True,
    timeout_horizon: str = None,
    initial_capital: float = INITIAL_CAPITAL,
    transform_mode: str = "continuous",
    min_r2: float = DEFAULT_MIN_R2,
    max_coeff_drift: float = DEFAULT_MAX_COEFF_DRIFT,
    min_pred_z: float = DEFAULT_MIN_PRED_Z,
    require_binary_confirm: bool = True,
    drift_barriers: bool = True,
    barrier_mode: str = DEFAULT_BARRIER_MODE,
    vol_blend_alpha: float = DEFAULT_VOL_BLEND_ALPHA,
    m7_k_tp: float = DEFAULT_M7_K_TP,
    min_price: float = DEFAULT_MIN_PRICE,
    layer2_mode: str = "causal",
    l2_min_pf: float = DEFAULT_L2_MIN_PF,
    enable_momentum_sleeve: bool = DEFAULT_ENABLE_MOMENTUM_SLEEVE,
    mom_alloc: float = DEFAULT_MOM_ALLOC,
    mom_top_k: int = DEFAULT_MOM_TOP_K,
    mom_rebalance_days: int = DEFAULT_MOM_REBALANCE_DAYS,
    mom_mode: str = DEFAULT_MOM_MODE,
    enable_mr_sleeve: bool = DEFAULT_ENABLE_MR_SLEEVE,
    mr_mode: str = DEFAULT_MR_MODE,
    mr_alloc: float = DEFAULT_MR_ALLOC,
    mr_top_k: int = DEFAULT_MR_TOP_K,
    mr_lookback: int = DEFAULT_MR_LOOKBACK,
    mr_hold_days: int = DEFAULT_MR_HOLD_DAYS,
    mr_z_min: float = DEFAULT_MR_Z_MIN,
    mr_mkt_dip: float = DEFAULT_MR_MKT_DIP,
    mr_max_vol: float = DEFAULT_MR_MAX_VOL,
    cash_yield_mode: str = DEFAULT_CASH_YIELD_MODE,
    cash_yield_rate: float = DEFAULT_CASH_YIELD_RATE,
    enable_vol_target: bool = True,
    target_vol: float = DEFAULT_TARGET_VOL,
    vol_m_eff: float = DEFAULT_VOL_M_EFF,
    risk_pct: float = DEFAULT_RISK_PCT,
    max_net_exposure: float = DEFAULT_MAX_NET_EXPOSURE,
    sector_map: dict = None,
    max_sector_gross: float = DEFAULT_MAX_SECTOR_GROSS,
    max_sector_net: float = DEFAULT_MAX_SECTOR_NET,
    enable_corr_throttle: bool = True,
    corr_window: int = DEFAULT_CORR_WINDOW,
    corr_threshold: float = DEFAULT_CORR_THRESHOLD,
    max_corr_cluster: int = DEFAULT_MAX_CORR_CLUSTER,
    enable_regime_overlay: bool = DEFAULT_ENABLE_REGIME_OVERLAY,
    enable_dd_breaker: bool = True,
    dd_tier1_pct: float = DEFAULT_DD_TIER1_PCT,
    dd_tier2_pct: float = DEFAULT_DD_TIER2_PCT,
    reentry_cooldown: int = DEFAULT_REENTRY_COOLDOWN,
    enable_reversal_kinematics: bool = True,
    reason_mode: str = "all",
    require_filters: tuple = (),
    short_regime: str = DEFAULT_SHORT_REGIME,
    long_rev_bear_gate: str = DEFAULT_LONG_REV_BEAR_GATE,
    max_stock_vol: float = DEFAULT_MAX_STOCK_VOL,
    directional_layer2: bool = False,
    allow_cold_start: bool = True,
    slippage_bps: float = SLIPPAGE_BPS,
    start_date: str = None,
    end_date: str = None,
    market_cache: tuple = None,
    mnig4f_mode: str = DEFAULT_MNIG4F_MODE,
    mnig4f_window: int = DEFAULT_MNIG4F_WINDOW,
    mnig4f_high_mult: float = DEFAULT_MNIG4F_HIGH_MULT,
    mnig4f_low_mult: float = DEFAULT_MNIG4F_LOW_MULT,
    mnig4f_engine: FourFactorMNIGEngine = None,
    ach_osc_mode: str = DEFAULT_ACH_OSC_MODE,
    ach_osc_window: int = DEFAULT_ACH_OSC_WINDOW,
    ach_osc_vol_max: float = DEFAULT_ACH_OSC_VOL_MAX,
    ach_osc_rsi_max: float = DEFAULT_ACH_OSC_RSI_MAX,
    ach_osc_engine: OscillatorACHEngine = None,
    enable_kalman_sv: bool = DEFAULT_ENABLE_KALMAN_SV,
    kalman_sv_q: float = DEFAULT_KALMAN_SV_Q,
    enable_kalman_tvp_beta_mr: bool = DEFAULT_ENABLE_KALMAN_TVP_BETA_MR,
    kalman_beta_q: float = DEFAULT_KALMAN_BETA_Q,
    enable_kalman_llt_bear: bool = DEFAULT_ENABLE_KALMAN_LLT_BEAR,
    kalman_llt_q_slope: float = DEFAULT_KALMAN_LLT_Q_SLOPE,
    kalman_cache: dict = None,
    enable_volume_gate: bool = DEFAULT_ENABLE_VOLUME_GATE,
    volume_gate_window: int = DEFAULT_VOLUME_GATE_WINDOW,
    volume_gate_baseline: int = DEFAULT_VOLUME_GATE_BASELINE,
):
    if sector_map is None:
        sector_map = {}

    # Optional Layer 2 full-history baseline pre-screen ('prescreen' mode only; default 'causal' has ZERO lookahead)
    active_symbols_dict = symbols_dict
    l2_prescreen_excluded = 0
    if layer2_mode == "prescreen":
        filtered = {}
        for sym, sdata in symbols_dict.items():
            ov = compute_layer2_state_by_date(sdata.get("baseline_events", []), up_to_date=None, min_pf=l2_min_pf)
            if (
                ov["n_trades"] >= LAYER2_MIN_RESOLVED
                and ov["pf"] >= l2_min_pf
                and ov["e_bayes"] > 0.0
                and ov["whipsaw_pct"] < LAYER2_MAX_WHIPSAW_PCT
            ):
                filtered[sym] = sdata
            else:
                l2_prescreen_excluded += 1
        active_symbols_dict = filtered

    # Precompute causal velocity, acceleration, 60-bar SMA, 60-bar base_sigma & trailing split mask per active symbol
    kinematics_map = {}
    sma60_map = {}
    base_sigma_map = {}
    split_mask_map = {}
    volume_gate_map = {}
    for sym, sdata in active_symbols_dict.items():
        split_mask_map[sym] = compute_trailing_split_mask(
            sdata["opens"], sdata["highs"], sdata["lows"], sdata["closes"]
        )
        base_sigma_map[sym] = compute_causal_base_sigma_series(sdata["closes"])
        if enable_volume_gate:
            volume_gate_map[sym] = compute_volume_gate_series(
                sdata["closes"], sdata.get("volumes"),
                window=volume_gate_window, baseline_window=volume_gate_baseline,
            )
    if enable_reversal_kinematics or barrier_mode == "m7":
        for sym, sdata in active_symbols_dict.items():
            vel = compute_weighted_velocity_series(sdata["closes"])
            acc = np.zeros_like(vel)
            if len(vel) >= 2:
                acc[1:] = vel[1:] - vel[:-1]
            kinematics_map[sym] = (vel, acc)
    if barrier_mode == "m7":
        for sym, sdata in active_symbols_dict.items():
            sma60_map[sym] = compute_causal_sma(sdata["closes"], window=60)

    # Precompute strictly causal 200-bar SMA & 260-bar split mask for Momentum & Mean-Reversion sleeves
    mom_sma200_map = {}
    mom_split260_map = {}
    mom_bs_map = {}
    if enable_momentum_sleeve or enable_mr_sleeve:
        for sym, sdata in symbols_dict.items():
            mom_sma200_map[sym] = compute_causal_sma(sdata["closes"], window=200)
            mom_bs_map[sym] = base_sigma_map[sym] if sym in base_sigma_map else compute_causal_base_sigma_series(sdata["closes"])
            if enable_momentum_sleeve:
                mom_split260_map[sym] = compute_trailing_split_mask(
                    sdata["opens"], sdata["highs"], sdata["lows"], sdata["closes"], window=260
                )

    all_dates_set = set()
    date_to_signals = defaultdict(list)

    # Strictly causal per-symbol centered Weyl bias (uses only bars < t)
    weyl_centered_map = {}
    if transform_mode == "continuous":
        for sym, sdata in active_symbols_dict.items():
            running_sum = 0.0
            running_cnt = 0
            for t in sorted(sdata["signals_by_bar"].keys()):
                wb = float(sdata["signals_by_bar"][t].get("weyl_bias", 0.0))
                prior_mean = (running_sum / running_cnt) if running_cnt >= 5 else -0.34
                weyl_centered_map[(sym, t)] = wb - prior_mean
                running_sum += wb
                running_cnt += 1

    for sym, sdata in active_symbols_dict.items():
        all_dates_set.update(str(d) for d in sdata["timestamps"])
        for t, sig_info in sdata["signals_by_bar"].items():
            if t + 1 >= sdata["n"]:
                continue
            if sig_info["abs_sum"] < min_abs_sum:
                continue
            date_to_signals[str(sdata["timestamps"][t])].append((sym, t, sig_info))

    sorted_dates = sorted(all_dates_set)
    if not sorted_dates:
        return {"trades": 0, "equity_curve": [], "trades_list": []}

    # Build aligned close/return matrices over ALL symbols for accurate market proxy + MTM + correlation
    if market_cache is not None:
        (
            sym_to_row,
            date_to_gidx,
            close_mat,
            ret_mat,
            mkt_ret,
            mkt_index,
            mkt_vol20,
            mkt_sma50,
            mkt_sma200,
            mkt_ret20,
            sorted_dates,
        ) = market_cache
    else:
        (
            sym_to_row,
            date_to_gidx,
            close_mat,
            ret_mat,
            mkt_ret,
            mkt_index,
            mkt_vol20,
            mkt_sma50,
            mkt_sma200,
            mkt_ret20,
        ) = build_aligned_market_matrices(symbols_dict, sorted_dates)

    realized_capital = float(initial_capital)
    total_cash_yield = 0.0
    peak_mtm = float(initial_capital)
    ema20_mtm = float(initial_capital)
    ema_alpha = 2.0 / (20.0 + 1.0)
    dd_freeze_reversals = False

    if mnig4f_mode != "off" and mnig4f_engine is None:
        mnig4f_engine = FourFactorMNIGEngine(
            sym_to_row=sym_to_row,
            ret_mat=ret_mat,
            sector_map=sector_map,
            window=mnig4f_window,
        )
    if ach_osc_mode != "off" and ach_osc_engine is None:
        ach_osc_engine = OscillatorACHEngine(
            symbols_dict=symbols_dict,
            window=ach_osc_window,
        )

    # Strictly causal Tsay Ch. 11 Kalman states (HRS-SV vol, TVP-beta MR, LLT macro bear)
    if kalman_cache is not None:
        kf_sv_vol_map = kalman_cache.get("sv_vol_map") if enable_kalman_sv else None
        kf_beta_filt = kalman_cache.get("beta_filt") if enable_kalman_tvp_beta_mr else None
        kf_llt_bear_mask = kalman_cache.get("llt_bear_mask") if enable_kalman_llt_bear else None
    else:
        kf_state = build_kalman_portfolio_state(
            symbols_dict=symbols_dict,
            ret_mat=ret_mat,
            mkt_ret=mkt_ret,
            mkt_index=mkt_index,
            enable_kalman_sv=enable_kalman_sv,
            kalman_sv_q=kalman_sv_q,
            enable_kalman_tvp_beta_mr=enable_kalman_tvp_beta_mr,
            kalman_beta_q=kalman_beta_q,
            enable_kalman_llt_bear=enable_kalman_llt_bear,
            kalman_llt_q_slope=kalman_llt_q_slope,
        )
        kf_sv_vol_map = kf_state["sv_vol_map"]
        kf_beta_filt = kf_state["beta_filt"]
        kf_llt_bear_mask = kf_state["llt_bear_mask"]

    # Vectorized strictly causal candidate pre-index for Sleeve #3 (Low-Vol Quality / Market-Dip Reversal / Residual MR)
    date_to_mr_cands = defaultdict(list)
    if enable_mr_sleeve and mr_top_k > 0 and mr_alloc > 0.0:
        k_lb = max(int(mr_lookback), 2)
        sqrt_k = math.sqrt(float(k_lb))
        mr_rebal_step = max(int(mr_hold_days), 1) if mr_mode == "low-vol" else (21 if mr_mode == "resid" else 1)
        mr_max_v = float(mr_max_vol) if mr_mode == "low-vol" else (min(max_stock_vol, 0.55) if max_stock_vol > 0.0 else 0.55)
        mr_min_v = 0.08 if mr_mode == "low-vol" else 0.15
        # Strictly causal market k-day return series
        mkt_rk = np.zeros_like(mkt_index, dtype=np.float64)
        if len(mkt_index) > k_lb:
            denom_m = np.where(mkt_index[:-k_lb] > 0.0, mkt_index[:-k_lb], 1.0)
            mkt_rk[k_lb:] = (mkt_index[k_lb:] / denom_m) - 1.0
        for sym, sdata in symbols_dict.items():
            closes = sdata["closes"]
            n_s = sdata["n"]
            if n_s <= max(200, k_lb + 2):
                continue
            sma200 = mom_sma200_map[sym]
            vol20 = sdata["vol20"]
            vol_size_arr = kf_sv_vol_map[sym] if (kf_sv_vol_map is not None and sym in kf_sv_vol_map) else vol20
            row_i_mr = sym_to_row[sym]
            bs_arr = mom_bs_map[sym]
            sp60 = split_mask_map.get(sym)
            if sp60 is None:
                sp60 = compute_trailing_split_mask(sdata["opens"], sdata["highs"], sdata["lows"], closes)
            ts_arr = sdata["timestamps"]
            t_idx = np.arange(200, n_s - 1, dtype=np.int64)
            c_cur = closes[t_idx]
            v_cur = vol20[t_idx]
            vs_cur = vol_size_arr[t_idx]

            if mr_mode == "low-vol":
                c_126 = closes[t_idx - 126]
                valid_px = np.isfinite(c_cur) & np.isfinite(c_126) & (c_cur >= min_price) & (c_126 > 0.0)
                if not np.any(valid_px):
                    continue
                r6 = np.zeros_like(c_cur, dtype=np.float64)
                r6[valid_px] = (c_cur[valid_px] / c_126[valid_px]) - 1.0
                mask = (
                    valid_px
                    & (c_cur > sma200[t_idx])
                    & (v_cur >= mr_min_v)
                    & (v_cur <= mr_max_v)
                    & (~sp60[t_idx])
                    & (r6 > 0.0)
                )
                hit_pos = np.nonzero(mask)[0]
                for pos_i in hit_pos:
                    t = int(t_idx[pos_i])
                    d_str = str(ts_arr[t])
                    g_i = date_to_gidx.get(d_str)
                    if g_i is None or g_i < 200 or (g_i % mr_rebal_step != 0):
                        continue
                    phys_sig = max(float(bs_arr[t]), 0.008)
                    sc = (1.0 / max(float(v_cur[pos_i]), 0.10)) * (1.0 + min(float(r6[pos_i]), 0.50))
                    date_to_mr_cands[d_str].append((sc, sym, t, float(c_cur[pos_i]), phys_sig, float(vs_cur[pos_i])))
            else:
                c_prev = closes[t_idx - k_lb]
                valid_px = np.isfinite(c_cur) & np.isfinite(c_prev) & (c_cur >= min_price) & (c_prev > 0.0)
                if not np.any(valid_px):
                    continue
                r_k = np.zeros_like(c_cur, dtype=np.float64)
                r_k[valid_px] = (c_cur[valid_px] / c_prev[valid_px]) - 1.0
                min_drop = -0.04 if mr_mode == "mkt-dip" else -0.03
                mask = (
                    valid_px
                    & (c_cur > sma200[t_idx])
                    & (v_cur >= mr_min_v)
                    & (v_cur <= mr_max_v)
                    & (~sp60[t_idx])
                    & (r_k <= min_drop)
                )
                hit_pos = np.nonzero(mask)[0]
                for pos_i in hit_pos:
                    t = int(t_idx[pos_i])
                    d_str = str(ts_arr[t])
                    g_i = date_to_gidx.get(d_str)
                    if g_i is None or g_i < k_lb:
                        continue
                    if mr_rebal_step > 1 and (g_i % mr_rebal_step != 0):
                        continue
                    if mr_mode == "mkt-dip":
                        if float(mkt_rk[g_i]) > mr_mkt_dip:
                            continue
                        drop_val = -float(r_k[pos_i])
                    else:
                        beta_hat = float(kf_beta_filt[row_i_mr, g_i]) if kf_beta_filt is not None else 1.0
                        ex_ret = float(r_k[pos_i]) - beta_hat * float(mkt_rk[g_i])
                        if ex_ret >= 0.0:
                            continue
                        drop_val = -ex_ret
                    phys_sig = max(float(bs_arr[t]), 0.01)
                    mr_z = drop_val / (phys_sig * sqrt_k)
                    if mr_z < mr_z_min:
                        continue
                    date_to_mr_cands[d_str].append((mr_z, sym, t, float(c_cur[pos_i]), phys_sig, float(vs_cur[pos_i])))

    open_positions = []
    closed_trades = []
    equity_curve = []
    # (sym, direction) -> last SL exit global date index (Layer 6 cooldown)
    last_sl_gidx = {}
    skip_stats = Counter()
    last_active_g_idx = 0

    for g_idx, current_date in enumerate(sorted_dates):
        if start_date and current_date < start_date:
            continue
        if end_date and current_date > end_date:
            break
        last_active_g_idx = g_idx
        # 1. Process exits scheduled on or before current_date
        remaining_open = []
        for pos in open_positions:
            if current_date >= pos["exit_date"]:
                exit_price = pos["exit_price"]
                shares = pos["shares"]
                direction = pos["direction"]
                entry_price = pos["entry_price"]

                if apply_fees:
                    fee_cost = compute_alpaca_fees_and_costs(
                        shares=shares,
                        entry_price=entry_price,
                        exit_price=exit_price,
                        direction=direction,
                        slippage_bps=slippage_bps,
                    )["total_cost"]
                else:
                    fee_cost = 0.0

                gross_pnl = shares * (exit_price - entry_price) * direction
                net_pnl = gross_pnl - fee_cost
                realized_capital += net_pnl

                pos["net_pnl"] = net_pnl
                pos["gross_pnl"] = gross_pnl
                pos["fees"] = fee_cost
                closed_trades.append(pos)

                if pos["exit_reason"] == "SL" and reentry_cooldown > 0:
                    last_sl_gidx[(pos["sym"], direction)] = g_idx
            else:
                remaining_open.append(pos)
        open_positions = remaining_open

        # 2. Compute daily Mark-to-Market equity, exposure, heat, and drawdown state
        unrealized_pnl = 0.0
        gross_long_val = 0.0
        gross_short_val = 0.0
        open_heat_dollars = 0.0
        sector_gross = defaultdict(float)
        sector_net = defaultdict(float)

        for pos in open_positions:
            row_i = sym_to_row[pos["sym"]]
            cur_px = close_mat[row_i, g_idx]
            if not np.isfinite(cur_px) or cur_px <= 0.0:
                cur_px = pos["entry_price"]
            sh = pos["shares"]
            d = pos["direction"]
            notional = sh * cur_px
            unrealized_pnl += sh * (cur_px - pos["entry_price"]) * d
            if d == 1:
                gross_long_val += notional
            else:
                gross_short_val += notional
            open_heat_dollars += pos["risk_dollars"]
            sec = sector_map.get(pos["sym"])
            if sec:
                sector_gross[sec] += notional
                sector_net[sec] += d * notional

        mtm_equity = realized_capital + unrealized_pnl
        if mtm_equity <= 0.0:
            equity_curve.append((current_date, 0.0, realized_capital, len(open_positions), 0.0, 0.0, 0.0, 100.0, 0.35))
            break

        # 2B. Idle-Cash Treasury Sweep (SGOV/BIL proxy): accrue daily risk-free yield strictly on positive uninvested cash
        if cash_yield_mode != "off":
            idle_cash = max(0.0, mtm_equity - (gross_long_val + gross_short_val))
            if idle_cash > 0.0:
                ann_rf = get_annual_cash_yield(current_date, cash_yield_mode, cash_yield_rate)
                if ann_rf > 0.0:
                    daily_carry = idle_cash * (ann_rf / 252.0)
                    realized_capital += daily_carry
                    mtm_equity += daily_carry
                    total_cash_yield += daily_carry

        if mtm_equity > peak_mtm:
            peak_mtm = mtm_equity
        cur_dd_pct = ((peak_mtm - mtm_equity) / peak_mtm) * 100.0 if peak_mtm > 0.0 else 0.0
        ema20_mtm = (ema_alpha * mtm_equity) + ((1.0 - ema_alpha) * ema20_mtm)

        # Layer 5: Drawdown Circuit Breaker state
        dd_risk_mult = 1.0
        eff_max_concurrent = max_concurrent
        if enable_dd_breaker:
            if cur_dd_pct >= dd_tier2_pct:
                dd_freeze_reversals = True
            elif dd_freeze_reversals and mtm_equity > ema20_mtm:
                dd_freeze_reversals = False

            if dd_freeze_reversals:
                dd_risk_mult = 0.25
                eff_max_concurrent = min(max_concurrent, 10)
            elif cur_dd_pct >= dd_tier1_pct:
                dd_risk_mult = 0.50
                eff_max_concurrent = min(max_concurrent, 12)

        # Layer 5: Macro Regime Volatility Throttle & Bear-Tape Flags (always computed causally)
        mkt_below_sma200 = bool(mkt_index[g_idx] < mkt_sma200[g_idx]) or (
            bool(kf_llt_bear_mask[g_idx]) if kf_llt_bear_mask is not None else False
        )
        mkt_below_sma50_neg = bool(mkt_index[g_idx] < mkt_sma50[g_idx] and mkt_ret20[g_idx] < 0.0)
        mkt_below_sma200_neg = bool(mkt_below_sma200 and mkt_ret20[g_idx] < 0.0)
        if enable_regime_overlay:
            l_regime = float(np.clip(0.15 / max(mkt_vol20[g_idx], 0.05), 0.35, 1.00))
            bear_tape = mkt_below_sma200
        else:
            l_regime = 1.0
            bear_tape = False

        sizing_capital = max(mtm_equity, 0.10 * float(initial_capital)) if compound else float(initial_capital)
        total_open_val = gross_long_val + gross_short_val
        gross_pct = (total_open_val / max(mtm_equity, 1.0)) * 100.0
        net_pct = ((gross_long_val - gross_short_val) / max(mtm_equity, 1.0)) * 100.0
        heat_pct = (open_heat_dollars / max(mtm_equity, 1.0)) * 100.0

        mom_min_gidx = 260 if mom_mode != "6-1-sharpe" else 140
        is_mom_rebalance_day = (
            enable_momentum_sleeve
            and g_idx >= mom_min_gidx
            and (g_idx % max(int(mom_rebalance_days), 1) == 0)
            and (not mkt_below_sma200)
            and (not dd_freeze_reversals)
        )
        has_pde_cands = current_date in date_to_signals
        has_mr_cands = (
            enable_mr_sleeve
            and (current_date in date_to_mr_cands)
            and (True if mr_mode == "mkt-dip" else (not mkt_below_sma200))
            and (not dd_freeze_reversals)
        )

        if len(open_positions) >= eff_max_concurrent or (not has_pde_cands and not is_mom_rebalance_day and not has_mr_cands):
            equity_curve.append((current_date, mtm_equity, realized_capital, len(open_positions), gross_pct, net_pct, heat_pct, cur_dd_pct, l_regime))
            continue

        # 3. Evaluate all bar-t PDE candidates strictly causally
        cands = date_to_signals[current_date] if has_pde_cands else []
        evaluated = []
        open_syms = {p["sym"] for p in open_positions}

        for sym, t, sig_info in cands:
            if sym in open_syms:
                continue

            sdata = active_symbols_dict[sym]
            direction = sig_info["direction"]

            # Causal Macro Short Regime Gate (prevents shorting secular bull tapes)
            if direction == -1:
                if short_regime == "bear-sma200" and not mkt_below_sma200:
                    skip_stats["short_regime_gate"] += 1
                    continue
                if short_regime == "bear-sma50" and not mkt_below_sma50_neg:
                    skip_stats["short_regime_gate"] += 1
                    continue

            reason = sig_info.get("reason", "CONTINUATION")
            if reason_mode == "reversal-only" and reason != "REVERSAL":
                skip_stats["reason_filter"] += 1
                continue
            if reason_mode == "continuation-only" and reason != "CONTINUATION":
                skip_stats["reason_filter"] += 1
                continue

            best_fil = sig_info.get("best_filter", PLAY_HYPERBOLIC_GENERAL_FILTER)
            confirmed_fils = sig_info.get("confirmed_filters")
            if require_filters:
                if confirmed_fils is not None:
                    if not any(rf in confirmed_fils for rf in require_filters):
                        skip_stats["require_filter_gate"] += 1
                        continue
                elif best_fil not in require_filters:
                    skip_stats["require_filter_gate"] += 1
                    continue

            pde_confirmed = bool(sig_info.get("pde_confirmed", False))

            # Layer 6: Stop-out re-entry cooldown
            if reentry_cooldown > 0:
                prev_sl = last_sl_gidx.get((sym, direction))
                if prev_sl is not None and (g_idx - prev_sl) < reentry_cooldown:
                    skip_stats["cooldown"] += 1
                    continue

            dec_price = float(sdata["closes"][t])
            if not np.isfinite(dec_price) or dec_price <= 0.0 or dec_price < min_price:
                continue
            if split_mask_map[sym][t]:
                skip_stats["trailing_split_guard"] += 1
                continue
            sym_eff_vol = float(kf_sv_vol_map[sym][t]) if (kf_sv_vol_map is not None and sym in kf_sv_vol_map) else float(sdata["vol20"][t])
            if max_stock_vol > 0.0 and sym_eff_vol > max_stock_vol:
                skip_stats["max_stock_vol_cap"] += 1
                continue
            if direction == 1 and reason == "REVERSAL":
                if long_rev_bear_gate == "sma200-neg20" and mkt_below_sma200_neg:
                    skip_stats["long_rev_bear_gate"] += 1
                    continue
                if long_rev_bear_gate == "sma200" and mkt_below_sma200:
                    skip_stats["long_rev_bear_gate"] += 1
                    continue

            # Layer 2: Strictly causal baseline walk-forward eligibility at current_date
            l2_risk_mult = 1.0
            l2_e_bayes = 0.0
            l2_pf = 1.0
            l2_tier = "OFF"
            if layer2_mode in ("causal", "prescreen"):
                l2_st = compute_layer2_state_by_date(
                    sdata.get("baseline_events", []),
                    up_to_date=current_date,
                    direction_filter=(direction if directional_layer2 else None),
                    allow_cold_start=allow_cold_start,
                    min_pf=l2_min_pf,
                )
                l2_tier = l2_st["tier"]
                l2_e_bayes = l2_st["e_bayes"]
                l2_pf = l2_st["pf"]
                if not l2_st["eligible"]:
                    skip_stats["l2_cold_start_blocked" if l2_tier == "COLD_START_BLOCKED" else "l2_probation"] += 1
                    continue
                if l2_st["require_pde"] and not pde_confirmed:
                    skip_stats["l2_cold_start_no_pde"] += 1
                    continue
                l2_risk_mult = l2_st["risk_mult"]

            # Layer 5: DD Tier 2 restricts entries to PDE-confirmed or High-Conviction setups until equity > EMA20
            if dd_freeze_reversals and not pde_confirmed and l2_pf < LAYER2_HIGH_CONV_PF:
                skip_stats["dd_tier2_quality_gate"] += 1
                continue

            # Layer 5: Bear-Tape LONG REVERSAL Gate
            if bear_tape and direction == 1 and reason == "REVERSAL":
                if not pde_confirmed and l2_pf < LAYER2_HIGH_CONV_PF:
                    skip_stats["bear_tape_rev_gate"] += 1
                    continue

            x_min_val = sig_info["x_min"]
            x_max_val = sig_info["x_max"]
            delta = sig_info["delta"]
            mu = sig_info["mu"]
            sigma = sig_info["sigma"]
            phys_sigma = float(base_sigma_map[sym][t]) if (sym in base_sigma_map and base_sigma_map[sym][t] > 0.0) else sigma
            r_sq = sig_info["r_sq"]
            window_size = sig_info["window_size"]

            if min_window_size > 0 and window_size < min_window_size:
                skip_stats["min_window_size_gate"] += 1
                continue
            if min_horizon_vol > 0.0 and (phys_sigma * math.sqrt(max(float(window_size), 1.0))) < min_horizon_vol:
                skip_stats["min_horizon_vol_gate"] += 1
                continue

            has_tstate = (transform_mode == "continuous") and bool(sig_info.get("has_transform_state", False))
            stability_mult = 1.0
            tail_throttle = 1.0
            coeff_drift = 0.0
            z_pred = 0.0
            weyl_c = 0.0
            bin_confirms = int(sig_info.get("binary_confirmations", 0))
            abs_filter_votes = int(sig_info.get("abs_filter_signal_sum", bin_confirms))

            mnig4f_risk_mult = 1.0
            mnig4f_score_bonus = 0.0
            mnig4f_rescued = False
            if has_tstate:
                coeff_drift = float(sig_info.get("coeff_drift", 0.0))
                tail_risk_idx = float(sig_info.get("tail_risk_index", 0.0))
                pred_ret = float(sig_info.get("pred_return", 0.0))
                weyl_c = float(weyl_centered_map.get((sym, t), 0.0))
                z_pred = (direction * pred_ret) / max(phys_sigma, 1e-4) if np.isfinite(phys_sigma) else 0.0

                if r_sq < min_r2 or coeff_drift > max_coeff_drift:
                    continue
                if z_pred < min_pred_z:
                    continue

                if mnig4f_mode != "off" and mnig4f_engine is not None:
                    # Evaluate 4-factor MNIG only for signals passing min_filter_votes (or eligible for rescue)
                    votes_ok = (not require_binary_confirm) or (abs_filter_votes >= max(int(min_filter_votes), 1))
                    rescue_eligible = (
                        mnig4f_mode == "tilt-rescue"
                        and direction == 1
                        and (not votes_ok)
                        and abs_filter_votes >= max(int(min_filter_votes) - 2, 3)
                    )
                    if not votes_ok and not rescue_eligible:
                        skip_stats["min_filter_votes_gate"] += 1
                        continue
                    allow_4f, m4f_mult, m4f_bonus, can_rescue, _tag_4f = mnig4f_engine.assess_candidate(
                        sym, g_idx, direction, mnig4f_mode, mnig4f_high_mult, mnig4f_low_mult
                    )
                    if not votes_ok:
                        if can_rescue:
                            mnig4f_rescued = True
                            mnig4f_risk_mult = mnig4f_low_mult
                            mnig4f_score_bonus = 0.0
                        else:
                            skip_stats["min_filter_votes_gate"] += 1
                            continue
                    else:
                        if not allow_4f:
                            skip_stats["mnig4f_regime_gate"] += 1
                            continue
                        mnig4f_risk_mult = m4f_mult
                        mnig4f_score_bonus = m4f_bonus
                else:
                    if require_binary_confirm and abs_filter_votes < max(int(min_filter_votes), 1):
                        skip_stats["min_filter_votes_gate"] += 1
                        continue

                if ach_osc_mode != "off" and ach_osc_engine is not None:
                    allow_ach, ach_mult, ach_bonus, _tag_ach = ach_osc_engine.assess_candidate(
                        sym, t, direction, ach_osc_mode, ach_osc_vol_max, ach_osc_rsi_max
                    )
                    if not allow_ach:
                        skip_stats["ach_osc_vol_gate"] += 1
                        continue
                    mnig4f_risk_mult *= ach_mult
                    mnig4f_score_bonus += ach_bonus

                if enable_volume_gate and sym in volume_gate_map:
                    lmsw_arr, vw_div_arr = volume_gate_map[sym]
                    lmsw_v = float(lmsw_arr[t])
                    vw_v = float(vw_div_arr[t])
                    if np.isfinite(lmsw_v) and np.isfinite(vw_v):
                        if not ((direction * lmsw_v > 0.0) or (direction * vw_v > 0.0)):
                            skip_stats["volume_gate"] += 1
                            continue

                stability_mult = 1.0 / (1.0 + 0.15 * min(coeff_drift, 10.0))
                tail_throttle = max(0.85, 1.0 - 0.20 * tail_risk_idx)

            v_bar = 0.0
            a_bar = 0.0
            if sym in kinematics_map:
                vel_arr, acc_arr = kinematics_map[sym]
                v_bar = float(vel_arr[t]) if np.isfinite(vel_arr[t]) else 0.0
                a_bar = float(acc_arr[t]) if np.isfinite(acc_arr[t]) else 0.0
            mean_px = float(sma60_map[sym][t]) if sym in sma60_map else dec_price

            tp_price, sl_raw = compute_barriers(
                direction,
                dec_price,
                x_min_val,
                x_max_val,
                delta,
                mu=mu,
                window_size=window_size,
                apply_drift_shift=drift_barriers,
                barrier_mode=barrier_mode,
                vol_blend_alpha=vol_blend_alpha,
                m7_k_tp=m7_k_tp,
                m7_min_rr=DEFAULT_M7_MIN_RR,
                sigma=phys_sigma,
                mean_price=mean_px,
                reason=reason,
                velocity=v_bar,
                acceleration=a_bar,
            )
            if tp_price is None or sl_raw is None:
                continue

            # Stage 1 (Inflection Gate) & Stage 2 (Bounded Kinematic SL Cushion) for REVERSAL setups
            sl_price = sl_raw
            if enable_reversal_kinematics and reason == "REVERSAL":
                v_val = v_bar
                a_val = a_bar
                base_sl_dist = abs(dec_price - sl_raw)
                overshoot_c = 0.0
                if (direction * v_val < 0.0) and (direction * a_val > 0.0) and abs(a_val) > 1e-12:
                    tau_star = abs(v_val) / abs(a_val)
                    if (tau_star / max(float(window_size), 1.0)) > REVERSAL_MAX_TURNAROUND_RATIO:
                        skip_stats["rev_inflection_gate"] += 1
                        continue
                    overshoot_c = min(
                        (v_val * v_val) / (2.0 * abs(a_val)),
                        REVERSAL_MAX_OVERSHOOT_SL_RATIO * base_sl_dist,
                    )
                beta_sl_eff = REVERSAL_SL_CUSHION_FRAC
                if has_tstate:
                    beta_sl_eff += min(0.15, CONTINUOUS_TAIL_RISK_SL_SCALE * float(sig_info.get("tail_risk_index", 0.0)))
                    if float(sig_info.get("spectral_centroid", 0.0)) > CONTINUOUS_HIGH_FREQ_NU:
                        beta_sl_eff = min(0.75, beta_sl_eff + 0.05)
                sl_price = sl_raw - direction * (beta_sl_eff * overshoot_c)
                if not np.isfinite(sl_price) or sl_price <= 0.0:
                    continue

            tp_dist = direction * (tp_price - dec_price)
            sl_dist = direction * (dec_price - sl_price)
            if sl_dist <= 0.0 or tp_dist <= 0.0 or (tp_dist / sl_dist) < MIN_RR_RATIO or (tp_dist / dec_price) < MIN_TP_PCT:
                continue

            entry_price = float(sdata["opens"][t + 1])
            if not np.isfinite(entry_price) or entry_price <= 0.0:
                continue
            if is_split_discontinuity(dec_price, entry_price, float(sdata["highs"][t + 1]), float(sdata["lows"][t + 1])):
                continue

            # Layer 6 / Sec 3 Rules 1-2: Open-Inside-Channel & Gap-Past-Stop Abort
            open_tp_dist = direction * (tp_price - entry_price)
            open_sl_dist = direction * (entry_price - sl_price)
            if open_sl_dist <= 0.0 or open_tp_dist <= 0.0:
                skip_stats["gap_past_barrier"] += 1
                continue

            # Layer 4: Dual Volatility-Parity + Stop-Risk + Notional Position Sizing
            eff_risk_pct = risk_pct * l2_risk_mult * dd_risk_mult * (tail_throttle if has_tstate else 1.0) * mnig4f_risk_mult
            q_stop = (sizing_capital * eff_risk_pct) / max(sl_dist, open_sl_dist)

            if enable_vol_target:
                sym_vol20 = max(sym_eff_vol, DEFAULT_VOL_FLOOR)
                vol_weight = (target_vol / math.sqrt(max(vol_m_eff, 1.0))) / sym_vol20
                q_vol = (vol_weight * sizing_capital) / max(dec_price, entry_price)
            else:
                q_vol = float("inf")

            q_cap = (sizing_capital * max_position_pct) / max(dec_price, entry_price)
            shares = float(math.floor(l_regime * min(q_stop, q_vol, q_cap)))
            if shares < 1.0:
                skip_stats["size_below_1_share"] += 1
                continue

            if apply_fees:
                pos_fee = compute_alpaca_fees_and_costs(
                    shares, dec_price, tp_price, direction, slippage_bps=slippage_bps
                )
                unit_fee = compute_alpaca_fees_and_costs(
                    1.0, dec_price, tp_price, direction, slippage_bps=slippage_bps
                )
                if delta < max(unit_fee["per_share_cost"], pos_fee["per_share_cost"]):
                    skip_stats["delta_lt_fees"] += 1
                    continue

            # Layer 3: Cross-Sectional Composite Conviction Score S_i(t) (PortfolioContruction.md Sec 4)
            w_fil = FILTER_FAMILY_WEIGHTS.get(best_fil, 1.0)
            r2_ref = float(sig_info.get("max_r_sq", r_sq))
            z_r2 = float(np.clip((r2_ref - 0.95) / 0.05, 0.0, 1.0)) if r2_ref >= 0.95 else float(np.clip(r2_ref * 0.5, 0.0, 0.5))
            z_pred_norm = float(np.clip(z_pred, -0.5, 2.0)) / 2.0
            z_stab = 1.0 / (1.0 + coeff_drift)
            z_wf = float(np.clip(l2_e_bayes / 0.30, 0.0, 1.0)) if layer2_mode != "off" else 0.5
            z_weyl = float(np.clip(direction * weyl_c, -1.0, 1.0))
            composite_score = w_fil * (
                0.30 * z_r2 + 0.25 * z_pred_norm + 0.20 * z_stab + 0.15 * z_wf + 0.10 * z_weyl
            ) + mnig4f_score_bonus

            rr_ratio = open_tp_dist / open_sl_dist
            evaluated.append({
                "sym": sym,
                "t": t,
                "direction": direction,
                "reason": reason,
                "best_filter": best_fil,
                "pde_confirmed": pde_confirmed,
                "l2_tier": l2_tier,
                "signal_sum": sig_info["signal_sum"],
                "entry_price": entry_price,
                "tp_price": tp_price,
                "sl_price": sl_price,
                "shares": shares,
                "risk_dollars": shares * open_sl_dist,
                "open_sl_dist": open_sl_dist,
                "window_size": window_size,
                "rr_ratio": rr_ratio,
                "score": composite_score,
                "r_sq": r_sq,
                "coeff_drift": coeff_drift,
                "vol20": sym_eff_vol,
                "rank_key": (composite_score, bin_confirms, rr_ratio),
            })

        if not evaluated and not is_mom_rebalance_day and not has_mr_cands:
            equity_curve.append((current_date, mtm_equity, realized_capital, len(open_positions), gross_pct, net_pct, heat_pct, cur_dd_pct, l_regime))
            continue

        # Rank cross-sectionally by Composite Conviction Score S_i(t)
        evaluated.sort(key=lambda x: x["rank_key"], reverse=True)

        max_portfolio_notional = sizing_capital * portfolio_leverage_cap
        max_heat_dollars = sizing_capital * max_portfolio_heat if max_portfolio_heat > 0 else float("inf")
        max_net_dollars = sizing_capital * max_net_exposure if max_net_exposure > 0 else float("inf")
        admitted_today = 0

        for cand in evaluated:
            if len(open_positions) >= eff_max_concurrent:
                skip_stats["max_concurrent"] += 1
                break
            if max_daily_entries > 0 and admitted_today >= max_daily_entries:
                skip_stats["daily_entry_cap"] += 1
                break

            sym = cand["sym"]
            if sym in open_syms:
                continue

            d = cand["direction"]
            shares = cand["shares"]
            entry_price = cand["entry_price"]
            pos_cost = shares * entry_price

            # Portfolio gross leverage cap
            if total_open_val + pos_cost > max_portfolio_notional:
                skip_stats["leverage_cap"] += 1
                continue

            # Layer 3: Concurrent stop-risk heat ceiling (trim shares if partial room remains)
            cand_risk = cand["risk_dollars"]
            if open_heat_dollars + cand_risk > max_heat_dollars:
                rem_heat = max_heat_dollars - open_heat_dollars
                trimmed_sh = float(math.floor(rem_heat / max(cand["open_sl_dist"], 1e-6)))
                if trimmed_sh < 1.0 or (trimmed_sh / shares) < 0.25:
                    skip_stats["heat_cap"] += 1
                    continue
                shares = trimmed_sh
                pos_cost = shares * entry_price
                cand_risk = shares * cand["open_sl_dist"]

            # Layer 5: Dynamic net-exposure band |GrossLong - GrossShort| <= max_net_exposure * E_t
            cur_net = gross_long_val - gross_short_val
            new_net = cur_net + (d * pos_cost)
            if abs(new_net) > max_net_dollars and abs(new_net) > abs(cur_net):
                skip_stats["net_exposure_cap"] += 1
                continue

            # Layer 5: Optional GICS Sector Gross & Net Concentration Caps
            sec = sector_map.get(sym)
            if sec:
                if max_sector_gross > 0 and (sector_gross[sec] + pos_cost) > (sizing_capital * max_sector_gross):
                    skip_stats["sector_gross_cap"] += 1
                    continue
                new_sec_net = sector_net[sec] + d * pos_cost
                if max_sector_net > 0 and abs(new_sec_net) > (sizing_capital * max_sector_net) and abs(new_sec_net) > abs(sector_net[sec]):
                    skip_stats["sector_net_cap"] += 1
                    continue

            # Layer 5: Strictly Causal 60-Day Pairwise Return Correlation Cluster Throttling
            if enable_corr_throttle and max_corr_cluster > 0 and open_positions:
                corr_cnt = count_correlated_open_positions(
                    cand_row=sym_to_row[sym],
                    cand_dir=d,
                    open_positions=open_positions,
                    sym_to_row=sym_to_row,
                    ret_mat=ret_mat,
                    g_idx=g_idx,
                    corr_window=corr_window,
                    corr_threshold=corr_threshold,
                )
                if corr_cnt >= max_corr_cluster:
                    skip_stats["corr_cluster_cap"] += 1
                    continue

            t = cand["t"]
            sdata = active_symbols_dict[sym]
            timeout_bars = (
                cand["window_size"]
                if timeout_horizon == "w"
                else (
                    2 * cand["window_size"]
                    if timeout_horizon == "2w"
                    else (
                        3 * cand["window_size"]
                        if timeout_horizon == "3w"
                        else (4 * cand["window_size"] if timeout_horizon == "4w" else None)
                    )
                )
            )
            exit_idx, exit_price, exit_reason, hold_bars = simulate_trade_path(
                sdata, t, d, cand["tp_price"], cand["sl_price"], timeout_bars=timeout_bars
            )

            open_positions.append({
                "sym": sym,
                "sleeve": "PDE",
                "entry_date": str(sdata["timestamps"][t + 1]),
                "t_entry": t + 1,
                "exit_idx": exit_idx,
                "exit_date": str(sdata["timestamps"][exit_idx]),
                "direction": d,
                "reason": cand["reason"],
                "best_filter": cand["best_filter"],
                "l2_tier": cand["l2_tier"],
                "signal_sum": cand["signal_sum"],
                "entry_price": entry_price,
                "tp_price": cand["tp_price"],
                "sl_price": cand["sl_price"],
                "shares": shares,
                "risk_dollars": cand_risk,
                "exit_price": exit_price,
                "exit_reason": exit_reason,
                "hold_bars": hold_bars,
                "rr_ratio": cand["rr_ratio"],
                "score": cand["score"],
                "r_sq": cand["r_sq"],
                "coeff_drift": cand["coeff_drift"],
                "vol20": cand["vol20"],
                "regime_mult": l_regime,
            })
            open_syms.add(sym)
            total_open_val += pos_cost
            if d == 1:
                gross_long_val += pos_cost
            else:
                gross_short_val += pos_cost
            open_heat_dollars += cand_risk
            if sec:
                sector_gross[sec] += pos_cost
                sector_net[sec] += d * pos_cost
            admitted_today += 1

        # 3B. Orthogonal Cross-Sectional Risk-Adjusted Momentum Sleeve (strictly causal, monthly rebalance)
        if is_mom_rebalance_day and len(open_positions) < eff_max_concurrent and mom_top_k > 0 and mom_alloc > 0.0:
            mom_open_cnt = sum(1 for p in open_positions if p.get("sleeve") == "MOMENTUM")
            mom_open_val = sum(
                p["shares"] * (
                    float(close_mat[sym_to_row[p["sym"]], g_idx])
                    if np.isfinite(close_mat[sym_to_row[p["sym"]], g_idx]) and close_mat[sym_to_row[p["sym"]], g_idx] > 0.0
                    else p["entry_price"]
                )
                for p in open_positions
                if p.get("sleeve") == "MOMENTUM"
            )
            mom_budget = sizing_capital * mom_alloc
            slots_avail = min(mom_top_k - mom_open_cnt, eff_max_concurrent - len(open_positions))
            if slots_avail > 0 and mom_open_val < mom_budget:
                mom_lb = 126 if mom_mode == "6-1-sharpe" else 252
                mom_max_v = min(max_stock_vol, 0.50) if max_stock_vol > 0.0 else 0.50
                mom_cands = []
                for sym, sdata in symbols_dict.items():
                    if sym in open_syms:
                        continue
                    t = sdata["ts_to_idx"].get(current_date)
                    if t is None or t < mom_lb or t + 1 >= sdata["n"]:
                        continue
                    if reentry_cooldown > 0:
                        prev_sl = last_sl_gidx.get((sym, 1))
                        if prev_sl is not None and (g_idx - prev_sl) < reentry_cooldown:
                            continue
                    if mom_split260_map[sym][t]:
                        continue
                    dec_price = float(sdata["closes"][t])
                    if not np.isfinite(dec_price) or dec_price < min_price:
                        continue
                    sym_vol20 = float(kf_sv_vol_map[sym][t]) if (kf_sv_vol_map is not None and sym in kf_sv_vol_map) else float(sdata["vol20"][t])
                    # Exclude buyout/merger-arb vol-pins (< 15%) and extreme distressed tails (> 50%)
                    if sym_vol20 < 0.15 or sym_vol20 > mom_max_v:
                        continue
                    if dec_price <= float(mom_sma200_map[sym][t]):
                        continue
                    c_21 = float(sdata["closes"][t - 21])
                    c_lb = float(sdata["closes"][t - mom_lb])
                    if c_21 <= 0.0 or c_lb <= 0.0:
                        continue
                    r_mom = (c_21 / c_lb) - 1.0
                    if r_mom <= 0.05:
                        continue
                    phys_sig = float(mom_bs_map[sym][t])
                    if mom_mode == "12-1-raw":
                        mom_score = r_mom
                    elif mom_mode == "52w-high":
                        hi252 = float(np.max(sdata["closes"][t - 252 : t + 1]))
                        if hi252 <= 0.0:
                            continue
                        mom_score = 0.5 * (dec_price / hi252) + 0.5 * min(r_mom, 2.0)
                    else:
                        vol60_ann = max(phys_sig * math.sqrt(252.0), 0.15)
                        mom_score = r_mom / vol60_ann
                    mom_cands.append((mom_score, sym, t, dec_price, phys_sig, sym_vol20))

                mom_cands.sort(key=lambda x: x[0], reverse=True)
                mom_admitted = 0
                per_mom_notional = sizing_capital * (mom_alloc / max(float(mom_top_k), 1.0))
                for mom_score, sym, t, dec_price, phys_sig, sym_vol20 in mom_cands:
                    if mom_admitted >= slots_avail or len(open_positions) >= eff_max_concurrent:
                        break
                    sdata = symbols_dict[sym]
                    entry_price = float(sdata["opens"][t + 1])
                    if not np.isfinite(entry_price) or entry_price <= 0.0:
                        continue
                    if is_split_discontinuity(dec_price, entry_price, float(sdata["highs"][t + 1]), float(sdata["lows"][t + 1])):
                        continue
                    sl_pct = float(np.clip(2.5 * max(phys_sig, 0.01) * math.sqrt(float(mom_rebalance_days)), 0.08, 0.20))
                    sl_price = dec_price * (1.0 - sl_pct)
                    # Let momentum trends run uncapped until protective SL or rebalance timeout
                    tp_price = dec_price * 5.0
                    open_sl_dist = entry_price - sl_price
                    open_tp_dist = tp_price - entry_price
                    if open_sl_dist <= 0.0 or open_tp_dist <= 0.0:
                        continue

                    eff_mom_risk = risk_pct * 0.50 * dd_risk_mult
                    q_stop = (sizing_capital * eff_mom_risk) / max(dec_price - sl_price, open_sl_dist)
                    if enable_vol_target:
                        q_vol = ((target_vol / math.sqrt(max(vol_m_eff, 1.0))) / max(sym_vol20, DEFAULT_VOL_FLOOR)) * sizing_capital / max(dec_price, entry_price)
                    else:
                        q_vol = float("inf")
                    q_cap = min(per_mom_notional, max(mom_budget - mom_open_val, 0.0)) / max(dec_price, entry_price)
                    shares = float(math.floor(l_regime * min(q_stop, q_vol, q_cap)))
                    if shares < 1.0:
                        continue

                    pos_cost = shares * entry_price
                    if total_open_val + pos_cost > max_portfolio_notional:
                        continue
                    cand_risk = shares * open_sl_dist
                    if open_heat_dollars + cand_risk > max_heat_dollars:
                        continue
                    cur_net = gross_long_val - gross_short_val
                    new_net = cur_net + pos_cost
                    if abs(new_net) > max_net_dollars and abs(new_net) > abs(cur_net):
                        continue
                    sec = sector_map.get(sym)
                    if sec:
                        if max_sector_gross > 0 and (sector_gross[sec] + pos_cost) > (sizing_capital * max_sector_gross):
                            continue
                        new_sec_net = sector_net[sec] + pos_cost
                        if max_sector_net > 0 and abs(new_sec_net) > (sizing_capital * max_sector_net) and abs(new_sec_net) > abs(sector_net[sec]):
                            continue
                    if enable_corr_throttle and max_corr_cluster > 0 and open_positions:
                        corr_cnt = count_correlated_open_positions(
                            cand_row=sym_to_row[sym],
                            cand_dir=1,
                            open_positions=open_positions,
                            sym_to_row=sym_to_row,
                            ret_mat=ret_mat,
                            g_idx=g_idx,
                            corr_window=corr_window,
                            corr_threshold=corr_threshold,
                        )
                        if corr_cnt >= max_corr_cluster:
                            continue

                    exit_idx, exit_price, exit_reason, hold_bars = simulate_trade_path(
                        sdata, t, 1, tp_price, sl_price, timeout_bars=int(mom_rebalance_days)
                    )
                    open_positions.append({
                        "sym": sym,
                        "sleeve": "MOMENTUM",
                        "entry_date": str(sdata["timestamps"][t + 1]),
                        "t_entry": t + 1,
                        "exit_idx": exit_idx,
                        "exit_date": str(sdata["timestamps"][exit_idx]),
                        "direction": 1,
                        "reason": "MOMENTUM_6_1",
                        "best_filter": "cs-momentum-6-1",
                        "l2_tier": "MOMENTUM",
                        "signal_sum": 0,
                        "entry_price": entry_price,
                        "tp_price": tp_price,
                        "sl_price": sl_price,
                        "shares": shares,
                        "risk_dollars": cand_risk,
                        "exit_price": exit_price,
                        "exit_reason": exit_reason,
                        "hold_bars": hold_bars,
                        "rr_ratio": open_tp_dist / open_sl_dist,
                        "score": mom_score,
                        "r_sq": 0.0,
                        "coeff_drift": 0.0,
                        "vol20": sym_vol20,
                        "regime_mult": l_regime,
                    })
                    open_syms.add(sym)
                    total_open_val += pos_cost
                    gross_long_val += pos_cost
                    mom_open_val += pos_cost
                    open_heat_dollars += cand_risk
                    if sec:
                        sector_gross[sec] += pos_cost
                        sector_net[sec] += pos_cost
                    mom_admitted += 1

        # 3C. Orthogonal Sleeve #3 (Defensive Low-Vol Quality / Market-Dip Reversal / Residual MR)
        if has_mr_cands and len(open_positions) < eff_max_concurrent and mr_top_k > 0 and mr_alloc > 0.0:
            slv3_label = "LOW_VOL" if mr_mode == "low-vol" else "MEAN_REV"
            mr_open_cnt = sum(1 for p in open_positions if p.get("sleeve") == slv3_label)
            mr_open_val = sum(
                p["shares"] * (
                    float(close_mat[sym_to_row[p["sym"]], g_idx])
                    if np.isfinite(close_mat[sym_to_row[p["sym"]], g_idx]) and close_mat[sym_to_row[p["sym"]], g_idx] > 0.0
                    else p["entry_price"]
                )
                for p in open_positions
                if p.get("sleeve") == slv3_label
            )
            mr_budget = sizing_capital * mr_alloc
            mr_slots_avail = min(mr_top_k - mr_open_cnt, eff_max_concurrent - len(open_positions))
            if mr_slots_avail > 0 and mr_open_val < mr_budget:
                mr_cands = sorted(date_to_mr_cands[current_date], key=lambda x: x[0], reverse=True)
                mr_admitted = 0
                per_mr_notional = sizing_capital * (mr_alloc / max(float(mr_top_k), 1.0))
                sqrt_mr_h = math.sqrt(float(max(int(mr_hold_days), 1)))
                for mr_z, sym, t, dec_price, phys_sig, sym_vol20 in mr_cands:
                    if mr_admitted >= mr_slots_avail or len(open_positions) >= eff_max_concurrent:
                        break
                    if sym in open_syms:
                        continue
                    if reentry_cooldown > 0:
                        prev_sl = last_sl_gidx.get((sym, 1))
                        if prev_sl is not None and (g_idx - prev_sl) < reentry_cooldown:
                            continue
                    sdata = symbols_dict[sym]
                    entry_price = float(sdata["opens"][t + 1])
                    if not np.isfinite(entry_price) or entry_price <= 0.0:
                        continue
                    if is_split_discontinuity(dec_price, entry_price, float(sdata["highs"][t + 1]), float(sdata["lows"][t + 1])):
                        continue

                    sig_h = max(phys_sig, 0.008) * sqrt_mr_h
                    if mr_mode == "low-vol":
                        # Defensive quality trends run uncapped until protective SL or bi-monthly rebalance
                        tp_price = dec_price * 5.0
                        sl_pct = float(np.clip(2.5 * sig_h, 0.06, 0.15))
                        sl_price = dec_price * (1.0 - sl_pct)
                        min_open_tp = 0.04
                    else:
                        tp_pct = float(np.clip(2.0 * sig_h, 0.05, 0.20))
                        sl_pct = float(np.clip(2.5 * sig_h, 0.06, 0.15))
                        tp_price = dec_price * (1.0 + tp_pct)
                        sl_price = dec_price * (1.0 - sl_pct)
                        min_open_tp = 0.03
                    open_sl_dist = entry_price - sl_price
                    open_tp_dist = tp_price - entry_price
                    if open_sl_dist <= 0.0 or open_tp_dist <= 0.0:
                        continue
                    if (open_tp_dist / entry_price) < min_open_tp:
                        continue

                    eff_mr_risk = risk_pct * 0.50 * dd_risk_mult
                    q_stop = (sizing_capital * eff_mr_risk) / max(dec_price - sl_price, open_sl_dist)
                    if enable_vol_target:
                        q_vol = ((target_vol / math.sqrt(max(vol_m_eff, 1.0))) / max(sym_vol20, DEFAULT_VOL_FLOOR)) * sizing_capital / max(dec_price, entry_price)
                    else:
                        q_vol = float("inf")
                    q_cap = min(per_mr_notional, max(mr_budget - mr_open_val, 0.0)) / max(dec_price, entry_price)
                    shares = float(math.floor(l_regime * min(q_stop, q_vol, q_cap)))
                    if shares < 1.0:
                        continue

                    pos_cost = shares * entry_price
                    if total_open_val + pos_cost > max_portfolio_notional:
                        continue
                    cand_risk = shares * open_sl_dist
                    if open_heat_dollars + cand_risk > max_heat_dollars:
                        continue
                    cur_net = gross_long_val - gross_short_val
                    new_net = cur_net + pos_cost
                    if abs(new_net) > max_net_dollars and abs(new_net) > abs(cur_net):
                        continue
                    sec = sector_map.get(sym)
                    if sec:
                        if max_sector_gross > 0 and (sector_gross[sec] + pos_cost) > (sizing_capital * max_sector_gross):
                            continue
                        new_sec_net = sector_net[sec] + pos_cost
                        if max_sector_net > 0 and abs(new_sec_net) > (sizing_capital * max_sector_net) and abs(new_sec_net) > abs(sector_net[sec]):
                            continue
                    if enable_corr_throttle and max_corr_cluster > 0 and open_positions:
                        corr_cnt = count_correlated_open_positions(
                            cand_row=sym_to_row[sym],
                            cand_dir=1,
                            open_positions=open_positions,
                            sym_to_row=sym_to_row,
                            ret_mat=ret_mat,
                            g_idx=g_idx,
                            corr_window=corr_window,
                            corr_threshold=corr_threshold,
                        )
                        if corr_cnt >= max_corr_cluster:
                            continue

                    exit_idx, exit_price, exit_reason, hold_bars = simulate_trade_path(
                        sdata, t, 1, tp_price, sl_price, timeout_bars=int(mr_hold_days)
                    )
                    open_positions.append({
                        "sym": sym,
                        "sleeve": slv3_label,
                        "entry_date": str(sdata["timestamps"][t + 1]),
                        "t_entry": t + 1,
                        "exit_idx": exit_idx,
                        "exit_date": str(sdata["timestamps"][exit_idx]),
                        "direction": 1,
                        "reason": f"LOW_VOL_{mr_hold_days}D" if mr_mode == "low-vol" else (f"RESID_MR_{mr_lookback}D" if mr_mode == "resid" else f"MKT_DIP_{mr_lookback}D"),
                        "best_filter": f"cs-low-vol-{mr_hold_days}d" if mr_mode == "low-vol" else f"cs-{mr_mode}-{mr_lookback}d",
                        "l2_tier": slv3_label,
                        "signal_sum": 0,
                        "entry_price": entry_price,
                        "tp_price": tp_price,
                        "sl_price": sl_price,
                        "shares": shares,
                        "risk_dollars": cand_risk,
                        "exit_price": exit_price,
                        "exit_reason": exit_reason,
                        "hold_bars": hold_bars,
                        "rr_ratio": open_tp_dist / open_sl_dist,
                        "score": mr_z,
                        "r_sq": 0.0,
                        "coeff_drift": 0.0,
                        "vol20": sym_vol20,
                        "regime_mult": l_regime,
                    })
                    open_syms.add(sym)
                    total_open_val += pos_cost
                    gross_long_val += pos_cost
                    mr_open_val += pos_cost
                    open_heat_dollars += cand_risk
                    if sec:
                        sector_gross[sec] += pos_cost
                        sector_net[sec] += pos_cost
                    mr_admitted += 1

        gross_pct = (total_open_val / max(mtm_equity, 1.0)) * 100.0
        net_pct = ((gross_long_val - gross_short_val) / max(mtm_equity, 1.0)) * 100.0
        heat_pct = (open_heat_dollars / max(mtm_equity, 1.0)) * 100.0
        equity_curve.append((current_date, mtm_equity, realized_capital, len(open_positions), gross_pct, net_pct, heat_pct, cur_dd_pct, l_regime))

    # Close any remaining open positions strictly at the last active period date (zero future leakage)
    last_active_date = sorted_dates[last_active_g_idx]
    for pos in open_positions:
        if pos["exit_date"] > last_active_date:
            row_i = sym_to_row[pos["sym"]]
            cur_px = close_mat[row_i, last_active_g_idx]
            exit_price = float(cur_px) if (np.isfinite(cur_px) and cur_px > 0.0) else pos["entry_price"]
            pos["exit_price"] = exit_price
            pos["exit_date"] = last_active_date
            pos["exit_reason"] = "END_OF_PERIOD"
        else:
            exit_price = pos["exit_price"]
        shares = pos["shares"]
        direction = pos["direction"]
        entry_price = pos["entry_price"]
        if apply_fees:
            fee_cost = compute_alpaca_fees_and_costs(
                shares=shares,
                entry_price=entry_price,
                exit_price=exit_price,
                direction=direction,
                slippage_bps=slippage_bps,
            )["total_cost"]
        else:
            fee_cost = 0.0
        gross_pnl = shares * (exit_price - entry_price) * direction
        net_pnl = gross_pnl - fee_cost
        realized_capital += net_pnl
        pos["net_pnl"] = net_pnl
        pos["gross_pnl"] = gross_pnl
        pos["fees"] = fee_cost
        closed_trades.append(pos)

    n_trades = len(closed_trades)
    wins = [tr for tr in closed_trades if tr["net_pnl"] > 0]
    losses = [tr for tr in closed_trades if tr["net_pnl"] <= 0]
    tp_hits = [tr for tr in closed_trades if tr["exit_reason"] == "TP"]
    sl_hits = [tr for tr in closed_trades if tr["exit_reason"] == "SL"]
    timeouts = [tr for tr in closed_trades if "TIMEOUT" in tr["exit_reason"]]

    gross_profit = sum(tr["net_pnl"] for tr in wins)
    gross_loss = sum(abs(tr["net_pnl"]) for tr in losses)
    total_fees = sum(tr["fees"] for tr in closed_trades)
    net_pnl = realized_capital - initial_capital
    ret_pct = (net_pnl / initial_capital) * 100.0
    profit_factor = (gross_profit / gross_loss) if gross_loss > 0 else np.inf
    win_rate = (len(wins) / n_trades) * 100.0 if n_trades > 0 else 0.0
    tp_rate = (len(tp_hits) / n_trades) * 100.0 if n_trades > 0 else 0.0
    sl_rate = (len(sl_hits) / n_trades) * 100.0 if n_trades > 0 else 0.0
    avg_hold = float(np.mean([tr["hold_bars"] for tr in closed_trades])) if closed_trades else 0.0

    inst = compute_institutional_metrics(
        equity_curve=equity_curve,
        mkt_ret=mkt_ret,
        date_to_gidx=date_to_gidx,
        closed_trades=closed_trades,
        initial_capital=initial_capital,
    )

    return {
        "layer2_mode": layer2_mode,
        "barrier_mode": barrier_mode,
        "vol_blend_alpha": vol_blend_alpha,
        "m7_k_tp": m7_k_tp,
        "l2_prescreen_excluded": l2_prescreen_excluded,
        "symbols_active": len(active_symbols_dict),
        "max_position_pct": max_position_pct,
        "max_concurrent": max_concurrent,
        "max_daily_entries": max_daily_entries,
        "max_portfolio_heat": max_portfolio_heat,
        "portfolio_leverage_cap": portfolio_leverage_cap,
        "compound": compound,
        "apply_fees": apply_fees,
        "timeout_horizon": str(timeout_horizon),
        "trades": n_trades,
        "wins": len(wins),
        "tp_hits": len(tp_hits),
        "sl_hits": len(sl_hits),
        "timeouts": len(timeouts),
        "win_rate": win_rate,
        "tp_rate": tp_rate,
        "sl_rate": sl_rate,
        "profit_factor": profit_factor,
        "max_dd": inst.get("mtm_max_dd", 0.0),
        "net_pnl": net_pnl,
        "return_pct": ret_pct,
        "final_capital": realized_capital,
        "total_cash_yield": total_cash_yield,
        "total_fees": total_fees,
        "avg_hold": avg_hold,
        "inst": inst,
        "skip_stats": dict(skip_stats),
        "trades_list": closed_trades,
        "equity_curve": equity_curve,
    }


def parse_args():
    parser = argparse.ArgumentParser(
        description="Alpaca Daily Ensemble Shared-Capital Institutional Portfolio Backtester (Layers 2-6)"
    )
    parser.add_argument("--ensemble-dir", default="results/ensemble", help="Directory of ensemble CSVs.")
    parser.add_argument(
        "--filter-mode",
        default="all",
        help="Filter mode (used in binary mode): 'all' (Hyperbolic-Only 4), 'intersection', or a single filter.",
    )
    parser.add_argument(
        "--transform-mode",
        choices=("continuous", "binary"),
        default="continuous",
        help="Transform consumption mode: 'continuous' (default) or 'binary'.",
    )
    parser.add_argument(
        "--layer2-mode",
        choices=("causal", "prescreen", "off"),
        default="causal",
        help=(
            "Layer 2 baseline walk-forward eligibility mode: 'causal' (default, 100%% zero-hindsight bar-by-bar gating), "
            "'prescreen' (full-history baseline pre-screen + causal gate), or 'off'."
        ),
    )
    parser.add_argument("--l2-min-pf", type=float, default=DEFAULT_L2_MIN_PF, help="Layer 2 minimum exponentially decayed baseline Profit Factor (default: 1.00).")
    parser.add_argument("--enable-momentum-sleeve", action="store_true", default=DEFAULT_ENABLE_MOMENTUM_SLEEVE, help="Enable orthogonal Cross-Sectional 6-1 Risk-Adjusted Momentum sleeve (default: True).")
    parser.add_argument("--no-momentum-sleeve", dest="enable_momentum_sleeve", action="store_false", help="Disable orthogonal Cross-Sectional Momentum sleeve.")
    parser.add_argument("--mom-alloc", type=float, default=DEFAULT_MOM_ALLOC, help="Momentum sleeve max notional allocation fraction of equity (default: 0.35 = 35%%).")
    parser.add_argument("--mom-top-k", type=int, default=DEFAULT_MOM_TOP_K, help="Momentum sleeve max concurrent top-ranked positions (default: 10).")
    parser.add_argument("--mom-rebalance-days", type=int, default=DEFAULT_MOM_REBALANCE_DAYS, help="Momentum sleeve rebalance & time-stop cadence in trading days (default: 21 = monthly).")
    parser.add_argument("--mom-mode", choices=("6-1-sharpe", "12-1-raw", "52w-high"), default=DEFAULT_MOM_MODE, help="Momentum sleeve ranking formula: '6-1-sharpe' (default), '12-1-raw', or '52w-high'.")
    parser.add_argument("--enable-mr-sleeve", action="store_true", default=DEFAULT_ENABLE_MR_SLEEVE, help="Enable orthogonal Sleeve #3 (Monthly Residual Mean Reversion / Market-Dip / Low-Vol, default: True).")
    parser.add_argument("--no-mr-sleeve", dest="enable_mr_sleeve", action="store_false", help="Disable orthogonal Sleeve #3.")
    parser.add_argument("--mr-mode", choices=("resid", "mkt-dip", "low-vol"), default=DEFAULT_MR_MODE, help="Sleeve #3 mode: 'resid' (default, monthly 5d residual MR), 'mkt-dip' (5d<-2%% dip), or 'low-vol' (42d defensive quality).")
    parser.add_argument("--mr-alloc", type=float, default=DEFAULT_MR_ALLOC, help="Sleeve #3 max notional allocation fraction of equity (default: 0.25 = 25%%).")
    parser.add_argument("--mr-top-k", type=int, default=DEFAULT_MR_TOP_K, help="Sleeve #3 max concurrent positions (default: 5).")
    parser.add_argument("--mr-lookback", type=int, default=DEFAULT_MR_LOOKBACK, help="Sleeve #3 pullback lookback in trading days for 'resid'/'mkt-dip' (default: 5).")
    parser.add_argument("--mr-hold-days", type=int, default=DEFAULT_MR_HOLD_DAYS, help="Sleeve #3 max hold / time-stop in trading days (default: 5 for 'resid').")
    parser.add_argument("--mr-z-min", type=float, default=DEFAULT_MR_Z_MIN, help="Sleeve #3 minimum oversold z-score for 'resid'/'mkt-dip' (default: 2.0).")
    parser.add_argument("--mr-mkt-dip", type=float, default=DEFAULT_MR_MKT_DIP, help="Market k-day return threshold for 'mkt-dip' mode (default: -0.02 = -2.0%%).")
    parser.add_argument("--mr-max-vol", type=float, default=DEFAULT_MR_MAX_VOL, help="Max 20d annualized vol cap for 'low-vol' mode (default: 0.25 = 25%%).")
    parser.add_argument("--cash-yield-mode", choices=("tbill", "fixed", "off"), default=DEFAULT_CASH_YIELD_MODE, help="Idle-cash Treasury sweep mode: 'tbill' (default, historical 3M T-bill net yield), 'fixed', or 'off'.")
    parser.add_argument("--cash-yield-rate", type=float, default=DEFAULT_CASH_YIELD_RATE, help="Annualized cash yield rate used when --cash-yield-mode fixed (default: 0.04 = 4.0%%).")
    parser.add_argument("--min-r2", type=float, default=DEFAULT_MIN_R2, help="Minimum mean R^2 in continuous mode (default: 0.50).")
    parser.add_argument("--max-coeff-drift", type=float, default=DEFAULT_MAX_COEFF_DRIFT, help="Max coefficient drift (default: 6.0).")
    parser.add_argument("--min-pred-z", type=float, default=DEFAULT_MIN_PRED_Z, help="Minimum aligned forward Fourier z-score (default: -0.50).")
    parser.add_argument("--no-require-binary-confirm", dest="require_binary_confirm", action="store_false", default=True, help="Allow continuous-mode trades with 0 strict binary confirmations.")
    parser.add_argument("--no-drift-barriers", dest="drift_barriers", action="store_false", default=True, help="Disable GBM drift shift on TP/SL barriers.")
    parser.add_argument(
        "--barrier-mode",
        choices=("m7", "legacy"),
        default=DEFAULT_BARRIER_MODE,
        help="Barrier pricing mode: 'm7' (default, B4 parametric sigma*sqrt(W) + regime E[r] + exp(mu*W)) or 'legacy' (swing x_min/x_max + exp(mu*W)).",
    )
    parser.add_argument(
        "--vol-blend-alpha",
        type=float,
        default=DEFAULT_VOL_BLEND_ALPHA,
        help="M7 volatility scale blend alpha in [0,1]: (1-alpha)*swing + alpha*(S*sigma*sqrt(W)) (default: 1.0 = B4 pure parametric).",
    )
    parser.add_argument(
        "--m7-k-tp",
        type=float,
        default=DEFAULT_M7_K_TP,
        help="M7 take-profit volatility multiplier k_tp added to expected move (default: 1.0).",
    )
    parser.add_argument("--min-price", type=float, default=DEFAULT_MIN_PRICE, help="Layer 1 causal minimum decision close price in USD (default: 10.0).")

    # Layer 3: Heat & Admission Controls
    parser.add_argument("--max-concurrent", type=int, default=DEFAULT_MAX_CONCURRENT, help="Layer 3 max concurrent open positions (default: 25).")
    parser.add_argument("--max-daily-entries", type=int, default=DEFAULT_MAX_DAILY_ENTRIES, help="Layer 3 max new admissions per trading day (default: 4; 0 disables).")
    parser.add_argument("--max-portfolio-heat", type=float, default=DEFAULT_MAX_PORTFOLIO_HEAT, help="Layer 3 max concurrent stop-risk heat fraction of equity (default: 0.25 = 25%%; 0 disables).")
    parser.add_argument("--leverage-cap", type=float, default=DEFAULT_LEVERAGE_CAP, help="Max total gross portfolio notional / equity (default: 1.5).")
    parser.add_argument("--min-abs-sum", type=int, default=DEFAULT_MIN_ABS_SUM, help="Minimum |sum(signal)| generator consensus required to trade (default: 3 = unanimous across all 3 generators; pass 1 to relax).")
    parser.add_argument("--min-filter-votes", type=int, default=DEFAULT_MIN_FILTER_VOTES, help="Minimum |sum(all filter signals)| net signed consensus votes across all transform filters (default: 5).")
    parser.add_argument("--min-window-size", type=int, default=DEFAULT_MIN_WINDOW_SIZE, help="Minimum signal horizon window_size W in bars (default: 20 = 1 trading month; 0 disables).")
    parser.add_argument("--min-horizon-vol", type=float, default=DEFAULT_MIN_HORIZON_VOL, help="Minimum physical horizon volatility scale base_sigma * sqrt(W) (default: 0.10 = 10%%; 0 disables).")
    parser.add_argument("--directional-layer2", action="store_true", default=False, help="Evaluate Layer 2 eligibility separately for LONG vs SHORT baseline history.")
    parser.add_argument("--no-cold-start", dest="allow_cold_start", action="store_false", default=True, help="Block Cold-Start entries (N < 4 baseline trades) until Layer 2 has >= 4 resolved trades.")
    parser.add_argument("--reason-mode", choices=("all", "reversal-only", "continuation-only"), default="all", help="Filter entries by signal reason: 'all' (default), 'reversal-only', or 'continuation-only'.")
    parser.add_argument("--require-filter", default=DEFAULT_REQUIRE_FILTER, help="Comma-separated filter name(s) required to confirm entry (default: 'any' = use all-filter signed consensus sign(sum(all signals))).")

    # Layer 4: Volatility-Targeted & Stop-Risk Sizing
    parser.add_argument("--max-position-pct", type=float, default=DEFAULT_MAX_POSITION_PCT, help="Layer 4 max notional fraction per trade (default: 0.10 = 10%%).")
    parser.add_argument("--risk-pct", type=float, default=DEFAULT_RISK_PCT, help="Layer 4 base stop-risk fraction of equity per trade (default: 0.02 = 2%%).")
    parser.add_argument("--target-vol", type=float, default=DEFAULT_TARGET_VOL, help="Layer 4 annualized portfolio volatility target (default: 0.12 = 12%%).")
    parser.add_argument("--vol-m-eff", type=float, default=DEFAULT_VOL_M_EFF, help="Layer 4 target effective independent positions M_eff (default: 8).")
    parser.add_argument("--no-vol-target", dest="enable_vol_target", action="store_false", default=True, help="Disable Layer 4 volatility-parity sizing ceiling.")
    parser.add_argument("--mnig4f-mode", choices=("off", "tilt", "gate", "tilt-rescue"), default=DEFAULT_MNIG4F_MODE, help="4-Factor Cross-Sectional 4D MNIG engine on PDE sleeve: 'off', 'tilt' (risk sizing multiplier), 'gate' (regime veto), or 'tilt-rescue' (tilt + idiosyncratic-leader LONG rescue).")
    parser.add_argument("--mnig4f-window", type=int, default=DEFAULT_MNIG4F_WINDOW, help="Causal trailing lookback bars for 4D MNIG EM fit (default: 60).")
    parser.add_argument("--mnig4f-high-mult", type=float, default=DEFAULT_MNIG4F_HIGH_MULT, help="Risk multiplier on high-conviction 4F MNIG setups (default: 1.25).")
    parser.add_argument("--mnig4f-low-mult", type=float, default=DEFAULT_MNIG4F_LOW_MULT, help="Risk multiplier on non-high-conviction / rescued 4F MNIG setups (default: 0.75).")
    parser.add_argument("--ach-osc-mode", choices=("off", "gate", "gate-rsi", "tilt"), default=DEFAULT_ACH_OSC_MODE, help="Layer 3 4-Oscillator (RSI14, ADX14, ln(ATR14/ATR60), Wick) Signed ACH(q') engine on PDE sleeve: 'gate' (default, vol-blowout veto), 'gate-rsi' (vol + RSI-reversal veto), 'tilt', or 'off'.")
    parser.add_argument("--ach-osc-window", type=int, default=DEFAULT_ACH_OSC_WINDOW, help="Causal trailing lookback bars for 4-oscillator Signed ACH(q') fit (default: 60).")
    parser.add_argument("--ach-osc-vol-max", type=float, default=DEFAULT_ACH_OSC_VOL_MAX, help="Max ACH spherical vol-expansion probability allowed before veto/down-weight (default: 0.65).")
    parser.add_argument("--ach-osc-rsi-max", type=float, default=DEFAULT_ACH_OSC_RSI_MAX, help="Max ACH RSI-reversal probability allowed in 'gate-rsi' mode (default: 0.60).")

    # Tsay Ch. 11 Strictly Causal State-Space / Kalman Filter Controls
    parser.add_argument("--no-kalman", action="store_true", default=False, help="Disable all 3 Tsay Ch. 11 Kalman Filter modules at once (reverts to boxcar vol20, beta=1 MR, SMA200-only bear).")
    parser.add_argument("--no-kalman-sv", dest="enable_kalman_sv", action="store_false", default=DEFAULT_ENABLE_KALMAN_SV, help="Disable Ch. 11.3 HRS QML Stochastic Volatility Kalman Filter (reverts sizing & PDE/MOM vol caps to boxcar vol20).")
    parser.add_argument("--kalman-sv-q", type=float, default=DEFAULT_KALMAN_SV_Q, help="Ch. 11.3 HRS Kalman SV log-vol process variance Q (default: 0.040; R=pi^2/8 fixed by theory).")
    parser.add_argument("--no-kalman-tvp-beta-mr", dest="enable_kalman_tvp_beta_mr", action="store_false", default=DEFAULT_ENABLE_KALMAN_TVP_BETA_MR, help="Disable Ch. 11.4 Kalman TVP-beta residual in Sleeve #3 MEAN_REV (reverts to naive beta=1).")
    parser.add_argument("--kalman-beta-q", type=float, default=DEFAULT_KALMAN_BETA_Q, help="Ch. 11.4 Kalman TVP-beta random-walk process variance q_beta (default: 3e-4).")
    parser.add_argument("--no-kalman-llt-bear", dest="enable_kalman_llt_bear", action="store_false", default=DEFAULT_ENABLE_KALMAN_LLT_BEAR, help="Disable Ch. 11.2.2 Kalman LLT hybrid macro bear regime (reverts to SMA200 only).")
    parser.add_argument("--kalman-llt-q-slope", type=float, default=DEFAULT_KALMAN_LLT_Q_SLOPE, help="Ch. 11.2.2 Kalman LLT macro slope process variance q_slope (default: 5e-6).")

    # Layer 3 Combined Volume Gate Controls (LMSW_20 > 0 || VW_DIV_20 > 0; see documents/VolumeGate.md)
    parser.add_argument("--no-volume-gate", dest="enable_volume_gate", action="store_false", default=DEFAULT_ENABLE_VOLUME_GATE, help="Disable Layer 3 combined Volume Gate (LMSW_20 > 0 || VW_DIV_20 > 0) on PDE entries.")
    parser.add_argument("--volume-gate-window", type=int, default=DEFAULT_VOLUME_GATE_WINDOW, help="Tactical volume-return covariance window L in trading days (default: 20).")
    parser.add_argument("--volume-gate-baseline", type=int, default=DEFAULT_VOLUME_GATE_BASELINE, help="Causal log-volume baseline window B in trading days for LMSW (default: 60).")

    # Layer 5: Exposure, Sector, Correlation, Regime & Drawdown Controls
    parser.add_argument("--max-net-exposure", type=float, default=DEFAULT_MAX_NET_EXPOSURE, help="Layer 5 max |GrossLong - GrossShort| / equity (default: 0.0 = disabled; pass 0.50 for balanced both-direction runs).")
    parser.add_argument("--sector-csv", default=None, help="Optional CSV (columns: symbol,sector) for Layer 5 GICS sector caps.")
    parser.add_argument("--max-sector-gross", type=float, default=DEFAULT_MAX_SECTOR_GROSS, help="Layer 5 max gross notional per sector (default: 0.25).")
    parser.add_argument("--max-sector-net", type=float, default=DEFAULT_MAX_SECTOR_NET, help="Layer 5 max net notional per sector (default: 0.15).")
    parser.add_argument("--corr-window", type=int, default=DEFAULT_CORR_WINDOW, help="Layer 5 causal correlation lookback bars (default: 60).")
    parser.add_argument("--corr-threshold", type=float, default=DEFAULT_CORR_THRESHOLD, help="Layer 5 signed pairwise correlation threshold (default: 0.65).")
    parser.add_argument("--max-corr-cluster", type=int, default=DEFAULT_MAX_CORR_CLUSTER, help="Layer 5 max open positions correlated >= threshold (default: 4; 0 disables).")
    parser.add_argument("--no-corr-throttle", dest="enable_corr_throttle", action="store_false", default=True, help="Disable Layer 5 causal correlation cluster throttling.")
    parser.add_argument("--enable-regime-overlay", dest="enable_regime_overlay", action="store_true", default=DEFAULT_ENABLE_REGIME_OVERLAY, help="Enable Layer 5 macro vol throttle & SMA_200 bear-tape gate (default: disabled).")
    parser.add_argument("--no-regime-overlay", dest="enable_regime_overlay", action="store_false", help="Disable Layer 5 macro vol throttle & SMA_200 bear-tape gate (default).")
    parser.add_argument("--short-regime", choices=("all", "bear-sma200", "bear-sma50"), default=DEFAULT_SHORT_REGIME, help="Macro regime gate for SHORT entries: 'bear-sma200' (default, Mkt < SMA200), 'bear-sma50' (Mkt < SMA50 & ret20 < 0), or 'all'.")
    parser.add_argument("--long-rev-bear-gate", choices=("off", "sma200-neg20", "sma200"), default=DEFAULT_LONG_REV_BEAR_GATE, help="Macro bear-tape gate for LONG REVERSAL falling knives: 'sma200-neg20' (default, veto when Mkt < SMA200 & ret20 < 0), 'sma200', or 'off'.")
    parser.add_argument("--max-stock-vol", type=float, default=DEFAULT_MAX_STOCK_VOL, help="Max causal 20-day annualized single-stock volatility allowed for entry (default: 0.60 = 60%%; 0 disables).")
    parser.add_argument("--no-dd-breaker", dest="enable_dd_breaker", action="store_false", default=True, help="Disable Layer 5 8%%/12%% drawdown circuit breaker.")
    parser.add_argument("--dd-tier1", type=float, default=DEFAULT_DD_TIER1_PCT, help="Layer 5 Tier-1 drawdown threshold %% (default: 8.0).")
    parser.add_argument("--dd-tier2", type=float, default=DEFAULT_DD_TIER2_PCT, help="Layer 5 Tier-2 drawdown threshold %% (default: 12.0).")

    # Layer 6: Execution, Costs & Output
    parser.add_argument("--reentry-cooldown", type=int, default=DEFAULT_REENTRY_COOLDOWN, help="Layer 6 trading-day cooldown after SL in same direction (default: 5; 0 disables).")
    parser.add_argument("--no-reversal-kinematics", dest="enable_reversal_kinematics", action="store_false", default=True, help="Disable Stage 1 REVERSAL inflection gate and Stage 2 kinematic SL cushion.")
    parser.add_argument("--compound", action="store_true", default=True, help="Compound sizing capital on MTM equity (default: True).")
    parser.add_argument("--no-compound", dest="compound", action="store_false", help="Fixed initial capital sizing.")
    parser.add_argument("--apply-fees", action="store_true", default=True, help="Subtract Alpaca fees and slippage (default: True).")
    parser.add_argument("--no-fees", dest="apply_fees", action="store_false", help="Disable brokerage fees and slippage.")
    parser.add_argument("--slippage-bps", type=float, default=SLIPPAGE_BPS, help="Execution slippage in bps per leg (default: 5.0).")
    parser.add_argument("--start-date", default=None, help="Optional inclusive backtest start date (YYYY-MM-DD); prior baseline history remains visible causally.")
    parser.add_argument("--end-date", default=None, help="Optional inclusive backtest end date (YYYY-MM-DD).")
    parser.add_argument("--refresh-cache", action="store_true", default=False, help="Force rebuild of signal & baseline cache.")
    parser.add_argument("--cache-dir", default=None, help="Directory for cache and temporary files (default: $CACHE_DIR env var if set and writable, else --ensemble-dir).")
    parser.add_argument("--cache-workers", type=int, default=1, help="Worker processes for --refresh-cache (default: 1 = sequential in-process scan, avoiding macOS multiprocessing IPC and USB/APFS IOPS thrashing).")
    parser.add_argument("--timeout", default=None, choices=[None, "w", "2w", "3w", "4w"], help="Optional timeout horizon (w, 2w, 3w, 4w).")
    parser.add_argument("--capital", type=float, default=INITIAL_CAPITAL, help="Initial shared capital in USD (default: 15000.0).")
    parser.add_argument("--output-csv", default="results/portfolio-backtest.csv", help="Output summary CSV.")
    parser.add_argument("--output-trades", default="results/portfolio-trades.csv", help="Output trade log CSV.")
    parser.add_argument("--output-equity", default=None, help="Optional daily MTM equity curve CSV.")

    # Production Validation & Live Daily Order Emitter
    parser.add_argument("--stress-test", dest="stress_test", action="store_true", default=True, help="Run 16-scenario walk-forward split, slippage (0-25 bps), and parameter plateau suite after the main backtest (default: True).")
    parser.add_argument("--no-stress-test", dest="stress_test", action="store_false", help="Skip the 16-scenario --stress-test suite after the main backtest.")
    parser.add_argument("--stress-csv", default="results/portfolio-stress-test.csv", help="Output CSV for --stress-test results.")
    parser.add_argument("--no-monte-carlo", dest="enable_monte_carlo", action="store_false", default=DEFAULT_ENABLE_MONTE_CARLO, help="Disable Monte Carlo stationary block-bootstrap & PSR/DSR robustness report.")
    parser.add_argument("--mc-samples", type=int, default=DEFAULT_MC_SAMPLES, help="Monte Carlo bootstrap & trade-reshuffle replicate count (default: 2000).")
    parser.add_argument("--mc-block-len", type=int, default=DEFAULT_MC_BLOCK_LEN, help="Stationary block-bootstrap mean block length in trading days (default: 20).")
    parser.add_argument("--mc-trials", type=int, default=DEFAULT_MC_TRIALS, help="Number of research trials for Deflated Sharpe Ratio (default: 101).")
    parser.add_argument("--emit-today-orders", action="store_true", default=False, help="Emit the ranked Layers 2-6 daily order blotter for --as-of-date (default: latest bar in universe) respecting live open positions.")
    parser.add_argument("--as-of-date", default=None, help="Decision close date (YYYY-MM-DD) for --emit-today-orders (default: latest date present across loaded symbols).")
    parser.add_argument("--positions-csv", default=None, help="Optional live positions CSV (from fetch-positions.py) for --emit-today-orders heat/sector/correlation accounting.")
    parser.add_argument("--peak-equity", type=float, default=None, help="Optional live account high-water-mark equity ($) for --emit-today-orders drawdown circuit breaker (default: --capital).")
    parser.add_argument("--orders-csv", default="results/today-orders.csv", help="Output CSV for --emit-today-orders daily order blotter.")
    parser.add_argument("--lookback-days", type=int, default=90, help="Trailing trading days to scan for still-feasible orders in --emit-today-orders (default: 90; 0 = single-day today-or-latest-fallback).")
    parser.add_argument("--feasible-only", action="store_true", default=False, help="In --emit-today-orders, keep only YES / CHASING feasible orders in console and CSV output.")
    parser.add_argument("--no-live-check", dest="enable_live_check", action="store_false", default=True, help="Skip live Alpaca snapshot feasibility check in --emit-today-orders even when ALPACA_API_KEY/ALPACA_API_SECRET are exported.")
    return parser.parse_args()


# ==============================================================================
# PRODUCTION TOOLS: WALK-FORWARD / SLIPPAGE STRESS TEST & LIVE ORDER EMITTER
# ==============================================================================


def load_live_open_positions(positions_csv: str) -> list:
    """
    Parse open positions from a CSV produced by toolchain/fetch-positions.py
    (or any CSV with columns: symbol, side, quantity, entry_price[, status, current_price, sl_price]).
    """
    if not positions_csv:
        return []
    path = Path(positions_csv)
    if not path.is_file():
        print(f"[WARN] Positions CSV not found: {positions_csv}; assuming flat live book.")
        return []

    positions = []
    with open(path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            return []
        fmap = {c.strip().lower(): c for c in reader.fieldnames}
        c_status = fmap.get("status")
        c_sym = fmap.get("symbol") or fmap.get("ticker")
        c_side = fmap.get("side")
        c_qty = fmap.get("quantity") or fmap.get("qty") or fmap.get("shares")
        c_entry = fmap.get("entry_price") or fmap.get("avg_entry_price")
        c_cur = fmap.get("current_price") or fmap.get("price")
        c_sl = fmap.get("sl_price") or fmap.get("sl ($)") or fmap.get("stop_loss")
        if not c_sym or not c_qty:
            return []

        for row in reader:
            if c_status and str(row.get(c_status, "")).strip().lower() != "open":
                continue
            sym = str(row.get(c_sym, "")).strip().upper()
            if not sym:
                continue
            try:
                qty = abs(float(row.get(c_qty, 0.0)))
            except Exception:
                continue
            if qty <= 0.0:
                continue
            side_raw = str(row.get(c_side, "long")).strip().lower() if c_side else "long"
            direction = -1 if side_raw in ("short", "sell", "-1") else 1
            try:
                entry_px = float(row.get(c_entry, 0.0)) if c_entry and row.get(c_entry) else 0.0
            except Exception:
                entry_px = 0.0
            try:
                cur_px = float(row.get(c_cur, entry_px)) if c_cur and row.get(c_cur) else entry_px
            except Exception:
                cur_px = entry_px
            if entry_px <= 0.0:
                entry_px = cur_px
            try:
                sl_px = float(row.get(c_sl, 0.0)) if c_sl and row.get(c_sl) else 0.0
            except Exception:
                sl_px = 0.0
            risk_dollars = (
                qty * abs(entry_px - sl_px)
                if (sl_px > 0.0 and entry_px > 0.0)
                else qty * max(cur_px, entry_px, 0.0) * 0.05
            )
            positions.append({
                "sym": sym,
                "direction": direction,
                "shares": qty,
                "entry_price": entry_px,
                "current_price": cur_px if cur_px > 0.0 else entry_px,
                "risk_dollars": risk_dollars,
            })
    return positions


def annotate_orders_live_feasibility(admitted: list, min_rr: float = MIN_RR_RATIO) -> dict:
    """
    When ALPACA_API_KEY and ALPACA_API_SECRET (or APCA_API_KEY_ID / APCA_API_SECRET_KEY) are
    exported in the environment, fetch live snapshots in a single batched Alpaca Data API call
    and annotate each order with LivePx ($), Drift (%), LiveRR, and Feasible:
      - YES                : SL < LivePx <= LimitCollar (BUY) / LimitCollar <= LivePx < SL (SELL) and LiveRR >= min_rr
      - CHASING            : Inside (SL, TP) with LiveRR >= min_rr, but gapped past the +/-0.5% limit collar
      - NO (BREACHED_SL)   : Live price already breached SL
      - NO (PAST_TP)       : Live price already reached/exceeded TP
      - NO (POOR_RR)       : Remaining reward/risk < min_rr
      - UNKNOWN (NO_QUOTE) : Snapshot missing live price
    Gracefully no-ops if credentials are unset, alpaca-py is missing, or the network call fails.
    """
    if not admitted:
        return {"checked": False, "reason": "no_orders"}

    api_key = (os.environ.get("ALPACA_API_KEY") or os.environ.get("APCA_API_KEY_ID") or "").strip()
    api_secret = (os.environ.get("ALPACA_API_SECRET") or os.environ.get("APCA_API_SECRET_KEY") or "").strip()
    if not api_key or not api_secret:
        return {"checked": False, "reason": "keys_not_set"}

    try:
        from alpaca.data.enums import DataFeed
        from alpaca.data.historical import StockHistoricalDataClient
        from alpaca.data.requests import StockSnapshotRequest
    except Exception as exc:
        return {"checked": False, "reason": f"alpaca_import_error: {exc}"}

    feed_env = (os.environ.get("ALPACA_DATA_FEED") or "iex").strip().lower()
    feed = DataFeed.SIP if feed_env == "sip" else DataFeed.IEX
    syms = sorted({str(o["Symbol"]).strip().upper() for o in admitted if o.get("Symbol")})
    if not syms:
        return {"checked": False, "reason": "no_symbols"}

    try:
        client = StockHistoricalDataClient(api_key=api_key, secret_key=api_secret)
        snaps = client.get_stock_snapshot(StockSnapshotRequest(symbol_or_symbols=syms, feed=feed))
    except Exception as exc:
        return {"checked": False, "reason": f"api_error: {exc}"}

    counts = Counter()
    for ord_row in admitted:
        sym = str(ord_row["Symbol"]).strip().upper()
        snap = snaps.get(sym) if isinstance(snaps, dict) else None
        live_px = None
        if snap is not None:
            for attr_chain in (
                ("latest_trade", "price"),
                ("minute_bar", "close"),
                ("daily_bar", "close"),
                ("prev_daily_bar", "close"),
            ):
                obj = getattr(snap, attr_chain[0], None)
                val = getattr(obj, attr_chain[1], None) if obj is not None else None
                if val is not None and np.isfinite(float(val)) and float(val) > 0.0:
                    live_px = float(val)
                    break

        if live_px is None:
            ord_row["LivePx ($)"] = np.nan
            ord_row["Drift (%)"] = np.nan
            ord_row["LiveRR"] = np.nan
            ord_row["Feasible"] = "UNKNOWN (NO_QUOTE)"
            counts["UNKNOWN"] += 1
            continue

        ref_px = float(ord_row["RefClose ($)"])
        collar = float(ord_row["LimitCollar ($)"])
        tp_px = float(ord_row["TP ($)"])
        sl_px = float(ord_row["SL ($)"])
        side = str(ord_row["Side"]).upper()
        drift_pct = ((live_px / ref_px) - 1.0) * 100.0 if ref_px > 0.0 else 0.0

        if side == "BUY":
            if live_px <= sl_px:
                status, live_rr = "NO (BREACHED_SL)", 0.0
            elif live_px >= tp_px:
                status, live_rr = "NO (PAST_TP)", 0.0
            else:
                live_rr = (tp_px - live_px) / max(live_px - sl_px, 1e-6)
                if live_rr < min_rr:
                    status = "NO (POOR_RR)"
                elif live_px > collar:
                    status = "CHASING"
                else:
                    status = "YES"
        else:
            if live_px >= sl_px:
                status, live_rr = "NO (BREACHED_SL)", 0.0
            elif live_px <= tp_px:
                status, live_rr = "NO (PAST_TP)", 0.0
            else:
                live_rr = (live_px - tp_px) / max(sl_px - live_px, 1e-6)
                if live_rr < min_rr:
                    status = "NO (POOR_RR)"
                elif live_px < collar:
                    status = "CHASING"
                else:
                    status = "YES"

        ord_row["LivePx ($)"] = round(live_px, 2)
        ord_row["Drift (%)"] = round(drift_pct, 2)
        ord_row["LiveRR"] = round(live_rr, 2)
        hist_invalid = ord_row.pop("_hist_invalid", None)
        sma200_ref = ord_row.pop("_sma200_ref", None)
        vol_flow_bad = (str(ord_row.get("VolFlowOK", "YES")).upper() == "NO")
        trend_bad = False
        if sma200_ref is not None and np.isfinite(sma200_ref) and sma200_ref > 0.0:
            trend_bad = (live_px <= sma200_ref) if side == "BUY" else (live_px >= sma200_ref)
        if hist_invalid:
            status = hist_invalid
            ord_row["LiveRR"] = 0.0
        elif status in ("YES", "CHASING") and (vol_flow_bad or trend_bad):
            status = "NO (STALE_FLOW)"
        ord_row["Feasible"] = status
        if status == "YES":
            counts["YES"] += 1
        elif status == "CHASING":
            counts["CHASING"] += 1
        else:
            counts["NO"] += 1

    return {"checked": True, "feed": feed.value.upper(), "counts": dict(counts)}


def emit_today_orders(
    symbols_dict: dict,
    as_of_date: str = None,
    capital: float = INITIAL_CAPITAL,
    peak_equity: float = None,
    positions_csv: str = None,
    sector_map: dict = None,
    orders_csv: str = "results/today-orders.csv",
    max_position_pct: float = DEFAULT_MAX_POSITION_PCT,
    max_concurrent: int = DEFAULT_MAX_CONCURRENT,
    max_daily_entries: int = DEFAULT_MAX_DAILY_ENTRIES,
    max_portfolio_heat: float = DEFAULT_MAX_PORTFOLIO_HEAT,
    portfolio_leverage_cap: float = DEFAULT_LEVERAGE_CAP,
    min_abs_sum: int = DEFAULT_MIN_ABS_SUM,
    min_filter_votes: int = DEFAULT_MIN_FILTER_VOTES,
    min_window_size: int = DEFAULT_MIN_WINDOW_SIZE,
    min_horizon_vol: float = DEFAULT_MIN_HORIZON_VOL,
    apply_fees: bool = True,
    slippage_bps: float = SLIPPAGE_BPS,
    transform_mode: str = "continuous",
    min_r2: float = DEFAULT_MIN_R2,
    max_coeff_drift: float = DEFAULT_MAX_COEFF_DRIFT,
    min_pred_z: float = DEFAULT_MIN_PRED_Z,
    require_binary_confirm: bool = True,
    drift_barriers: bool = True,
    barrier_mode: str = DEFAULT_BARRIER_MODE,
    vol_blend_alpha: float = DEFAULT_VOL_BLEND_ALPHA,
    m7_k_tp: float = DEFAULT_M7_K_TP,
    min_price: float = DEFAULT_MIN_PRICE,
    layer2_mode: str = "causal",
    l2_min_pf: float = DEFAULT_L2_MIN_PF,
    enable_momentum_sleeve: bool = DEFAULT_ENABLE_MOMENTUM_SLEEVE,
    mom_alloc: float = DEFAULT_MOM_ALLOC,
    mom_top_k: int = DEFAULT_MOM_TOP_K,
    mom_rebalance_days: int = DEFAULT_MOM_REBALANCE_DAYS,
    mom_mode: str = DEFAULT_MOM_MODE,
    enable_mr_sleeve: bool = DEFAULT_ENABLE_MR_SLEEVE,
    mr_mode: str = DEFAULT_MR_MODE,
    mr_alloc: float = DEFAULT_MR_ALLOC,
    mr_top_k: int = DEFAULT_MR_TOP_K,
    mr_lookback: int = DEFAULT_MR_LOOKBACK,
    mr_hold_days: int = DEFAULT_MR_HOLD_DAYS,
    mr_z_min: float = DEFAULT_MR_Z_MIN,
    mr_mkt_dip: float = DEFAULT_MR_MKT_DIP,
    mr_max_vol: float = DEFAULT_MR_MAX_VOL,
    cash_yield_mode: str = DEFAULT_CASH_YIELD_MODE,
    cash_yield_rate: float = DEFAULT_CASH_YIELD_RATE,
    enable_vol_target: bool = True,
    target_vol: float = DEFAULT_TARGET_VOL,
    vol_m_eff: float = DEFAULT_VOL_M_EFF,
    risk_pct: float = DEFAULT_RISK_PCT,
    max_net_exposure: float = DEFAULT_MAX_NET_EXPOSURE,
    max_sector_gross: float = DEFAULT_MAX_SECTOR_GROSS,
    max_sector_net: float = DEFAULT_MAX_SECTOR_NET,
    enable_corr_throttle: bool = True,
    corr_window: int = DEFAULT_CORR_WINDOW,
    corr_threshold: float = DEFAULT_CORR_THRESHOLD,
    max_corr_cluster: int = DEFAULT_MAX_CORR_CLUSTER,
    enable_regime_overlay: bool = DEFAULT_ENABLE_REGIME_OVERLAY,
    enable_dd_breaker: bool = True,
    dd_tier1_pct: float = DEFAULT_DD_TIER1_PCT,
    dd_tier2_pct: float = DEFAULT_DD_TIER2_PCT,
    enable_reversal_kinematics: bool = True,
    reason_mode: str = "all",
    require_filters: tuple = (),
    short_regime: str = DEFAULT_SHORT_REGIME,
    long_rev_bear_gate: str = DEFAULT_LONG_REV_BEAR_GATE,
    max_stock_vol: float = DEFAULT_MAX_STOCK_VOL,
    directional_layer2: bool = False,
    allow_cold_start: bool = True,
    mnig4f_mode: str = DEFAULT_MNIG4F_MODE,
    mnig4f_window: int = DEFAULT_MNIG4F_WINDOW,
    mnig4f_high_mult: float = DEFAULT_MNIG4F_HIGH_MULT,
    mnig4f_low_mult: float = DEFAULT_MNIG4F_LOW_MULT,
    ach_osc_mode: str = DEFAULT_ACH_OSC_MODE,
    ach_osc_window: int = DEFAULT_ACH_OSC_WINDOW,
    ach_osc_vol_max: float = DEFAULT_ACH_OSC_VOL_MAX,
    ach_osc_rsi_max: float = DEFAULT_ACH_OSC_RSI_MAX,
    enable_kalman_sv: bool = DEFAULT_ENABLE_KALMAN_SV,
    kalman_sv_q: float = DEFAULT_KALMAN_SV_Q,
    enable_kalman_tvp_beta_mr: bool = DEFAULT_ENABLE_KALMAN_TVP_BETA_MR,
    kalman_beta_q: float = DEFAULT_KALMAN_BETA_Q,
    enable_kalman_llt_bear: bool = DEFAULT_ENABLE_KALMAN_LLT_BEAR,
    kalman_llt_q_slope: float = DEFAULT_KALMAN_LLT_Q_SLOPE,
    enable_volume_gate: bool = DEFAULT_ENABLE_VOLUME_GATE,
    volume_gate_window: int = DEFAULT_VOLUME_GATE_WINDOW,
    volume_gate_baseline: int = DEFAULT_VOLUME_GATE_BASELINE,
    enable_live_check: bool = True,
    lookback_days: int = 90,
    feasible_only: bool = False,
    _precomputed: dict = None,
    _requested_date: str = None,
    _max_fallback_days: int = 252,
    _collect_only: bool = False,
) -> list:
    """
    Production single-source-of-truth daily order blotter emitter.
    Evaluates signals on `as_of_date` (default: latest date in universe) through the exact
    Layers 2-6 gates used in run_portfolio_backtest, incorporating live open positions for
    concurrent slot, stop-risk heat, GICS sector, and 60-day pairwise correlation checks.
    If 0 orders are admitted on `as_of_date`, automatically falls back to the latest prior
    trading day with >= 1 admitted order.
    """
    if sector_map is None:
        sector_map = {}

    if _precomputed is None:
        all_dates_set = set()
        for sdata in symbols_dict.values():
            all_dates_set.update(str(d) for d in sdata["timestamps"])
        sorted_dates = sorted(all_dates_set)
        if not sorted_dates:
            print("[INFO] No trading dates available to emit orders.")
            return []

        target_date = as_of_date.strip() if as_of_date else sorted_dates[-1]
        if target_date not in all_dates_set:
            prior = [d for d in sorted_dates if d <= target_date]
            if not prior:
                print(f"[INFO] No bar data on or before {target_date}.")
                return []
            target_date = prior[-1]

        (
            sym_to_row,
            date_to_gidx,
            close_mat,
            ret_mat,
            mkt_ret,
            mkt_index,
            mkt_vol20,
            mkt_sma50,
            mkt_sma200,
            mkt_ret20,
        ) = build_aligned_market_matrices(symbols_dict, sorted_dates)

        mnig4f_engine = None
        if mnig4f_mode != "off":
            mnig4f_engine = FourFactorMNIGEngine(
                sym_to_row=sym_to_row,
                ret_mat=ret_mat,
                sector_map=sector_map,
                window=mnig4f_window,
            )
        ach_osc_engine = None
        if ach_osc_mode != "off":
            ach_osc_engine = OscillatorACHEngine(
                symbols_dict=symbols_dict,
                window=ach_osc_window,
            )

        kf_state = build_kalman_portfolio_state(
            symbols_dict=symbols_dict,
            ret_mat=ret_mat,
            mkt_ret=mkt_ret,
            mkt_index=mkt_index,
            enable_kalman_sv=enable_kalman_sv,
            kalman_sv_q=kalman_sv_q,
            enable_kalman_tvp_beta_mr=enable_kalman_tvp_beta_mr,
            kalman_beta_q=kalman_beta_q,
            enable_kalman_llt_bear=enable_kalman_llt_bear,
            kalman_llt_q_slope=kalman_llt_q_slope,
        )
        live_open = load_live_open_positions(positions_csv)
        _requested_date = target_date
        _precomputed = {
            "all_dates_set": all_dates_set,
            "sorted_dates": sorted_dates,
            "sym_to_row": sym_to_row,
            "date_to_gidx": date_to_gidx,
            "close_mat": close_mat,
            "ret_mat": ret_mat,
            "mkt_ret": mkt_ret,
            "mkt_index": mkt_index,
            "mkt_vol20": mkt_vol20,
            "mkt_sma50": mkt_sma50,
            "mkt_sma200": mkt_sma200,
            "mkt_ret20": mkt_ret20,
            "mnig4f_engine": mnig4f_engine,
            "ach_osc_engine": ach_osc_engine,
            "kf_state": kf_state,
            "live_open": live_open,
            "requested_g_idx": date_to_gidx[target_date],
        }
        if lookback_days and int(lookback_days) > 0:
            req_idx = date_to_gidx[target_date]
            lo_idx = max(0, req_idx - int(lookback_days) + 1)
            seen_syms = set()
            collected = []
            for d_idx in range(req_idx, lo_idx - 1, -1):
                eval_d = sorted_dates[d_idx]
                day_orders = emit_today_orders(
                    symbols_dict=symbols_dict,
                    as_of_date=eval_d,
                    capital=capital,
                    peak_equity=peak_equity,
                    positions_csv=positions_csv,
                    sector_map=sector_map,
                    orders_csv=None,
                    max_position_pct=max_position_pct,
                    max_concurrent=max_concurrent,
                    max_daily_entries=max_daily_entries,
                    max_portfolio_heat=max_portfolio_heat,
                    portfolio_leverage_cap=portfolio_leverage_cap,
                    min_abs_sum=min_abs_sum,
                    min_filter_votes=min_filter_votes,
                    min_window_size=min_window_size,
                    min_horizon_vol=min_horizon_vol,
                    apply_fees=apply_fees,
                    slippage_bps=slippage_bps,
                    transform_mode=transform_mode,
                    min_r2=min_r2,
                    max_coeff_drift=max_coeff_drift,
                    min_pred_z=min_pred_z,
                    require_binary_confirm=require_binary_confirm,
                    drift_barriers=drift_barriers,
                    barrier_mode=barrier_mode,
                    vol_blend_alpha=vol_blend_alpha,
                    m7_k_tp=m7_k_tp,
                    min_price=min_price,
                    layer2_mode=layer2_mode,
                    l2_min_pf=l2_min_pf,
                    enable_momentum_sleeve=enable_momentum_sleeve,
                    mom_alloc=mom_alloc,
                    mom_top_k=mom_top_k,
                    mom_rebalance_days=mom_rebalance_days,
                    mom_mode=mom_mode,
                    enable_mr_sleeve=enable_mr_sleeve,
                    mr_mode=mr_mode,
                    mr_alloc=mr_alloc,
                    mr_top_k=mr_top_k,
                    mr_lookback=mr_lookback,
                    mr_hold_days=mr_hold_days,
                    mr_z_min=mr_z_min,
                    mr_mkt_dip=mr_mkt_dip,
                    mr_max_vol=mr_max_vol,
                    cash_yield_mode=cash_yield_mode,
                    cash_yield_rate=cash_yield_rate,
                    enable_vol_target=enable_vol_target,
                    target_vol=target_vol,
                    vol_m_eff=vol_m_eff,
                    risk_pct=risk_pct,
                    max_net_exposure=max_net_exposure,
                    max_sector_gross=max_sector_gross,
                    max_sector_net=max_sector_net,
                    enable_corr_throttle=enable_corr_throttle,
                    corr_window=corr_window,
                    corr_threshold=corr_threshold,
                    max_corr_cluster=max_corr_cluster,
                    enable_regime_overlay=enable_regime_overlay,
                    enable_dd_breaker=enable_dd_breaker,
                    dd_tier1_pct=dd_tier1_pct,
                    dd_tier2_pct=dd_tier2_pct,
                    enable_reversal_kinematics=enable_reversal_kinematics,
                    reason_mode=reason_mode,
                    require_filters=require_filters,
                    short_regime=short_regime,
                    long_rev_bear_gate=long_rev_bear_gate,
                    max_stock_vol=max_stock_vol,
                    directional_layer2=directional_layer2,
                    allow_cold_start=allow_cold_start,
                    mnig4f_mode=mnig4f_mode,
                    mnig4f_window=mnig4f_window,
                    mnig4f_high_mult=mnig4f_high_mult,
                    mnig4f_low_mult=mnig4f_low_mult,
                    ach_osc_mode=ach_osc_mode,
                    ach_osc_window=ach_osc_window,
                    ach_osc_vol_max=ach_osc_vol_max,
                    ach_osc_rsi_max=ach_osc_rsi_max,
                    enable_kalman_sv=enable_kalman_sv,
                    kalman_sv_q=kalman_sv_q,
                    enable_kalman_tvp_beta_mr=enable_kalman_tvp_beta_mr,
                    kalman_beta_q=kalman_beta_q,
                    enable_kalman_llt_bear=enable_kalman_llt_bear,
                    kalman_llt_q_slope=kalman_llt_q_slope,
                    enable_volume_gate=enable_volume_gate,
                    volume_gate_window=volume_gate_window,
                    volume_gate_baseline=volume_gate_baseline,
                    enable_live_check=False,
                    lookback_days=0,
                    feasible_only=False,
                    _precomputed=_precomputed,
                    _requested_date=target_date,
                    _collect_only=True,
                )
                for o in day_orders:
                    sym = o["Symbol"]
                    if sym in seen_syms:
                        continue
                    seen_syms.add(sym)
                    o["Age (d)"] = req_idx - d_idx
                    # Zombie-setup guard + current-bar VolFlowOK (LMSW_20 > 0 || VW_DIV_20 > 0) & SMA200 check
                    sdata = symbols_dict.get(sym)
                    vol_flow_ok = True
                    sma200_ref = None
                    if sdata is not None:
                        t_end = sdata["ts_to_idx"].get(target_date)
                        if t_end is None:
                            t_end = sdata["n"] - 1
                        side_dir = 1.0 if str(o["Side"]).upper() == "BUY" else -1.0
                        # Current-bar VolumeGate (LMSW_20 > 0 || VW_DIV_20 > 0)
                        lmsw_cur, vw_cur = compute_volume_gate_series(
                            sdata["closes"], sdata.get("volumes"),
                            window=volume_gate_window, baseline_window=volume_gate_baseline,
                        )
                        lv = float(lmsw_cur[t_end])
                        wv = float(vw_cur[t_end])
                        if np.isfinite(lv) and np.isfinite(wv):
                            vol_flow_ok = (side_dir * lv > 0.0) or (side_dir * wv > 0.0)
                        # Current-bar SMA200 reference for live trend check
                        if t_end >= 50:
                            sma200_ref = float(np.mean(sdata["closes"][max(0, t_end - 199) : t_end + 1]))
                        if d_idx < req_idx:
                            t_ord = sdata["ts_to_idx"].get(eval_d)
                            if t_ord is not None and t_ord + 1 <= t_end:
                                hi_seg = sdata["highs"][t_ord + 1 : t_end + 1]
                                lo_seg = sdata["lows"][t_ord + 1 : t_end + 1]
                                tp_v = float(o["TP ($)"])
                                sl_v = float(o["SL ($)"])
                                if side_dir > 0.0:
                                    if len(lo_seg) > 0 and float(np.nanmin(lo_seg)) <= sl_v:
                                        o["_hist_invalid"] = "NO (HIST_SL)"
                                    elif len(hi_seg) > 0 and float(np.nanmax(hi_seg)) >= tp_v:
                                        o["_hist_invalid"] = "NO (HIST_TP)"
                                else:
                                    if len(hi_seg) > 0 and float(np.nanmax(hi_seg)) >= sl_v:
                                        o["_hist_invalid"] = "NO (HIST_SL)"
                                    elif len(lo_seg) > 0 and float(np.nanmin(lo_seg)) <= tp_v:
                                        o["_hist_invalid"] = "NO (HIST_TP)"
                    o["VolFlowOK"] = "YES" if vol_flow_ok else "NO"
                    if sma200_ref is not None:
                        o["_sma200_ref"] = sma200_ref
                    collected.append(o)

            live_status = None
            if collected and enable_live_check:
                live_status = annotate_orders_live_feasibility(collected, min_rr=MIN_RR_RATIO)
            for o in collected:
                # If live check didn't run, still surface any historical SL/TP or stale flow invalidation cleanly
                hi_inv = o.pop("_hist_invalid", None)
                sma_ref = o.pop("_sma200_ref", None)
                if "Feasible" not in o:
                    if hi_inv:
                        o["Feasible"] = hi_inv
                    elif o.get("VolFlowOK") == "NO":
                        o["Feasible"] = "NO (STALE_FLOW)"
                    elif sma_ref is not None:
                        sd_c = symbols_dict.get(o["Symbol"])
                        if sd_c is not None:
                            c_last = float(sd_c["closes"][-1])
                            is_buy = str(o["Side"]).upper() == "BUY"
                            if (is_buy and c_last <= sma_ref) or ((not is_buy) and c_last >= sma_ref):
                                o["Feasible"] = "NO (STALE_FLOW)"

            def _feas_sort_key(row):
                f = str(row.get("Feasible", ""))
                tier = 0 if f == "YES" else (1 if f == "CHASING" else (2 if f.startswith("UNKNOWN") else 3))
                return (tier, int(row.get("Age (d)", 0)), -float(row.get("Score", 0.0)))

            collected.sort(key=_feas_sort_key)
            if feasible_only:
                collected = [o for o in collected if o.get("Feasible") in ("YES", "CHASING")]
            for idx_r, o in enumerate(collected, 1):
                o["Rank"] = idx_r

            start_d = sorted_dates[lo_idx]
            print("\n" + "=" * 125)
            print(
                f"  PRODUCTION ORDER FEASIBILITY SCAN — Window: {start_d} -> {target_date} ({req_idx - lo_idx + 1} trading days)  "
                f"(Unique Symbols: {len(collected)})"
            )
            print("=" * 125)
            if collected:
                df_ord = pd.DataFrame(collected)
                print(df_ord.to_string(index=False))
                if live_status is not None:
                    if live_status.get("checked"):
                        c = live_status["counts"]
                        print(
                            f"\n[LIVE] Alpaca Feasibility ({live_status['feed']}): "
                            f"{c.get('YES', 0)} YES | {c.get('CHASING', 0)} CHASING | "
                            f"{c.get('NO', 0)} NO | {c.get('UNKNOWN', 0)} UNKNOWN"
                        )
                    elif live_status.get("reason") not in ("keys_not_set", "no_orders"):
                        print(f"\n[WARN] Live Alpaca feasibility check skipped ({live_status['reason']}).")
                if orders_csv:
                    out_ord = Path(orders_csv)
                    out_ord.parent.mkdir(parents=True, exist_ok=True)
                    df_ord.to_csv(out_ord, index=False)
                    print(f"[INFO] Emitted {len(collected)} order(s) to {orders_csv}.")
            else:
                print(f"  [INFO] 0 feasible orders found in {start_d} -> {target_date}.")
                if orders_csv:
                    out_ord = Path(orders_csv)
                    out_ord.parent.mkdir(parents=True, exist_ok=True)
                    pd.DataFrame(columns=[
                        "Rank", "Sleeve", "Date", "Age (d)", "Symbol", "Side", "Qty", "OrderType",
                        "LimitCollar ($)", "RefClose ($)", "TP ($)", "SL ($)", "R/R", "Risk ($)",
                        "Notional ($)", "Score", "BestFilter", "Reason", "L2Tier", "L2N", "L2PF",
                        "Vol20 (%)", "Sector", "OpenGuard", "LivePx ($)", "Drift (%)", "LiveRR", "Feasible",
                    ]).to_csv(out_ord, index=False)
                    print(f"[INFO] Wrote empty order blotter header to {orders_csv}.")
            print("=" * 125 + "\n")
            return collected
    else:
        all_dates_set = _precomputed["all_dates_set"]
        sorted_dates = _precomputed["sorted_dates"]
        sym_to_row = _precomputed["sym_to_row"]
        date_to_gidx = _precomputed["date_to_gidx"]
        close_mat = _precomputed["close_mat"]
        ret_mat = _precomputed["ret_mat"]
        mkt_ret = _precomputed["mkt_ret"]
        mkt_index = _precomputed["mkt_index"]
        mkt_vol20 = _precomputed["mkt_vol20"]
        mkt_sma50 = _precomputed["mkt_sma50"]
        mkt_sma200 = _precomputed["mkt_sma200"]
        mkt_ret20 = _precomputed["mkt_ret20"]
        mnig4f_engine = _precomputed["mnig4f_engine"]
        ach_osc_engine = _precomputed["ach_osc_engine"]
        kf_state = _precomputed["kf_state"]
        live_open = _precomputed["live_open"]
        target_date = as_of_date

    g_idx = date_to_gidx[target_date]
    kf_sv_vol_map = kf_state["sv_vol_map"]
    kf_beta_filt = kf_state["beta_filt"]
    kf_llt_bear_mask = kf_state["llt_bear_mask"]
    open_positions = []
    open_syms = set()
    gross_long_val = 0.0
    gross_short_val = 0.0
    open_heat_dollars = 0.0
    sector_gross = defaultdict(float)
    sector_net = defaultdict(float)

    for p in live_open:
        sym = p["sym"]
        d = p["direction"]
        px = p["current_price"]
        if px <= 0.0 and sym in sym_to_row:
            cpx = close_mat[sym_to_row[sym], g_idx]
            px = float(cpx) if np.isfinite(cpx) and cpx > 0.0 else 0.0
        notional = p["shares"] * px
        if d == 1:
            gross_long_val += notional
        else:
            gross_short_val += notional
        open_heat_dollars += p["risk_dollars"]
        sec = sector_map.get(sym)
        if sec:
            sector_gross[sec] += notional
            sector_net[sec] += d * notional
        open_syms.add(sym)
        if sym in sym_to_row:
            open_positions.append({
                "sym": sym,
                "direction": d,
                "shares": p["shares"],
                "entry_price": p["entry_price"] if p["entry_price"] > 0.0 else px,
                "risk_dollars": p["risk_dollars"],
            })

    total_open_val = gross_long_val + gross_short_val
    mtm_equity = float(capital)
    hwm = float(peak_equity) if (peak_equity is not None and peak_equity > 0.0) else mtm_equity
    cur_dd_pct = max(0.0, ((hwm - mtm_equity) / max(hwm, 1.0)) * 100.0)

    dd_risk_mult = 1.0
    dd_tier2_active = False
    eff_max_concurrent = max_concurrent
    if enable_dd_breaker:
        if cur_dd_pct >= dd_tier2_pct:
            dd_tier2_active = True
            dd_risk_mult = 0.25
            eff_max_concurrent = min(max_concurrent, 10)
        elif cur_dd_pct >= dd_tier1_pct:
            dd_risk_mult = 0.50
            eff_max_concurrent = min(max_concurrent, 12)

    sma200_bear_today = bool(mkt_index[g_idx] < mkt_sma200[g_idx])
    llt_bear_today = bool(kf_llt_bear_mask[g_idx]) if kf_llt_bear_mask is not None else False
    mkt_below_sma200 = sma200_bear_today or llt_bear_today
    mkt_below_sma50_neg = bool(mkt_index[g_idx] < mkt_sma50[g_idx] and mkt_ret20[g_idx] < 0.0)
    mkt_below_sma200_neg = bool(mkt_below_sma200 and mkt_ret20[g_idx] < 0.0)
    if enable_regime_overlay:
        l_regime = float(np.clip(0.15 / max(mkt_vol20[g_idx], 0.05), 0.35, 1.00))
        bear_tape = mkt_below_sma200
    else:
        l_regime = 1.0
        bear_tape = False

    evaluated = []
    skip_stats = Counter()

    for sym, sdata in sorted(symbols_dict.items()):
        if sym in open_syms:
            continue
        t = sdata["ts_to_idx"].get(target_date)
        if t is None:
            continue
        sig_info = sdata["signals_by_bar"].get(t)
        if sig_info is None or sig_info["abs_sum"] < min_abs_sum:
            continue

        direction = sig_info["direction"]
        if direction == -1:
            if short_regime == "bear-sma200" and not mkt_below_sma200:
                skip_stats["short_regime_gate"] += 1
                continue
            if short_regime == "bear-sma50" and not mkt_below_sma50_neg:
                skip_stats["short_regime_gate"] += 1
                continue

        reason = sig_info.get("reason", "CONTINUATION")
        if reason_mode == "reversal-only" and reason != "REVERSAL":
            skip_stats["reason_filter"] += 1
            continue
        if reason_mode == "continuation-only" and reason != "CONTINUATION":
            skip_stats["reason_filter"] += 1
            continue

        best_fil = sig_info.get("best_filter", PLAY_HYPERBOLIC_GENERAL_FILTER)
        confirmed_fils = sig_info.get("confirmed_filters")
        if require_filters:
            if confirmed_fils is not None:
                if not any(rf in confirmed_fils for rf in require_filters):
                    skip_stats["require_filter_gate"] += 1
                    continue
            elif best_fil not in require_filters:
                skip_stats["require_filter_gate"] += 1
                continue

        pde_confirmed = bool(sig_info.get("pde_confirmed", False))
        dec_price = float(sdata["closes"][t])
        if not np.isfinite(dec_price) or dec_price <= 0.0 or dec_price < min_price:
            continue
        if has_trailing_split_discontinuity(sdata["opens"], sdata["highs"], sdata["lows"], sdata["closes"], t):
            skip_stats["trailing_split_guard"] += 1
            continue
        sym_eff_vol = float(kf_sv_vol_map[sym][t]) if (kf_sv_vol_map is not None and sym in kf_sv_vol_map) else float(sdata["vol20"][t])
        if max_stock_vol > 0.0 and sym_eff_vol > max_stock_vol:
            skip_stats["max_stock_vol_cap"] += 1
            continue
        if direction == 1 and reason == "REVERSAL":
            if long_rev_bear_gate == "sma200-neg20" and mkt_below_sma200_neg:
                skip_stats["long_rev_bear_gate"] += 1
                continue
            if long_rev_bear_gate == "sma200" and mkt_below_sma200:
                skip_stats["long_rev_bear_gate"] += 1
                continue

        l2_risk_mult = 1.0
        l2_e_bayes = 0.0
        l2_pf = 1.0
        l2_n = 0
        l2_tier = "OFF"
        if layer2_mode in ("causal", "prescreen"):
            l2_st = compute_layer2_state_by_date(
                sdata.get("baseline_events", []),
                up_to_date=target_date,
                direction_filter=(direction if directional_layer2 else None),
                allow_cold_start=allow_cold_start,
                min_pf=l2_min_pf,
            )
            l2_tier = l2_st["tier"]
            l2_e_bayes = l2_st["e_bayes"]
            l2_pf = l2_st["pf"]
            l2_n = l2_st["n_trades"]
            if not l2_st["eligible"]:
                skip_stats["l2_probation"] += 1
                continue
            if l2_st["require_pde"] and not pde_confirmed:
                skip_stats["l2_cold_start_no_pde"] += 1
                continue
            l2_risk_mult = l2_st["risk_mult"]

        if dd_tier2_active and not pde_confirmed and l2_pf < LAYER2_HIGH_CONV_PF:
            skip_stats["dd_tier2_quality_gate"] += 1
            continue
        if bear_tape and direction == 1 and reason == "REVERSAL":
            if not pde_confirmed and l2_pf < LAYER2_HIGH_CONV_PF:
                skip_stats["bear_tape_rev_gate"] += 1
                continue

        has_tstate = (transform_mode == "continuous") and bool(sig_info.get("has_transform_state", False))
        tail_throttle = 1.0
        coeff_drift = 0.0
        z_pred = 0.0
        weyl_c = 0.0
        bin_confirms = int(sig_info.get("binary_confirmations", 0))
        abs_filter_votes = int(sig_info.get("abs_filter_signal_sum", bin_confirms))
        sigma = sig_info["sigma"]
        bs_t = compute_base_sigma_at_bar(sdata["closes"], t)
        phys_sigma = bs_t if bs_t > 0.0 else sigma
        r_sq = sig_info["r_sq"]

        mnig4f_risk_mult = 1.0
        mnig4f_score_bonus = 0.0
        if has_tstate:
            coeff_drift = float(sig_info.get("coeff_drift", 0.0))
            tail_risk_idx = float(sig_info.get("tail_risk_index", 0.0))
            pred_ret = float(sig_info.get("pred_return", 0.0))
            z_pred = (direction * pred_ret) / max(phys_sigma, 1e-4) if np.isfinite(phys_sigma) else 0.0
            if r_sq < min_r2 or coeff_drift > max_coeff_drift or z_pred < min_pred_z:
                continue
            if mnig4f_mode != "off" and mnig4f_engine is not None:
                votes_ok = (not require_binary_confirm) or (abs_filter_votes >= max(int(min_filter_votes), 1))
                rescue_eligible = (
                    mnig4f_mode == "tilt-rescue"
                    and direction == 1
                    and (not votes_ok)
                    and abs_filter_votes >= max(int(min_filter_votes) - 2, 3)
                )
                if not votes_ok and not rescue_eligible:
                    skip_stats["min_filter_votes_gate"] += 1
                    continue
                allow_4f, m4f_mult, m4f_bonus, can_rescue, _tag_4f = mnig4f_engine.assess_candidate(
                    sym, g_idx, direction, mnig4f_mode, mnig4f_high_mult, mnig4f_low_mult
                )
                if not votes_ok:
                    if can_rescue:
                        mnig4f_risk_mult = mnig4f_low_mult
                        mnig4f_score_bonus = 0.0
                    else:
                        skip_stats["min_filter_votes_gate"] += 1
                        continue
                else:
                    if not allow_4f:
                        skip_stats["mnig4f_regime_gate"] += 1
                        continue
                    mnig4f_risk_mult = m4f_mult
                    mnig4f_score_bonus = m4f_bonus
            else:
                if require_binary_confirm and abs_filter_votes < max(int(min_filter_votes), 1):
                    skip_stats["min_filter_votes_gate"] += 1
                    continue
            if ach_osc_mode != "off" and ach_osc_engine is not None:
                allow_ach, ach_mult, ach_bonus, _tag_ach = ach_osc_engine.assess_candidate(
                    sym, t, direction, ach_osc_mode, ach_osc_vol_max, ach_osc_rsi_max
                )
                if not allow_ach:
                    skip_stats["ach_osc_vol_gate"] += 1
                    continue
                mnig4f_risk_mult *= ach_mult
                mnig4f_score_bonus += ach_bonus
            if enable_volume_gate:
                lmsw_arr, vw_div_arr = compute_volume_gate_series(
                    sdata["closes"], sdata.get("volumes"),
                    window=volume_gate_window, baseline_window=volume_gate_baseline,
                )
                lmsw_v = float(lmsw_arr[t])
                vw_v = float(vw_div_arr[t])
                if np.isfinite(lmsw_v) and np.isfinite(vw_v):
                    if not ((direction * lmsw_v > 0.0) or (direction * vw_v > 0.0)):
                        skip_stats["volume_gate"] += 1
                        continue
            prior_wbs = [
                float(sdata["signals_by_bar"][bt].get("weyl_bias", 0.0))
                for bt in sdata["signals_by_bar"].keys()
                if bt < t
            ]
            prior_mean = float(np.mean(prior_wbs)) if len(prior_wbs) >= 5 else -0.34
            weyl_c = float(sig_info.get("weyl_bias", 0.0)) - prior_mean
            tail_throttle = max(0.85, 1.0 - 0.20 * tail_risk_idx)

        window_size = sig_info["window_size"]
        if min_window_size > 0 and window_size < min_window_size:
            skip_stats["min_window_size_gate"] += 1
            continue
        if min_horizon_vol > 0.0 and (phys_sigma * math.sqrt(max(float(window_size), 1.0))) < min_horizon_vol:
            skip_stats["min_horizon_vol_gate"] += 1
            continue
        v_bar = 0.0
        a_bar = 0.0
        if (enable_reversal_kinematics and reason == "REVERSAL") or (barrier_mode == "m7" and reason == "REVERSAL"):
            vel_arr = compute_weighted_velocity_series(sdata["closes"])
            v_bar = float(vel_arr[t]) if np.isfinite(vel_arr[t]) else 0.0
            a_bar = (
                float(vel_arr[t] - vel_arr[t - 1])
                if (t >= 1 and np.isfinite(vel_arr[t]) and np.isfinite(vel_arr[t - 1]))
                else 0.0
            )
        mean_px = dec_price
        if barrier_mode == "m7":
            s0_m = max(0, t - 59)
            mean_px = float(np.mean(sdata["closes"][s0_m : t + 1]))

        tp_price, sl_raw = compute_barriers(
            direction,
            dec_price,
            sig_info["x_min"],
            sig_info["x_max"],
            sig_info["delta"],
            mu=sig_info["mu"],
            window_size=window_size,
            apply_drift_shift=drift_barriers,
            barrier_mode=barrier_mode,
            vol_blend_alpha=vol_blend_alpha,
            m7_k_tp=m7_k_tp,
            m7_min_rr=DEFAULT_M7_MIN_RR,
            sigma=phys_sigma,
            mean_price=mean_px,
            reason=reason,
            velocity=v_bar,
            acceleration=a_bar,
        )
        if tp_price is None or sl_raw is None:
            continue

        sl_price = sl_raw
        if enable_reversal_kinematics and reason == "REVERSAL":
            v_val = v_bar
            a_val = a_bar
            base_sl_dist = abs(dec_price - sl_raw)
            overshoot_c = 0.0
            if (direction * v_val < 0.0) and (direction * a_val > 0.0) and abs(a_val) > 1e-12:
                tau_star = abs(v_val) / abs(a_val)
                if (tau_star / max(float(window_size), 1.0)) > REVERSAL_MAX_TURNAROUND_RATIO:
                    skip_stats["rev_inflection_gate"] += 1
                    continue
                overshoot_c = min(
                    (v_val * v_val) / (2.0 * abs(a_val)),
                    REVERSAL_MAX_OVERSHOOT_SL_RATIO * base_sl_dist,
                )
            beta_sl_eff = REVERSAL_SL_CUSHION_FRAC
            if has_tstate:
                beta_sl_eff += min(0.15, CONTINUOUS_TAIL_RISK_SL_SCALE * float(sig_info.get("tail_risk_index", 0.0)))
                if float(sig_info.get("spectral_centroid", 0.0)) > CONTINUOUS_HIGH_FREQ_NU:
                    beta_sl_eff = min(0.75, beta_sl_eff + 0.05)
            sl_price = sl_raw - direction * (beta_sl_eff * overshoot_c)
            if not np.isfinite(sl_price) or sl_price <= 0.0:
                continue

        tp_dist = direction * (tp_price - dec_price)
        sl_dist = direction * (dec_price - sl_price)
        if sl_dist <= 0.0 or tp_dist <= 0.0 or (tp_dist / sl_dist) < MIN_RR_RATIO or (tp_dist / dec_price) < MIN_TP_PCT:
            continue

        eff_risk_pct = risk_pct * l2_risk_mult * dd_risk_mult * (tail_throttle if has_tstate else 1.0) * mnig4f_risk_mult
        q_stop = (mtm_equity * eff_risk_pct) / sl_dist
        if enable_vol_target:
            sym_vol20 = max(sym_eff_vol, DEFAULT_VOL_FLOOR)
            q_vol = ((target_vol / math.sqrt(max(vol_m_eff, 1.0))) / sym_vol20) * mtm_equity / dec_price
        else:
            sym_vol20 = sym_eff_vol
            q_vol = float("inf")
        q_cap = (mtm_equity * max_position_pct) / dec_price
        shares = float(math.floor(l_regime * min(q_stop, q_vol, q_cap)))
        if shares < 1.0:
            skip_stats["size_below_1_share"] += 1
            continue

        if apply_fees:
            pos_fee = compute_alpaca_fees_and_costs(shares, dec_price, tp_price, direction, slippage_bps=slippage_bps)
            unit_fee = compute_alpaca_fees_and_costs(1.0, dec_price, tp_price, direction, slippage_bps=slippage_bps)
            if sig_info["delta"] < max(unit_fee["per_share_cost"], pos_fee["per_share_cost"]):
                skip_stats["delta_lt_fees"] += 1
                continue

        w_fil = FILTER_FAMILY_WEIGHTS.get(best_fil, 1.0)
        r2_ref = float(sig_info.get("max_r_sq", r_sq))
        z_r2 = float(np.clip((r2_ref - 0.95) / 0.05, 0.0, 1.0)) if r2_ref >= 0.95 else float(np.clip(r2_ref * 0.5, 0.0, 0.5))
        z_pred_norm = float(np.clip(z_pred, -0.5, 2.0)) / 2.0
        z_stab = 1.0 / (1.0 + coeff_drift)
        z_wf = float(np.clip(l2_e_bayes / 0.30, 0.0, 1.0)) if layer2_mode != "off" else 0.5
        z_weyl = float(np.clip(direction * weyl_c, -1.0, 1.0))
        composite_score = w_fil * (0.30 * z_r2 + 0.25 * z_pred_norm + 0.20 * z_stab + 0.15 * z_wf + 0.10 * z_weyl) + mnig4f_score_bonus
        rr_ratio = tp_dist / sl_dist

        evaluated.append({
            "sym": sym,
            "direction": direction,
            "reason": reason,
            "best_filter": best_fil,
            "l2_tier": l2_tier,
            "l2_n": l2_n,
            "l2_pf": l2_pf,
            "ref_close": dec_price,
            "tp_price": tp_price,
            "sl_price": sl_price,
            "sl_dist": sl_dist,
            "rr_ratio": rr_ratio,
            "shares": shares,
            "risk_dollars": shares * sl_dist,
            "score": composite_score,
            "vol20": sym_vol20,
            "window_size": window_size,
            "rank_key": (composite_score, bin_confirms, rr_ratio),
        })

    evaluated.sort(key=lambda x: x["rank_key"], reverse=True)

    max_portfolio_notional = mtm_equity * portfolio_leverage_cap
    max_heat_dollars = mtm_equity * max_portfolio_heat if max_portfolio_heat > 0 else float("inf")
    max_net_dollars = mtm_equity * max_net_exposure if max_net_exposure > 0 else float("inf")

    admitted = []
    for cand in evaluated:
        if (len(open_syms)) >= eff_max_concurrent:
            skip_stats["max_concurrent"] += 1
            break
        if max_daily_entries > 0 and len(admitted) >= max_daily_entries:
            skip_stats["daily_entry_cap"] += 1
            break

        sym = cand["sym"]
        d = cand["direction"]
        shares = cand["shares"]
        ref_px = cand["ref_close"]
        pos_cost = shares * ref_px

        if total_open_val + pos_cost > max_portfolio_notional:
            skip_stats["leverage_cap"] += 1
            continue

        cand_risk = cand["risk_dollars"]
        if open_heat_dollars + cand_risk > max_heat_dollars:
            rem_heat = max_heat_dollars - open_heat_dollars
            trimmed_sh = float(math.floor(rem_heat / max(cand["sl_dist"], 1e-6)))
            if trimmed_sh < 1.0 or (trimmed_sh / shares) < 0.25:
                skip_stats["heat_cap"] += 1
                continue
            shares = trimmed_sh
            pos_cost = shares * ref_px
            cand_risk = shares * cand["sl_dist"]

        cur_net = gross_long_val - gross_short_val
        new_net = cur_net + (d * pos_cost)
        if abs(new_net) > max_net_dollars and abs(new_net) > abs(cur_net):
            skip_stats["net_exposure_cap"] += 1
            continue

        sec = sector_map.get(sym, "")
        if sec:
            if max_sector_gross > 0 and (sector_gross[sec] + pos_cost) > (mtm_equity * max_sector_gross):
                skip_stats["sector_gross_cap"] += 1
                continue
            new_sec_net = sector_net[sec] + d * pos_cost
            if max_sector_net > 0 and abs(new_sec_net) > (mtm_equity * max_sector_net) and abs(new_sec_net) > abs(sector_net[sec]):
                skip_stats["sector_net_cap"] += 1
                continue

        if enable_corr_throttle and max_corr_cluster > 0 and open_positions:
            corr_cnt = count_correlated_open_positions(
                cand_row=sym_to_row[sym],
                cand_dir=d,
                open_positions=open_positions,
                sym_to_row=sym_to_row,
                ret_mat=ret_mat,
                g_idx=g_idx,
                corr_window=corr_window,
                corr_threshold=corr_threshold,
            )
            if corr_cnt >= max_corr_cluster:
                skip_stats["corr_cluster_cap"] += 1
                continue

        # Core-session 9:31 AM ET collared limit cap (0.5% beyond ref_close, strictly inside TP)
        collar_px = (
            min(ref_px * 1.005, cand["tp_price"] - 0.01)
            if d == 1
            else max(ref_px * 0.995, cand["tp_price"] + 0.01)
        )
        open_guard = (
            f"{cand['sl_price']:.2f} < Open < {cand['tp_price']:.2f}"
            if d == 1
            else f"{cand['tp_price']:.2f} < Open < {cand['sl_price']:.2f}"
        )

        admitted.append({
            "Rank": len(admitted) + 1,
            "Sleeve": "PDE",
            "Date": target_date,
            "Symbol": sym,
            "Side": "BUY" if d == 1 else "SELL",
            "Qty": int(shares),
            "OrderType": "LIMIT_BRACKET_RTH",
            "LimitCollar ($)": round(collar_px, 2),
            "RefClose ($)": round(ref_px, 2),
            "TP ($)": round(cand["tp_price"], 2),
            "SL ($)": round(cand["sl_price"], 2),
            "R/R": round(cand["rr_ratio"], 2),
            "Risk ($)": round(cand_risk, 2),
            "Notional ($)": round(pos_cost, 2),
            "Score": round(cand["score"], 4),
            "BestFilter": cand["best_filter"],
            "Reason": cand["reason"],
            "L2Tier": cand["l2_tier"],
            "L2N": cand["l2_n"],
            "L2PF": round(min(cand["l2_pf"], 99.99), 2),
            "Vol20 (%)": round(cand["vol20"] * 100.0, 1),
            "Sector": sec or "UNMAPPED",
            "OpenGuard": open_guard,
        })

        open_syms.add(sym)
        open_positions.append({
            "sym": sym,
            "direction": d,
            "shares": shares,
            "entry_price": ref_px,
            "risk_dollars": cand_risk,
        })
        total_open_val += pos_cost
        if d == 1:
            gross_long_val += pos_cost
        else:
            gross_short_val += pos_cost
        open_heat_dollars += cand_risk
        if sec:
            sector_gross[sec] += pos_cost
            sector_net[sec] += d * pos_cost

    # Optional Orthogonal Cross-Sectional Momentum Sleeve orders (when bull tape & DD Tier 2 inactive)
    if enable_momentum_sleeve and (not mkt_below_sma200) and (not dd_tier2_active) and mom_top_k > 0 and mom_alloc > 0.0:
        mom_budget = mtm_equity * mom_alloc
        per_mom_notional = mtm_equity * (mom_alloc / max(float(mom_top_k), 1.0))
        mom_lb = 126 if mom_mode == "6-1-sharpe" else 252
        mom_max_v = min(max_stock_vol, 0.50) if max_stock_vol > 0.0 else 0.50
        mom_cands = []
        for sym, sdata in symbols_dict.items():
            if sym in open_syms:
                continue
            t = sdata["ts_to_idx"].get(target_date)
            if t is None or t < mom_lb:
                continue
            if has_trailing_split_discontinuity(sdata["opens"], sdata["highs"], sdata["lows"], sdata["closes"], t, window=260):
                continue
            dec_price = float(sdata["closes"][t])
            if not np.isfinite(dec_price) or dec_price < min_price:
                continue
            sym_vol20 = float(kf_sv_vol_map[sym][t]) if (kf_sv_vol_map is not None and sym in kf_sv_vol_map) else float(sdata["vol20"][t])
            if sym_vol20 < 0.15 or sym_vol20 > mom_max_v:
                continue
            sma200 = float(np.mean(sdata["closes"][max(0, t - 199) : t + 1]))
            if dec_price <= sma200:
                continue
            c_21 = float(sdata["closes"][t - 21])
            c_lb = float(sdata["closes"][t - mom_lb])
            if c_21 <= 0.0 or c_lb <= 0.0:
                continue
            r_mom = (c_21 / c_lb) - 1.0
            if r_mom <= 0.05:
                continue
            phys_sig = compute_base_sigma_at_bar(sdata["closes"], t)
            if phys_sig <= 0.0:
                phys_sig = 0.015
            if mom_mode == "12-1-raw":
                mom_score = r_mom
            elif mom_mode == "52w-high":
                hi252 = float(np.max(sdata["closes"][t - 252 : t + 1]))
                if hi252 <= 0.0:
                    continue
                mom_score = 0.5 * (dec_price / hi252) + 0.5 * min(r_mom, 2.0)
            else:
                mom_score = r_mom / max(phys_sig * math.sqrt(252.0), 0.15)
            mom_cands.append((mom_score, sym, dec_price, phys_sig, sym_vol20))

        mom_cands.sort(key=lambda x: x[0], reverse=True)
        mom_emitted = 0
        mom_notional_used = 0.0
        for mom_score, sym, ref_px, phys_sig, sym_vol20 in mom_cands:
            if mom_emitted >= mom_top_k or len(open_syms) >= eff_max_concurrent or mom_notional_used >= mom_budget:
                break
            sl_pct = float(np.clip(2.5 * max(phys_sig, 0.01) * math.sqrt(float(mom_rebalance_days)), 0.08, 0.20))
            sl_px = ref_px * (1.0 - sl_pct)
            tp_px = ref_px * 5.0
            sl_dist = ref_px - sl_px
            eff_mom_risk = risk_pct * 0.50 * dd_risk_mult
            q_stop = (mtm_equity * eff_mom_risk) / max(sl_dist, 1e-6)
            q_vol = (
                ((target_vol / math.sqrt(max(vol_m_eff, 1.0))) / max(sym_vol20, DEFAULT_VOL_FLOOR)) * mtm_equity / ref_px
                if enable_vol_target
                else float("inf")
            )
            q_cap = min(per_mom_notional, max(mom_budget - mom_notional_used, 0.0)) / ref_px
            shares = float(math.floor(l_regime * min(q_stop, q_vol, q_cap)))
            if shares < 1.0:
                continue
            pos_cost = shares * ref_px
            cand_risk = shares * sl_dist
            if total_open_val + pos_cost > max_portfolio_notional or open_heat_dollars + cand_risk > max_heat_dollars:
                continue
            cur_net = gross_long_val - gross_short_val
            if abs(cur_net + pos_cost) > max_net_dollars and abs(cur_net + pos_cost) > abs(cur_net):
                continue
            sec = sector_map.get(sym, "")
            if sec:
                if max_sector_gross > 0 and (sector_gross[sec] + pos_cost) > (mtm_equity * max_sector_gross):
                    continue
                if max_sector_net > 0 and abs(sector_net[sec] + pos_cost) > (mtm_equity * max_sector_net) and abs(sector_net[sec] + pos_cost) > abs(sector_net[sec]):
                    continue
            if enable_corr_throttle and max_corr_cluster > 0 and open_positions:
                corr_cnt = count_correlated_open_positions(
                    cand_row=sym_to_row[sym], cand_dir=1, open_positions=open_positions,
                    sym_to_row=sym_to_row, ret_mat=ret_mat, g_idx=g_idx,
                    corr_window=corr_window, corr_threshold=corr_threshold,
                )
                if corr_cnt >= max_corr_cluster:
                    continue
            collar_px = min(ref_px * 1.005, tp_px - 0.01)
            admitted.append({
                "Rank": len(admitted) + 1,
                "Sleeve": "MOMENTUM",
                "Date": target_date,
                "Symbol": sym,
                "Side": "BUY",
                "Qty": int(shares),
                "OrderType": "LIMIT_BRACKET_RTH",
                "LimitCollar ($)": round(collar_px, 2),
                "RefClose ($)": round(ref_px, 2),
                "TP ($)": round(tp_px, 2),
                "SL ($)": round(sl_px, 2),
                "R/R": 2.5,
                "Risk ($)": round(cand_risk, 2),
                "Notional ($)": round(pos_cost, 2),
                "Score": round(mom_score, 4),
                "BestFilter": "cs-momentum-6-1",
                "Reason": "MOMENTUM_6_1",
                "L2Tier": "MOMENTUM",
                "L2N": 0,
                "L2PF": 0.0,
                "Vol20 (%)": round(sym_vol20 * 100.0, 1),
                "Sector": sec or "UNMAPPED",
                "OpenGuard": f"{sl_px:.2f} < Open < {tp_px:.2f}",
            })
            open_syms.add(sym)
            open_positions.append({"sym": sym, "direction": 1, "shares": shares, "entry_price": ref_px, "risk_dollars": cand_risk})
            total_open_val += pos_cost
            gross_long_val += pos_cost
            mom_notional_used += pos_cost
            open_heat_dollars += cand_risk
            if sec:
                sector_gross[sec] += pos_cost
                sector_net[sec] += pos_cost
            mom_emitted += 1

    # Optional Orthogonal Sleeve #3 orders (Defensive Low-Vol Quality / Market-Dip Reversal / Residual MR)
    mr_macro_ok = True if mr_mode == "mkt-dip" else (not mkt_below_sma200)
    if enable_mr_sleeve and mr_macro_ok and (not dd_tier2_active) and mr_top_k > 0 and mr_alloc > 0.0:
        slv3_label = "LOW_VOL" if mr_mode == "low-vol" else "MEAN_REV"
        mr_budget = mtm_equity * mr_alloc
        per_mr_notional = mtm_equity * (mr_alloc / max(float(mr_top_k), 1.0))
        k_lb = max(int(mr_lookback), 2)
        sqrt_k = math.sqrt(float(k_lb))
        sqrt_h = math.sqrt(float(max(int(mr_hold_days), 1)))
        mr_max_v = float(mr_max_vol) if mr_mode == "low-vol" else (min(max_stock_vol, 0.55) if max_stock_vol > 0.0 else 0.55)
        mr_min_v = 0.08 if mr_mode == "low-vol" else 0.15
        mkt_rk_cur = ((float(mkt_index[g_idx]) / float(mkt_index[g_idx - k_lb])) - 1.0) if (g_idx >= k_lb and mkt_index[g_idx - k_lb] > 0.0) else 0.0
        mr_cands = []
        if mr_mode != "mkt-dip" or mkt_rk_cur <= mr_mkt_dip:
            for sym, sdata in symbols_dict.items():
                if sym in open_syms:
                    continue
                t = sdata["ts_to_idx"].get(target_date)
                if t is None or t < max(200, k_lb):
                    continue
                if has_trailing_split_discontinuity(sdata["opens"], sdata["highs"], sdata["lows"], sdata["closes"], t):
                    continue
                dec_price = float(sdata["closes"][t])
                if not np.isfinite(dec_price) or dec_price < min_price:
                    continue
                sym_vol20 = float(sdata["vol20"][t])
                if sym_vol20 < mr_min_v or sym_vol20 > mr_max_v:
                    continue
                sym_size_vol = float(kf_sv_vol_map[sym][t]) if (kf_sv_vol_map is not None and sym in kf_sv_vol_map) else sym_vol20
                sma200 = float(np.mean(sdata["closes"][max(0, t - 199) : t + 1]))
                if dec_price <= sma200:
                    continue
                phys_sig = compute_base_sigma_at_bar(sdata["closes"], t)
                if phys_sig <= 0.0:
                    phys_sig = 0.012
                if mr_mode == "low-vol":
                    c126 = float(sdata["closes"][t - 126])
                    if c126 <= 0.0:
                        continue
                    r6 = (dec_price / c126) - 1.0
                    if r6 <= 0.0:
                        continue
                    sc = (1.0 / max(sym_vol20, 0.10)) * (1.0 + min(r6, 0.50))
                    mr_cands.append((sc, sym, dec_price, phys_sig, sym_size_vol))
                else:
                    c_prev = float(sdata["closes"][t - k_lb])
                    if not np.isfinite(c_prev) or c_prev <= 0.0:
                        continue
                    r_k = (dec_price / c_prev) - 1.0
                    min_drop = -0.04 if mr_mode == "mkt-dip" else -0.03
                    if r_k > min_drop:
                        continue
                    if mr_mode == "mkt-dip":
                        drop_val = -r_k
                    else:
                        beta_hat = float(kf_beta_filt[sym_to_row[sym], g_idx]) if kf_beta_filt is not None else 1.0
                        drop_val = -(r_k - beta_hat * mkt_rk_cur)
                    if drop_val <= 0.0:
                        continue
                    mr_z = drop_val / (max(phys_sig, 0.01) * sqrt_k)
                    if mr_z < mr_z_min:
                        continue
                    mr_cands.append((mr_z, sym, dec_price, phys_sig, sym_size_vol))

        mr_cands.sort(key=lambda x: x[0], reverse=True)
        mr_emitted = 0
        mr_notional_used = 0.0
        for mr_z, sym, ref_px, phys_sig, sym_vol20 in mr_cands:
            if mr_emitted >= mr_top_k or len(open_syms) >= eff_max_concurrent or mr_notional_used >= mr_budget:
                break
            sig_h = max(phys_sig, 0.008) * sqrt_h
            if mr_mode == "low-vol":
                tp_px = ref_px * 5.0
                sl_px = ref_px * (1.0 - float(np.clip(2.5 * sig_h, 0.06, 0.15)))
            else:
                tp_px = ref_px * (1.0 + float(np.clip(2.0 * sig_h, 0.05, 0.20)))
                sl_px = ref_px * (1.0 - float(np.clip(2.5 * sig_h, 0.06, 0.15)))
            sl_dist = ref_px - sl_px
            tp_dist = tp_px - ref_px
            eff_mr_risk = risk_pct * 0.50 * dd_risk_mult
            q_stop = (mtm_equity * eff_mr_risk) / max(sl_dist, 1e-6)
            q_vol = (
                ((target_vol / math.sqrt(max(vol_m_eff, 1.0))) / max(sym_vol20, DEFAULT_VOL_FLOOR)) * mtm_equity / ref_px
                if enable_vol_target
                else float("inf")
            )
            q_cap = min(per_mr_notional, max(mr_budget - mr_notional_used, 0.0)) / ref_px
            shares = float(math.floor(l_regime * min(q_stop, q_vol, q_cap)))
            if shares < 1.0:
                continue
            pos_cost = shares * ref_px
            cand_risk = shares * sl_dist
            if total_open_val + pos_cost > max_portfolio_notional or open_heat_dollars + cand_risk > max_heat_dollars:
                continue
            cur_net = gross_long_val - gross_short_val
            if abs(cur_net + pos_cost) > max_net_dollars and abs(cur_net + pos_cost) > abs(cur_net):
                continue
            sec = sector_map.get(sym, "")
            if sec:
                if max_sector_gross > 0 and (sector_gross[sec] + pos_cost) > (mtm_equity * max_sector_gross):
                    continue
                if max_sector_net > 0 and abs(sector_net[sec] + pos_cost) > (mtm_equity * max_sector_net) and abs(sector_net[sec] + pos_cost) > abs(sector_net[sec]):
                    continue
            if enable_corr_throttle and max_corr_cluster > 0 and open_positions:
                corr_cnt = count_correlated_open_positions(
                    cand_row=sym_to_row[sym], cand_dir=1, open_positions=open_positions,
                    sym_to_row=sym_to_row, ret_mat=ret_mat, g_idx=g_idx,
                    corr_window=corr_window, corr_threshold=corr_threshold,
                )
                if corr_cnt >= max_corr_cluster:
                    continue
            collar_px = min(ref_px * 1.005, tp_px - 0.01)
            admitted.append({
                "Rank": len(admitted) + 1,
                "Sleeve": slv3_label,
                "Date": target_date,
                "Symbol": sym,
                "Side": "BUY",
                "Qty": int(shares),
                "OrderType": "LIMIT_BRACKET_RTH",
                "LimitCollar ($)": round(collar_px, 2),
                "RefClose ($)": round(ref_px, 2),
                "TP ($)": round(tp_px, 2),
                "SL ($)": round(sl_px, 2),
                "R/R": 2.5 if mr_mode == "low-vol" else round(tp_dist / max(sl_dist, 1e-6), 2),
                "Risk ($)": round(cand_risk, 2),
                "Notional ($)": round(pos_cost, 2),
                "Score": round(mr_z, 4),
                "BestFilter": f"cs-low-vol-{mr_hold_days}d" if mr_mode == "low-vol" else f"cs-{mr_mode}-{mr_lookback}d",
                "Reason": f"LOW_VOL_{mr_hold_days}D" if mr_mode == "low-vol" else (f"RESID_MR_{mr_lookback}D" if mr_mode == "resid" else f"MKT_DIP_{mr_lookback}D"),
                "L2Tier": slv3_label,
                "L2N": 0,
                "L2PF": 0.0,
                "Vol20 (%)": round(sym_vol20 * 100.0, 1),
                "Sector": sec or "UNMAPPED",
                "OpenGuard": f"{sl_px:.2f} < Open < {tp_px:.2f}",
            })
            open_syms.add(sym)
            open_positions.append({"sym": sym, "direction": 1, "shares": shares, "entry_price": ref_px, "risk_dollars": cand_risk})
            total_open_val += pos_cost
            gross_long_val += pos_cost
            mr_notional_used += pos_cost
            open_heat_dollars += cand_risk
            if sec:
                sector_gross[sec] += pos_cost
                sector_net[sec] += pos_cost
            mr_emitted += 1

    if _collect_only:
        return admitted

    # If 0 orders were admitted on target_date, walk back to the latest prior day with >= 1 order
    requested_g_idx = _precomputed["requested_g_idx"]
    if not admitted and g_idx > 0 and (requested_g_idx - g_idx) < _max_fallback_days:
        return emit_today_orders(
            symbols_dict=symbols_dict,
            as_of_date=sorted_dates[g_idx - 1],
            capital=capital,
            peak_equity=peak_equity,
            positions_csv=positions_csv,
            sector_map=sector_map,
            orders_csv=orders_csv,
            max_position_pct=max_position_pct,
            max_concurrent=max_concurrent,
            max_daily_entries=max_daily_entries,
            max_portfolio_heat=max_portfolio_heat,
            portfolio_leverage_cap=portfolio_leverage_cap,
            min_abs_sum=min_abs_sum,
            min_filter_votes=min_filter_votes,
            min_window_size=min_window_size,
            min_horizon_vol=min_horizon_vol,
            apply_fees=apply_fees,
            slippage_bps=slippage_bps,
            transform_mode=transform_mode,
            min_r2=min_r2,
            max_coeff_drift=max_coeff_drift,
            min_pred_z=min_pred_z,
            require_binary_confirm=require_binary_confirm,
            drift_barriers=drift_barriers,
            barrier_mode=barrier_mode,
            vol_blend_alpha=vol_blend_alpha,
            m7_k_tp=m7_k_tp,
            min_price=min_price,
            layer2_mode=layer2_mode,
            l2_min_pf=l2_min_pf,
            enable_momentum_sleeve=enable_momentum_sleeve,
            mom_alloc=mom_alloc,
            mom_top_k=mom_top_k,
            mom_rebalance_days=mom_rebalance_days,
            mom_mode=mom_mode,
            enable_mr_sleeve=enable_mr_sleeve,
            mr_mode=mr_mode,
            mr_alloc=mr_alloc,
            mr_top_k=mr_top_k,
            mr_lookback=mr_lookback,
            mr_hold_days=mr_hold_days,
            mr_z_min=mr_z_min,
            mr_mkt_dip=mr_mkt_dip,
            mr_max_vol=mr_max_vol,
            cash_yield_mode=cash_yield_mode,
            cash_yield_rate=cash_yield_rate,
            enable_vol_target=enable_vol_target,
            target_vol=target_vol,
            vol_m_eff=vol_m_eff,
            risk_pct=risk_pct,
            max_net_exposure=max_net_exposure,
            max_sector_gross=max_sector_gross,
            max_sector_net=max_sector_net,
            enable_corr_throttle=enable_corr_throttle,
            corr_window=corr_window,
            corr_threshold=corr_threshold,
            max_corr_cluster=max_corr_cluster,
            enable_regime_overlay=enable_regime_overlay,
            enable_dd_breaker=enable_dd_breaker,
            dd_tier1_pct=dd_tier1_pct,
            dd_tier2_pct=dd_tier2_pct,
            enable_reversal_kinematics=enable_reversal_kinematics,
            reason_mode=reason_mode,
            require_filters=require_filters,
            short_regime=short_regime,
            long_rev_bear_gate=long_rev_bear_gate,
            max_stock_vol=max_stock_vol,
            directional_layer2=directional_layer2,
            allow_cold_start=allow_cold_start,
            mnig4f_mode=mnig4f_mode,
            mnig4f_window=mnig4f_window,
            mnig4f_high_mult=mnig4f_high_mult,
            mnig4f_low_mult=mnig4f_low_mult,
            ach_osc_mode=ach_osc_mode,
            ach_osc_window=ach_osc_window,
            ach_osc_vol_max=ach_osc_vol_max,
            ach_osc_rsi_max=ach_osc_rsi_max,
            enable_kalman_sv=enable_kalman_sv,
            kalman_sv_q=kalman_sv_q,
            enable_kalman_tvp_beta_mr=enable_kalman_tvp_beta_mr,
            kalman_beta_q=kalman_beta_q,
            enable_kalman_llt_bear=enable_kalman_llt_bear,
            kalman_llt_q_slope=kalman_llt_q_slope,
            enable_volume_gate=enable_volume_gate,
            volume_gate_window=volume_gate_window,
            volume_gate_baseline=volume_gate_baseline,
            enable_live_check=enable_live_check,
            _precomputed=_precomputed,
            _requested_date=_requested_date,
            _max_fallback_days=_max_fallback_days,
        )

    live_status = None
    if admitted and enable_live_check:
        live_status = annotate_orders_live_feasibility(admitted, min_rr=MIN_RR_RATIO)

    fallback_note = (
        f"  [Fallback from {_requested_date}: 0 orders on {_requested_date}]"
        if (_requested_date and target_date != _requested_date)
        else ""
    )
    print("\n" + "=" * 125)
    print(
        f"  PRODUCTION DAILY ORDER BLOTTER — Decision Close: {target_date}{fallback_note}  "
        f"(Execute Core Session 9:31 AM ET, extended_hours=False)"
    )
    mkt_regime_lbl = (
        "BEAR (<SMA200 & LLT<0)"
        if (sma200_bear_today and llt_bear_today)
        else (
            "BEAR (<SMA200)"
            if sma200_bear_today
            else ("BEAR (Kalman LLT<0)" if llt_bear_today else ("WEAK (<SMA50)" if mkt_below_sma50_neg else "BULL"))
        )
    )
    print(
        f"  Account Equity: ${mtm_equity:,.2f} | Peak: ${hwm:,.2f} (DD: {cur_dd_pct:.2f}%) | "
        f"Live Open: {len(live_open)} | Market Proxy: {mkt_regime_lbl}"
    )
    print("=" * 125)
    if admitted:
        df_ord = pd.DataFrame(admitted)
        print(df_ord.to_string(index=False))
        if live_status is not None:
            if live_status.get("checked"):
                c = live_status["counts"]
                print(
                    f"\n[LIVE] Alpaca Feasibility ({live_status['feed']}): "
                    f"{c.get('YES', 0)} YES | {c.get('CHASING', 0)} CHASING | "
                    f"{c.get('NO', 0)} NO | {c.get('UNKNOWN', 0)} UNKNOWN"
                )
            elif live_status.get("reason") not in ("keys_not_set", "no_orders"):
                print(f"\n[WARN] Live Alpaca feasibility check skipped ({live_status['reason']}).")
        if orders_csv:
            out_ord = Path(orders_csv)
            out_ord.parent.mkdir(parents=True, exist_ok=True)
            df_ord.to_csv(out_ord, index=False)
            print(f"[INFO] Emitted {len(admitted)} order(s) to {orders_csv}.")
    else:
        print(f"  [INFO] 0 orders admitted on {target_date} (qualified pre-throttle: {len(evaluated)}).")
        if orders_csv:
            out_ord = Path(orders_csv)
            out_ord.parent.mkdir(parents=True, exist_ok=True)
            pd.DataFrame(columns=[
                "Rank", "Sleeve", "Date", "Symbol", "Side", "Qty", "OrderType", "LimitCollar ($)",
                "RefClose ($)", "TP ($)", "SL ($)", "R/R", "Risk ($)", "Notional ($)",
                "Score", "BestFilter", "Reason", "L2Tier", "L2N", "L2PF", "Vol20 (%)",
                "Sector", "OpenGuard",
            ]).to_csv(out_ord, index=False)
            print(f"[INFO] Wrote empty order blotter header to {orders_csv}.")
    if skip_stats:
        print(f"  Guardrail Skips: {dict(skip_stats)}")
    if cash_yield_mode != "off":
        idle_cash_est = max(0.0, mtm_equity - total_open_val)
        idle_pct = (idle_cash_est / max(mtm_equity, 1.0)) * 100.0
        ann_rf_cur = get_annual_cash_yield(target_date, cash_yield_mode, cash_yield_rate) * 100.0
        print(f"  Idle-Cash T-Bill Sweep (SGOV/BIL): ${idle_cash_est:,.2f} ({idle_pct:.1f}% of equity @ ~{ann_rf_cur:.2f}% ann.)")
    print("=" * 125 + "\n")
    return admitted


def run_stress_test_suite(
    symbols_dict: dict,
    base_kwargs: dict,
    stress_csv: str = None,
    market_cache: tuple = None,
    mnig4f_engine=None,
    ach_osc_engine=None,
    kalman_cache: dict = None,
    full_sample_res: dict = None,
) -> list:
    """
    Production robustness validation suite:
      1. Walk-Forward Split Validation (In-Sample <= 2021 vs. Out-of-Sample Holdout >= 2022,
         plus Post-Warmup 2019-2022 vs. 2023-2026) with zero cross-period leakage.
      2. Slippage & Transaction-Cost Sensitivity (0, 5, 10, 15, 25 bps per leg).
      3. Parameter Stability Plateau (corr_threshold, vol_m_eff, and sizing pairs).
    """
    if market_cache is None:
        all_dates_set = set()
        for sdata in symbols_dict.values():
            all_dates_set.update(str(d) for d in sdata["timestamps"])
        sorted_dates = sorted(all_dates_set)
        aligned = build_aligned_market_matrices(symbols_dict, sorted_dates)
        market_cache = (*aligned, sorted_dates)
    if mnig4f_engine is None and base_kwargs.get("mnig4f_mode", DEFAULT_MNIG4F_MODE) != "off":
        mnig4f_engine = FourFactorMNIGEngine(
            sym_to_row=market_cache[0],
            ret_mat=market_cache[3],
            sector_map=base_kwargs.get("sector_map"),
            window=base_kwargs.get("mnig4f_window", DEFAULT_MNIG4F_WINDOW),
        )
    if ach_osc_engine is None and base_kwargs.get("ach_osc_mode", DEFAULT_ACH_OSC_MODE) != "off":
        ach_osc_engine = OscillatorACHEngine(
            symbols_dict=symbols_dict,
            window=base_kwargs.get("ach_osc_window", DEFAULT_ACH_OSC_WINDOW),
        )
    if kalman_cache is None:
        kalman_cache = build_kalman_portfolio_state(
            symbols_dict=symbols_dict,
            ret_mat=market_cache[3],
            mkt_ret=market_cache[4],
            mkt_index=market_cache[5],
            enable_kalman_sv=base_kwargs.get("enable_kalman_sv", DEFAULT_ENABLE_KALMAN_SV),
            kalman_sv_q=base_kwargs.get("kalman_sv_q", DEFAULT_KALMAN_SV_Q),
            enable_kalman_tvp_beta_mr=base_kwargs.get("enable_kalman_tvp_beta_mr", DEFAULT_ENABLE_KALMAN_TVP_BETA_MR),
            kalman_beta_q=base_kwargs.get("kalman_beta_q", DEFAULT_KALMAN_BETA_Q),
            enable_kalman_llt_bear=base_kwargs.get("enable_kalman_llt_bear", DEFAULT_ENABLE_KALMAN_LLT_BEAR),
            kalman_llt_q_slope=base_kwargs.get("kalman_llt_q_slope", DEFAULT_KALMAN_LLT_Q_SLOPE),
        )

    scenarios = [
        # 1. Walk-Forward Splits
        ("WF Split", "Full Sample (All Dates)", dict()),
        ("WF Split", "In-Sample (<= 2021-12-31)", dict(end_date="2021-12-31")),
        ("WF Split", "OOS Holdout (>= 2022-01-01)", dict(start_date="2022-01-01")),
        ("WF Split", "Post-Warmup A (2019-2022)", dict(start_date="2019-01-01", end_date="2022-12-31")),
        ("WF Split", "Post-Warmup B (2023-2026)", dict(start_date="2023-01-01")),
        # 2. Slippage Sensitivity
        ("Slippage", "0 bps / leg (Frictionless)", dict(apply_fees=False, slippage_bps=0.0)),
        ("Slippage", "5 bps / leg (Base Model)", dict(apply_fees=True, slippage_bps=5.0)),
        ("Slippage", "10 bps / leg (2x Spread)", dict(apply_fees=True, slippage_bps=10.0)),
        ("Slippage", "15 bps / leg (3x Spread)", dict(apply_fees=True, slippage_bps=15.0)),
        ("Slippage", "25 bps / leg (Severe Stress)", dict(apply_fees=True, slippage_bps=25.0)),
        # 3. Parameter Stability Plateau
        ("Plateau", "corr_threshold = 0.55", dict(corr_threshold=0.55)),
        ("Plateau", "corr_threshold = 0.75", dict(corr_threshold=0.75)),
        ("Plateau", "vol_m_eff = 6", dict(vol_m_eff=6.0)),
        ("Plateau", "vol_m_eff = 12", dict(vol_m_eff=12.0)),
        ("Plateau", "Sizing 5% pos / 1% risk", dict(max_position_pct=0.05, risk_pct=0.01)),
        ("Plateau", "Sizing 12% pos / 2.5% risk", dict(max_position_pct=0.12, risk_pct=0.025)),
    ]

    rows = []
    print("\n" + "=" * 125)
    print("  PRODUCTION ROBUSTNESS STRESS TEST — WALK-FORWARD SPLITS, SLIPPAGE SENSITIVITY & PARAMETER PLATEAU")
    print("=" * 125)
    hdr = f"{'Category':<10} | {'Scenario':<30} | {'Trd':>4} | {'WR%':>5} | {'PF':>5} | {'Ret%':>7} | {'CAGR%':>6} | {'Vol%':>5} | {'Sharpe':>6} | {'MaxDD%':>6} | {'Calmar':>6} | {'Fee%':>5}"
    print(hdr)
    print("-" * len(hdr))

    for cat, label, overrides in scenarios:
        can_reuse_full = (
            full_sample_res is not None
            and (
                (not overrides)
                or (
                    label == "5 bps / leg (Base Model)"
                    and base_kwargs.get("apply_fees", True)
                    and abs(float(base_kwargs.get("slippage_bps", SLIPPAGE_BPS)) - 5.0) < 1e-9
                )
            )
        )
        if can_reuse_full:
            r = full_sample_res
        else:
            kw = dict(base_kwargs)
            kw.update(overrides)
            kw["market_cache"] = market_cache
            if mnig4f_engine is not None:
                kw["mnig4f_engine"] = mnig4f_engine
            if ach_osc_engine is not None:
                kw["ach_osc_engine"] = ach_osc_engine
            kw["kalman_cache"] = kalman_cache
            r = run_portfolio_backtest(symbols_dict=symbols_dict, **kw)
        i = r.get("inst", {})
        rec = {
            "Category": cat,
            "Scenario": label,
            "Start": i.get("start_date", ""),
            "End": i.get("end_date", ""),
            "Trades": r["trades"],
            "Win Rate (%)": round(r["win_rate"], 2),
            "Profit Factor": round(r["profit_factor"], 3),
            "Return (%)": round(r["return_pct"], 2),
            "CAGR (%)": round(i.get("cagr_pct", 0.0), 2),
            "Ann Vol (%)": round(i.get("ann_vol_pct", 0.0), 2),
            "Sharpe": round(i.get("sharpe", 0.0), 3),
            "MTM Max DD (%)": round(i.get("mtm_max_dd", 0.0), 2),
            "Calmar": round(i.get("calmar", 0.0), 3),
            "Beta": round(i.get("realized_beta", 0.0), 3),
            "Ann Fee Drag (%)": round(i.get("ann_fee_drag_pct", 0.0), 2),
        }
        rows.append(rec)
        print(
            f"{cat:<10} | {label:<30} | {rec['Trades']:>4} | {rec['Win Rate (%)']:>5.1f} | "
            f"{rec['Profit Factor']:>5.3f} | {rec['Return (%)']:>+7.2f} | {rec['CAGR (%)']:>+6.2f} | "
            f"{rec['Ann Vol (%)']:>5.2f} | {rec['Sharpe']:>+6.3f} | {rec['MTM Max DD (%)']:>6.2f} | "
            f"{rec['Calmar']:>+6.3f} | {rec['Ann Fee Drag (%)']:>5.2f}"
        )

    print("=" * 125)
    if stress_csv:
        out_s = Path(stress_csv)
        out_s.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(rows).to_csv(out_s, index=False)
        print(f"[INFO] Stress test report saved to {stress_csv} ({len(rows)} scenarios).\n")
    return rows


def _rebuild_directional_baseline_task(task_tuple):
    """Fast worker that reads ONLY the 3 baseline CSVs for one symbol to produce 6-tuple directional baseline_events."""
    sym, base_paths, timestamps, opens, highs, lows, closes, ts_to_idx = task_tuple
    baseline_by_bar = defaultdict(list)
    for csv_path in base_paths:
        try:
            with open(csv_path, "r", encoding="utf-8") as f:
                header_line = f.readline()
                if not header_line:
                    continue
                cols = [c.strip().lower() for c in header_line.split(",")]
                col_idx = {c: i for i, c in enumerate(cols)}
                i_ts = col_idx["timestamp"]
                i_mu = col_idx.get("μ", -1)
                i_sigma = col_idx.get("σ", -1)
                i_delta = col_idx.get("δ", -1)
                i_sig = col_idx["signal"]
                i_win = col_idx["window_size"]
                i_r = col_idx.get("r", -1)
                i_xmin = col_idx["x_min"]
                i_xmax = col_idx["x_max"]
                for line in f:
                    if ",0," in line:
                        parts = line.rstrip("\r\n").split(",")
                        if len(parts) <= i_xmax or parts[i_sig] == "0":
                            continue
                    else:
                        parts = line.rstrip("\r\n").split(",")
                        if len(parts) <= i_xmax:
                            continue
                    sig_str = parts[i_sig]
                    if sig_str not in ("1", "-1", "1.0", "-1.0"):
                        continue
                    t_idx = ts_to_idx.get(parts[i_ts][:10])
                    if t_idx is None:
                        continue
                    w = int(float(parts[i_win]))
                    if w < 1:
                        continue
                    baseline_by_bar[t_idx].append((
                        int(float(sig_str)),
                        w,
                        float(parts[i_xmin]),
                        float(parts[i_xmax]),
                        float(parts[i_delta]) if i_delta >= 0 and parts[i_delta] else 0.0,
                        float(parts[i_mu]) if i_mu >= 0 and parts[i_mu] else 0.0,
                        float(parts[i_sigma]) if i_sigma >= 0 and parts[i_sigma] else 0.01,
                        float(parts[i_r]) if i_r >= 0 and parts[i_r] else 0.0,
                    ))
        except Exception:
            continue
    events = simulate_baseline_events_from_arrays(
        timestamps, opens, highs, lows, closes, baseline_by_bar
    )
    return sym, events


def resolve_cache_dir(fallback_dir: Path, override_dir: str = None) -> Path:
    """
    Resolve cache/temporary directory using:
      1. Explicit --cache-dir override
      2. $CACHE_DIR environment variable (exported by env.sh)
      3. Fallback directory (ensemble_path)
    """
    raw = (override_dir or "").strip() or os.environ.get("CACHE_DIR", "").strip()
    if raw:
        candidate = Path(raw).expanduser()
        try:
            candidate.mkdir(parents=True, exist_ok=True)
            if candidate.is_dir() and os.access(candidate, os.W_OK):
                return candidate
            print(f"[WARN] CACHE_DIR '{candidate}' is not writable; falling back to {fallback_dir}.")
        except Exception as e:
            print(f"[WARN] Could not prepare CACHE_DIR '{candidate}' ({e}); falling back to {fallback_dir}.")
    return fallback_dir


def ensure_directional_baseline_events(symbols_dict: dict, ensemble_path: Path, cache_file: Path, cache_workers: int = 1):
    """Upgrade cached 5-tuple baseline_events to 6-tuple directional events by reading only baseline CSVs."""
    needs_upgrade = False
    for sdata in symbols_dict.values():
        evs = sdata.get("baseline_events", [])
        if evs:
            if len(evs[0]) < 6:
                needs_upgrade = True
            break
    if not needs_upgrade:
        return

    base_map = defaultdict(list)
    for gen_name in GENERATOR_NAMES:
        bdir = ensemble_path / gen_name / PLAY_BASELINE_FILTER
        if not bdir.is_dir():
            continue
        bdir_str = str(bdir)
        for fname in os.listdir(bdir_str):
            if fname.endswith(".csv") and not fname.startswith("._"):
                sym = fname[:-4]
                if sym in symbols_dict:
                    base_map[sym].append(os.path.join(bdir_str, fname))

    tasks = []
    for sym, paths in sorted(base_map.items()):
        s = symbols_dict[sym]
        tasks.append((sym, paths, s["timestamps"], s["opens"], s["highs"], s["lows"], s["closes"], s["ts_to_idx"]))

    n_workers = max(1, int(cache_workers)) if cache_workers else 1
    print(f"Upgrading Layer 2 baseline events with trade direction across {len(tasks)} symbols (baseline CSVs only)...")
    if n_workers == 1:
        upgraded = [_rebuild_directional_baseline_task(t) for t in tasks]
    else:
        with Pool(n_workers) as pool:
            upgraded = list(pool.imap_unordered(_rebuild_directional_baseline_task, tasks, chunksize=8))
    for sym, evs in upgraded:
        symbols_dict[sym]["baseline_events"] = evs
    try:
        tmp_file = cache_file.parent / f"{cache_file.name}.tmp"
        with open(tmp_file, "wb", buffering=4 * 1024 * 1024) as f:
            pickle.dump(symbols_dict, f, protocol=pickle.HIGHEST_PROTOCOL)
        os.replace(tmp_file, cache_file)
        print(f"Updated cache with directional baseline events: {cache_file}.")
    except Exception as e:
        print(f"[WARN] Could not save upgraded cache: {e}")


def load_or_build_symbols_cache(
    ensemble_path: Path,
    filter_mode: str,
    transform_mode: str,
    refresh_cache: bool,
    need_directional_layer2: bool = False,
    quiet: bool = False,
    cache_workers: int = 1,
    cache_dir: str = None,
):
    present_generators = {
        gen_name
        for gen_name in GENERATOR_NAMES
        if (ensemble_path / gen_name).is_dir()
    }
    present_h_filters = {
        fil_name
        for gen_name in GENERATOR_NAMES
        for fil_name in TRANSFORM_FILTER_NAMES
        if (ensemble_path / gen_name / fil_name).is_dir()
    }
    g_count = len(present_generators) if present_generators else len(GENERATOR_NAMES)
    h_count = len(present_h_filters) if present_h_filters else len(TRANSFORM_FILTER_NAMES)
    g_suffix = "" if g_count == 3 else f"_g{g_count}"
    if transform_mode == "continuous":
        cache_tag = f"{CACHE_SCHEMA_VERSION}_continuous_h{h_count}{g_suffix}"
    elif filter_mode == "all":
        cache_tag = f"{CACHE_SCHEMA_VERSION}_binary_h{h_count}{g_suffix}"
    else:
        cache_tag = f"{CACHE_SCHEMA_VERSION}_binary_{filter_mode}{g_suffix}"

    target_cache_dir = resolve_cache_dir(ensemble_path, override_dir=cache_dir)
    cache_fname = f".signal_sum_cache_{cache_tag}.pkl"
    cache_file = target_cache_dir / cache_fname

    if cache_file.exists() and not refresh_cache:
        try:
            with open(cache_file, "rb", buffering=4 * 1024 * 1024) as f:
                symbols_dict = pickle.load(f)
            if not quiet:
                print(f"Loaded {len(symbols_dict)} symbols from cache {cache_file}.")
            if need_directional_layer2:
                ensure_directional_baseline_events(symbols_dict, ensemble_path, cache_file, cache_workers=cache_workers)
            return symbols_dict
        except Exception:
            pass

    t_build0 = os.times().elapsed
    symbol_map = fast_discover_symbol_files(ensemble_path, filter_mode, transform_mode, include_baseline=True)
    tasks = [(sym, entries) for sym, entries in sorted(symbol_map.items())]
    n_workers = max(1, int(cache_workers)) if cache_workers else 1
    loader_fn = load_symbol_continuous_transform_task if transform_mode == "continuous" else load_symbol_ensemble_sum_task
    mode_lbl = "continuous transform state" if transform_mode == "continuous" else "binary transform signals"
    print(
        f"Loading {mode_lbl} + Layer 2 baseline events across {len(tasks)} symbols "
        f"in {ensemble_path} using {n_workers} worker(s) (cache -> {cache_file})..."
    )
    if n_workers == 1:
        loaded = []
        n_total = len(tasks)
        for idx_t, task in enumerate(tasks, 1):
            loaded.append(loader_fn(task))
            if idx_t % 100 == 0 or idx_t == n_total:
                el = max(os.times().elapsed - t_build0, 1e-6)
                eta = el * (n_total - idx_t) / idx_t
                print(f"  [cache] {idx_t:4d}/{n_total} symbols ({el:.1f}s elapsed, ~{eta:.0f}s remaining)", flush=True)
    else:
        loaded = []
        n_total = len(tasks)
        with Pool(n_workers) as pool:
            for idx_t, item in enumerate(pool.imap_unordered(loader_fn, tasks, chunksize=8), 1):
                loaded.append(item)
                if idx_t % 100 == 0 or idx_t == n_total:
                    el = max(os.times().elapsed - t_build0, 1e-6)
                    eta = el * (n_total - idx_t) / idx_t
                    print(f"  [cache] {idx_t:4d}/{n_total} symbols ({el:.1f}s elapsed, ~{eta:.0f}s remaining)", flush=True)

    symbols_dict = {s["symbol"]: s for s in loaded if s is not None}
    dt_parse = os.times().elapsed - t_build0
    print(f"Loaded {len(symbols_dict)} symbols with non-baseline transform signals + baseline history in {dt_parse:.1f}s.")
    try:
        tmp_file = target_cache_dir / f"{cache_fname}.tmp"
        with open(tmp_file, "wb", buffering=4 * 1024 * 1024) as f:
            pickle.dump(symbols_dict, f, protocol=pickle.HIGHEST_PROTOCOL)
        os.replace(tmp_file, cache_file)
        print(f"Saved cache to {cache_file}.")
    except Exception as e:
        print(f"[WARN] Could not write cache {cache_file}: {e}")
    return symbols_dict


def main():
    args = parse_args()
    if args.no_kalman:
        args.enable_kalman_sv = False
        args.enable_kalman_tvp_beta_mr = False
        args.enable_kalman_llt_bear = False
    sector_map = load_sector_map(args.sector_csv)

    raw_rf = (args.require_filter or "").strip()
    require_filters = (
        ()
        if not raw_rf or raw_rf.lower() in ("any", "none", "all")
        else tuple(f.strip() for f in raw_rf.split(",") if f.strip())
    )

    if args.emit_today_orders:
        symbols_dict = load_or_build_symbols_cache(
            Path(args.ensemble_dir),
            args.filter_mode,
            args.transform_mode,
            args.refresh_cache,
            need_directional_layer2=args.directional_layer2,
            quiet=True,
            cache_workers=args.cache_workers,
            cache_dir=args.cache_dir,
        )
        emit_today_orders(
            symbols_dict=symbols_dict,
            as_of_date=args.as_of_date,
            capital=args.capital,
            peak_equity=args.peak_equity,
            positions_csv=args.positions_csv,
            sector_map=sector_map,
            orders_csv=args.orders_csv,
            max_position_pct=args.max_position_pct,
            max_concurrent=args.max_concurrent,
            max_daily_entries=args.max_daily_entries,
            max_portfolio_heat=args.max_portfolio_heat,
            portfolio_leverage_cap=args.leverage_cap,
            min_abs_sum=args.min_abs_sum,
            min_filter_votes=args.min_filter_votes,
            min_window_size=args.min_window_size,
            min_horizon_vol=args.min_horizon_vol,
            apply_fees=args.apply_fees,
            slippage_bps=args.slippage_bps,
            transform_mode=args.transform_mode,
            min_r2=args.min_r2,
            max_coeff_drift=args.max_coeff_drift,
            min_pred_z=args.min_pred_z,
            require_binary_confirm=args.require_binary_confirm,
            drift_barriers=args.drift_barriers,
            barrier_mode=args.barrier_mode,
            vol_blend_alpha=args.vol_blend_alpha,
            m7_k_tp=args.m7_k_tp,
            min_price=args.min_price,
            layer2_mode=args.layer2_mode,
            l2_min_pf=args.l2_min_pf,
            enable_momentum_sleeve=args.enable_momentum_sleeve,
            mom_alloc=args.mom_alloc,
            mom_top_k=args.mom_top_k,
            mom_rebalance_days=args.mom_rebalance_days,
            mom_mode=args.mom_mode,
            enable_mr_sleeve=args.enable_mr_sleeve,
            mr_mode=args.mr_mode,
            mr_alloc=args.mr_alloc,
            mr_top_k=args.mr_top_k,
            mr_lookback=args.mr_lookback,
            mr_hold_days=args.mr_hold_days,
            mr_z_min=args.mr_z_min,
            mr_mkt_dip=args.mr_mkt_dip,
            mr_max_vol=args.mr_max_vol,
            cash_yield_mode=args.cash_yield_mode,
            cash_yield_rate=args.cash_yield_rate,
            enable_vol_target=args.enable_vol_target,
            target_vol=args.target_vol,
            vol_m_eff=args.vol_m_eff,
            risk_pct=args.risk_pct,
            max_net_exposure=args.max_net_exposure,
            max_sector_gross=args.max_sector_gross,
            max_sector_net=args.max_sector_net,
            enable_corr_throttle=args.enable_corr_throttle,
            corr_window=args.corr_window,
            corr_threshold=args.corr_threshold,
            max_corr_cluster=args.max_corr_cluster,
            enable_regime_overlay=args.enable_regime_overlay,
            enable_dd_breaker=args.enable_dd_breaker,
            dd_tier1_pct=args.dd_tier1,
            dd_tier2_pct=args.dd_tier2,
            enable_reversal_kinematics=args.enable_reversal_kinematics,
            reason_mode=args.reason_mode,
            require_filters=require_filters,
            short_regime=args.short_regime,
            long_rev_bear_gate=args.long_rev_bear_gate,
            max_stock_vol=args.max_stock_vol,
            directional_layer2=args.directional_layer2,
            allow_cold_start=args.allow_cold_start,
            mnig4f_mode=args.mnig4f_mode,
            mnig4f_window=args.mnig4f_window,
            mnig4f_high_mult=args.mnig4f_high_mult,
            mnig4f_low_mult=args.mnig4f_low_mult,
            ach_osc_mode=args.ach_osc_mode,
            ach_osc_window=args.ach_osc_window,
            ach_osc_vol_max=args.ach_osc_vol_max,
            ach_osc_rsi_max=args.ach_osc_rsi_max,
            enable_kalman_sv=args.enable_kalman_sv,
            kalman_sv_q=args.kalman_sv_q,
            enable_kalman_tvp_beta_mr=args.enable_kalman_tvp_beta_mr,
            kalman_beta_q=args.kalman_beta_q,
            enable_kalman_llt_bear=args.enable_kalman_llt_bear,
            kalman_llt_q_slope=args.kalman_llt_q_slope,
            enable_volume_gate=args.enable_volume_gate,
            volume_gate_window=args.volume_gate_window,
            volume_gate_baseline=args.volume_gate_baseline,
            enable_live_check=args.enable_live_check,
            lookback_days=args.lookback_days,
            feasible_only=args.feasible_only,
        )
        return

    print("=" * 115)
    print("  ALPACA INSTITUTIONAL SHARED-CAPITAL PORTFOLIO BACKTEST (LAYERS 2-6)")
    print(
        f"  Capital: ${args.capital:,.2f} | Transform: {args.transform_mode} | Layer 2: {args.layer2_mode} "
        f"(min_pf={args.l2_min_pf:.2f}, dir={args.directional_layer2}, cold_start={args.allow_cold_start}) | Compound: {args.compound} | Fees: {args.apply_fees}"
    )
    print(
        f"  Sleeves:      PDE=ON | Momentum={args.enable_momentum_sleeve} "
        f"(mode={args.mom_mode}, alloc={args.mom_alloc*100:.0f}%, top_k={args.mom_top_k}, rebal={args.mom_rebalance_days}d) "
        f"| Sleeve3={args.enable_mr_sleeve} (mode={args.mr_mode}, hold={args.mr_hold_days}d, alloc={args.mr_alloc*100:.0f}%, top_k={args.mr_top_k}) "
        f"| CashSweep={args.cash_yield_mode}"
    )
    print(
        f"  Signal Gates: Direction=signal (both; short_regime={args.short_regime}, long_rev_gate={args.long_rev_bear_gate}, max_vol={args.max_stock_vol*100:.0f}%) "
        f"| Reason={args.reason_mode} | ReqFilter={list(require_filters) if require_filters else 'ANY'} | Timeout={args.timeout}"
    )
    print(
        f"  Barriers:     Mode={args.barrier_mode} (alpha={args.vol_blend_alpha:.2f}, k_tp={args.m7_k_tp:.2f}, "
        f"min_rr={DEFAULT_M7_MIN_RR:.2f}, drift={args.drift_barriers})"
    )
    print(
        f"  Layer 3: MaxConcurrent={args.max_concurrent} | MaxDaily={args.max_daily_entries} "
        f"| MaxHeat={args.max_portfolio_heat*100:.1f}% | LevCap={args.leverage_cap:.2f}x | MinAbsSum={args.min_abs_sum} | MinVotes={args.min_filter_votes} "
        f"| MinW={args.min_window_size} | MinHVol={args.min_horizon_vol*100:.1f}%"
    )
    print(
        f"  Layer 4: VolTarget={args.target_vol*100:.0f}% (on={args.enable_vol_target}, M_eff={args.vol_m_eff:.0f}) "
        f"| RiskPct={args.risk_pct*100:.2f}% | MaxPos={args.max_position_pct*100:.1f}% "
        f"| 4F-MNIG={args.mnig4f_mode} (W={args.mnig4f_window}, {args.mnig4f_high_mult:.2f}x/{args.mnig4f_low_mult:.2f}x) "
        f"| 4Osc-ACH={args.ach_osc_mode} (W={args.ach_osc_window}, vol<{args.ach_osc_vol_max:.2f})"
    )
    print(
        f"  Layer 5/6: MaxNet={args.max_net_exposure*100:.0f}% | CorrThrottle={args.enable_corr_throttle} "
        f"(rho>={args.corr_threshold:.2f}, max={args.max_corr_cluster}) | Sectors={len(sector_map)} "
        f"| Regime={args.enable_regime_overlay} | DDBreaker={args.enable_dd_breaker} ({args.dd_tier1:.0f}%/{args.dd_tier2:.0f}%) "
        f"| Cooldown={args.reentry_cooldown}d"
    )
    print(
        f"  Kalman Ch.11: HRS-SV={args.enable_kalman_sv} (Q={args.kalman_sv_q:.3f}, R=pi^2/8) "
        f"| TVP-Beta-MR={args.enable_kalman_tvp_beta_mr} (q={args.kalman_beta_q:.0e}) "
        f"| LLT-Bear={args.enable_kalman_llt_bear} (q={args.kalman_llt_q_slope:.0e}) "
        f"| VolumeGate={args.enable_volume_gate} (LMSW_{args.volume_gate_window}>0 || VW_DIV_{args.volume_gate_window}>0)"
    )
    print("=" * 115)

    symbols_dict = load_or_build_symbols_cache(
        Path(args.ensemble_dir),
        args.filter_mode,
        args.transform_mode,
        args.refresh_cache,
        need_directional_layer2=args.directional_layer2,
        cache_workers=args.cache_workers,
        cache_dir=args.cache_dir,
    )

    run_kwargs = dict(
        max_position_pct=args.max_position_pct,
        max_concurrent=args.max_concurrent,
        max_daily_entries=args.max_daily_entries,
        max_portfolio_heat=args.max_portfolio_heat,
        portfolio_leverage_cap=args.leverage_cap,
        min_abs_sum=args.min_abs_sum,
        min_filter_votes=args.min_filter_votes,
        min_window_size=args.min_window_size,
        min_horizon_vol=args.min_horizon_vol,
        compound=args.compound,
        apply_fees=args.apply_fees,
        slippage_bps=args.slippage_bps,
        timeout_horizon=args.timeout,
        initial_capital=args.capital,
        transform_mode=args.transform_mode,
        min_r2=args.min_r2,
        max_coeff_drift=args.max_coeff_drift,
        min_pred_z=args.min_pred_z,
        require_binary_confirm=args.require_binary_confirm,
        drift_barriers=args.drift_barriers,
        barrier_mode=args.barrier_mode,
        vol_blend_alpha=args.vol_blend_alpha,
        m7_k_tp=args.m7_k_tp,
        min_price=args.min_price,
        layer2_mode=args.layer2_mode,
        l2_min_pf=args.l2_min_pf,
        enable_momentum_sleeve=args.enable_momentum_sleeve,
        mom_alloc=args.mom_alloc,
        mom_top_k=args.mom_top_k,
        mom_rebalance_days=args.mom_rebalance_days,
        mom_mode=args.mom_mode,
        enable_mr_sleeve=args.enable_mr_sleeve,
        mr_mode=args.mr_mode,
        mr_alloc=args.mr_alloc,
        mr_top_k=args.mr_top_k,
        mr_lookback=args.mr_lookback,
        mr_hold_days=args.mr_hold_days,
        mr_z_min=args.mr_z_min,
        mr_mkt_dip=args.mr_mkt_dip,
        mr_max_vol=args.mr_max_vol,
        cash_yield_mode=args.cash_yield_mode,
        cash_yield_rate=args.cash_yield_rate,
        enable_vol_target=args.enable_vol_target,
        target_vol=args.target_vol,
        vol_m_eff=args.vol_m_eff,
        risk_pct=args.risk_pct,
        max_net_exposure=args.max_net_exposure,
        sector_map=sector_map,
        max_sector_gross=args.max_sector_gross,
        max_sector_net=args.max_sector_net,
        enable_corr_throttle=args.enable_corr_throttle,
        corr_window=args.corr_window,
        corr_threshold=args.corr_threshold,
        max_corr_cluster=args.max_corr_cluster,
        enable_regime_overlay=args.enable_regime_overlay,
        enable_dd_breaker=args.enable_dd_breaker,
        dd_tier1_pct=args.dd_tier1,
        dd_tier2_pct=args.dd_tier2,
        reentry_cooldown=args.reentry_cooldown,
        enable_reversal_kinematics=args.enable_reversal_kinematics,
        reason_mode=args.reason_mode,
        require_filters=require_filters,
        short_regime=args.short_regime,
        long_rev_bear_gate=args.long_rev_bear_gate,
        max_stock_vol=args.max_stock_vol,
        directional_layer2=args.directional_layer2,
        allow_cold_start=args.allow_cold_start,
        start_date=args.start_date,
        end_date=args.end_date,
        mnig4f_mode=args.mnig4f_mode,
        mnig4f_window=args.mnig4f_window,
        mnig4f_high_mult=args.mnig4f_high_mult,
        mnig4f_low_mult=args.mnig4f_low_mult,
        ach_osc_mode=args.ach_osc_mode,
        ach_osc_window=args.ach_osc_window,
        ach_osc_vol_max=args.ach_osc_vol_max,
        ach_osc_rsi_max=args.ach_osc_rsi_max,
        enable_kalman_sv=args.enable_kalman_sv,
        kalman_sv_q=args.kalman_sv_q,
        enable_kalman_tvp_beta_mr=args.enable_kalman_tvp_beta_mr,
        kalman_beta_q=args.kalman_beta_q,
        enable_kalman_llt_bear=args.enable_kalman_llt_bear,
        kalman_llt_q_slope=args.kalman_llt_q_slope,
        enable_volume_gate=args.enable_volume_gate,
        volume_gate_window=args.volume_gate_window,
        volume_gate_baseline=args.volume_gate_baseline,
    )

    shared_market_cache = None
    shared_mnig4f_engine = None
    shared_ach_osc_engine = None
    shared_kalman_cache = None
    if args.stress_test:
        all_dates_set = set()
        for sdata in symbols_dict.values():
            all_dates_set.update(str(d) for d in sdata["timestamps"])
        sorted_dates = sorted(all_dates_set)
        aligned = build_aligned_market_matrices(symbols_dict, sorted_dates)
        shared_market_cache = (*aligned, sorted_dates)
        if args.mnig4f_mode != "off":
            shared_mnig4f_engine = FourFactorMNIGEngine(
                sym_to_row=aligned[0],
                ret_mat=aligned[3],
                sector_map=sector_map,
                window=args.mnig4f_window,
            )
        if args.ach_osc_mode != "off":
            shared_ach_osc_engine = OscillatorACHEngine(
                symbols_dict=symbols_dict,
                window=args.ach_osc_window,
            )
        shared_kalman_cache = build_kalman_portfolio_state(
            symbols_dict=symbols_dict,
            ret_mat=aligned[3],
            mkt_ret=aligned[4],
            mkt_index=aligned[5],
            enable_kalman_sv=args.enable_kalman_sv,
            kalman_sv_q=args.kalman_sv_q,
            enable_kalman_tvp_beta_mr=args.enable_kalman_tvp_beta_mr,
            kalman_beta_q=args.kalman_beta_q,
            enable_kalman_llt_bear=args.enable_kalman_llt_bear,
            kalman_llt_q_slope=args.kalman_llt_q_slope,
        )

    main_kwargs = dict(run_kwargs)
    if shared_market_cache is not None:
        main_kwargs["market_cache"] = shared_market_cache
    if shared_mnig4f_engine is not None:
        main_kwargs["mnig4f_engine"] = shared_mnig4f_engine
    if shared_ach_osc_engine is not None:
        main_kwargs["ach_osc_engine"] = shared_ach_osc_engine
    if shared_kalman_cache is not None:
        main_kwargs["kalman_cache"] = shared_kalman_cache

    res = run_portfolio_backtest(symbols_dict=symbols_dict, **main_kwargs)

    inst = res.get("inst", {})
    print("\n" + "=" * 115)
    print(f"  INSTITUTIONAL PORTFOLIO PERFORMANCE ({inst.get('start_date', 'N/A')} -> {inst.get('end_date', 'N/A')}, {inst.get('years', 0.0):.2f} yrs)")
    print("=" * 115)
    print(f"  Initial Capital:        ${args.capital:,.2f}")
    print(f"  Final Realized Capital: ${res['final_capital']:,.2f}  (Net Profit: ${res['net_pnl']:+,.2f} | Total Return: {res['return_pct']:+.2f}%)")
    print(f"  CAGR:                   {inst.get('cagr_pct', 0.0):+.2f}%")
    print(f"  Annualized Volatility:  {inst.get('ann_vol_pct', 0.0):.2f}%")
    print(f"  Sharpe Ratio:           {inst.get('sharpe', 0.0):.3f}  (Excess Sharpe vs 3M T-Bill: {inst.get('excess_sharpe', 0.0):.3f})")
    print(f"  Sortino Ratio:          {inst.get('sortino', 0.0):.3f}")
    print(f"  MTM Max Drawdown:       {inst.get('mtm_max_dd', 0.0):.2f}%   (Calmar Ratio: {inst.get('calmar', 0.0):.3f})")
    print(f"  Realized Market Beta:   {inst.get('realized_beta', 0.0):+.3f}")
    print(f"  Total Trades:           {res['trades']}  (Wins: {res['wins']} | Win Rate: {res['win_rate']:.2f}% | PF: {res['profit_factor']:.3f})")
    print(f"  Exits:                  TP {res['tp_hits']} ({res['tp_rate']:.1f}%) | SL {res['sl_hits']} ({res['sl_rate']:.1f}%) | Timeout {res['timeouts']} | Avg Hold: {res['avg_hold']:.1f}d")
    print(f"  Fees & Slippage:        ${res['total_fees']:,.2f}  (Annualized Fee Drag: {inst.get('ann_fee_drag_pct', 0.0):.2f}%)")
    if res.get("total_cash_yield", 0.0) > 0.0:
        strat_net = res["net_pnl"] - res["total_cash_yield"]
        print(f"  Idle-Cash T-Bill Yield: ${res['total_cash_yield']:+,.2f}  (Pure Strategy Net Profit ex-Sweep: ${strat_net:+,.2f})")
    print(f"  Book Utilization:       Avg Open {inst.get('avg_open', 0.0):.1f} (Max {inst.get('max_open', 0)}) | Avg Gross {inst.get('avg_gross_pct', 0.0):.1f}% | Avg Net {inst.get('avg_net_pct', 0.0):+.1f}%")
    print(f"  Portfolio Heat:         Avg {inst.get('avg_heat_pct', 0.0):.2f}% | Max {inst.get('max_heat_pct', 0.0):.2f}%")
    print(f"  Positive Calendar Yrs:  {inst.get('pos_year_pct', 0.0):.1f}%")
    if res.get("trades_list"):
        sleeves_seen = sorted({tr.get("sleeve", "PDE") for tr in res["trades_list"]})
        if len(sleeves_seen) > 1:
            parts_sl = []
            for slv in sleeves_seen:
                sl_tr = [tr for tr in res["trades_list"] if tr.get("sleeve", "PDE") == slv]
                sl_gp = sum(tr["net_pnl"] for tr in sl_tr if tr["net_pnl"] > 0)
                sl_gl = sum(abs(tr["net_pnl"]) for tr in sl_tr if tr["net_pnl"] <= 0)
                sl_pf = (sl_gp / sl_gl) if sl_gl > 0 else float("inf")
                sl_wr = (sum(1 for tr in sl_tr if tr["net_pnl"] > 0) / max(len(sl_tr), 1)) * 100.0
                sl_net = sum(tr["net_pnl"] for tr in sl_tr)
                parts_sl.append(f"{slv}: {len(sl_tr)} trd, WR {sl_wr:.1f}%, PF {sl_pf:.2f}, ${sl_net:+,.0f}")
            print(f"  Sleeve Breakdown:       {' | '.join(parts_sl)}")
    if res.get("skip_stats"):
        print(f"  Guardrail Skips:        {res['skip_stats']}")
    print("=" * 115)

    if inst.get("yearly_rows"):
        print("\nCalendar-Year Performance:")
        print(pd.DataFrame(inst["yearly_rows"]).to_string(index=False))

    mc = {}
    if args.enable_monte_carlo and res.get("equity_curve"):
        mc = compute_monte_carlo_robustness(
            equity_curve=res["equity_curve"],
            closed_trades=res.get("trades_list", []),
            initial_capital=args.capital,
            n_boot=args.mc_samples,
            block_len=args.mc_block_len,
            n_trials=args.mc_trials,
        )
        if mc:
            print(f"\nMonte Carlo Robustness ({mc['n_boot']:,} Stationary Block-Bootstrap Replicates, L={mc['block_len']}d):")
            print(
                f"  Bootstrap Sharpe (5/50/95%):     {mc['sharpe_p05']:.3f} / {mc['sharpe_p50']:.3f} / {mc['sharpe_p95']:.3f}"
                f"  | PSR(SR>0): {mc['psr_pct']:.2f}% | DSR(N={mc['n_trials']}, SR*={mc['sr_star']:.3f}): {mc['dsr_pct']:.2f}%"
            )
            print(
                f"  Bootstrap CAGR   (5/50/95%):     {mc['cagr_p05']:+.2f}% / {mc['cagr_p50']:+.2f}% / {mc['cagr_p95']:+.2f}%"
                f"  | P(CAGR < 0): {mc['p_cagr_neg_pct']:.2f}% | Skew: {mc['skew']:+.2f} | Kurt: {mc['kurt']:.2f}"
            )
            print(
                f"  Bootstrap Max DD (5/50/95%):     {mc['dd_p05']:.2f}% / {mc['dd_p50']:.2f}% / {mc['dd_p95']:.2f}%"
                f"  | P(DD > 15%): {mc['p_dd_gt_15_pct']:.1f}% | P(DD > 20%): {mc['p_dd_gt_20_pct']:.1f}%"
            )
            if mc["realized_seq_dd"] > 0.0:
                print(
                    f"  Trade Reshuffle DD (5/50/95/99%): {mc['perm_dd_p05']:.2f}% / {mc['perm_dd_p50']:.2f}% / "
                    f"{mc['perm_dd_p95']:.2f}% / {mc['perm_dd_p99']:.2f}%  (Realized Seq DD: {mc['realized_seq_dd']:.2f}%)"
                )

    if args.output_trades and res["trades_list"]:
        out_tr = Path(args.output_trades)
        out_tr.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(res["trades_list"]).to_csv(out_tr, index=False)
        print(f"\n[INFO] Detailed trade log saved to {args.output_trades} ({len(res['trades_list'])} trades).")

    if args.output_equity and res["equity_curve"]:
        out_eq = Path(args.output_equity)
        out_eq.parent.mkdir(parents=True, exist_ok=True)
        df_eq = pd.DataFrame(
            res["equity_curve"],
            columns=[
                "Date", "MTM Equity ($)", "Realized Capital ($)", "Open Positions",
                "Gross Exposure (%)", "Net Exposure (%)", "Heat (%)", "Drawdown (%)", "Regime Mult",
            ],
        )
        df_eq.to_csv(out_eq, index=False)
        print(f"[INFO] Daily MTM equity curve saved to {args.output_equity} ({len(df_eq)} days).")

    if args.output_csv:
        out_sum = Path(args.output_csv)
        out_sum.parent.mkdir(parents=True, exist_ok=True)
        summary_record = {
            "Layer 2 Mode": args.layer2_mode,
            "Barrier Mode": args.barrier_mode,
            "Vol Blend Alpha": args.vol_blend_alpha,
            "Start Date": inst.get("start_date", ""),
            "End Date": inst.get("end_date", ""),
            "Years": round(inst.get("years", 0.0), 2),
            "Initial Capital ($)": args.capital,
            "Final Capital ($)": round(res["final_capital"], 2),
            "Net Profit ($)": round(res["net_pnl"], 2),
            "Return (%)": round(res["return_pct"], 2),
            "CAGR (%)": round(inst.get("cagr_pct", 0.0), 2),
            "Annualized Vol (%)": round(inst.get("ann_vol_pct", 0.0), 2),
            "Sharpe Ratio": round(inst.get("sharpe", 0.0), 3),
            "Excess Sharpe": round(inst.get("excess_sharpe", 0.0), 3),
            "Idle Cash Yield ($)": round(res.get("total_cash_yield", 0.0), 2),
            "Sortino Ratio": round(inst.get("sortino", 0.0), 3),
            "Calmar Ratio": round(inst.get("calmar", 0.0), 3),
            "MTM Max Drawdown (%)": round(inst.get("mtm_max_dd", 0.0), 2),
            "Realized Beta": round(inst.get("realized_beta", 0.0), 3),
            "Total Trades": res["trades"],
            "Wins": res["wins"],
            "Win Rate (%)": round(res["win_rate"], 2),
            "Profit Factor": round(res["profit_factor"], 3),
            "Total Fees ($)": round(res["total_fees"], 2),
            "Ann Fee Drag (%)": round(inst.get("ann_fee_drag_pct", 0.0), 2),
            "Avg Hold Bars": round(res["avg_hold"], 2),
            "Avg Open": round(inst.get("avg_open", 0.0), 2),
            "Avg Gross (%)": round(inst.get("avg_gross_pct", 0.0), 2),
            "Avg Net (%)": round(inst.get("avg_net_pct", 0.0), 2),
            "Max Heat (%)": round(inst.get("max_heat_pct", 0.0), 2),
            "Positive Years (%)": round(inst.get("pos_year_pct", 0.0), 1),
            "MC Sharpe P05": round(mc.get("sharpe_p05", 0.0), 3) if mc else "",
            "MC MaxDD P95 (%)": round(mc.get("dd_p95", 0.0), 2) if mc else "",
            "PSR (%)": round(mc.get("psr_pct", 0.0), 2) if mc else "",
            "DSR (%)": round(mc.get("dsr_pct", 0.0), 2) if mc else "",
        }
        pd.DataFrame([summary_record]).to_csv(out_sum, index=False)
        print(f"[INFO] Summary performance record saved to {args.output_csv}.")

    if args.stress_test:
        stress_base_kwargs = dict(run_kwargs)
        stress_base_kwargs["start_date"] = None
        stress_base_kwargs["end_date"] = None
        run_stress_test_suite(
            symbols_dict=symbols_dict,
            base_kwargs=stress_base_kwargs,
            stress_csv=args.stress_csv,
            market_cache=shared_market_cache,
            mnig4f_engine=shared_mnig4f_engine,
            ach_osc_engine=shared_ach_osc_engine,
            kalman_cache=shared_kalman_cache,
            full_sample_res=(res if (args.start_date is None and args.end_date is None) else None),
        )


if __name__ == "__main__":
    main()
