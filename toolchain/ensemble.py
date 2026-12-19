import argparse
from bisect import bisect_right
import datetime
import math
import os
import sys
from collections import Counter
from multiprocessing import Pool, cpu_count
from pathlib import Path

import numpy as np
import pandas as pd


PLAY_SMALL_CAPS_STRATEGY = "normalized-z"
PLAY_ESTIMATED_STDEV_STRATEGY = "estimated-stdev"
PLAY_LOG_VARIANCE_STRATEGY = "log-variance"
PLAY_AR_LOG_VOL_STRATEGY = "ar-log-vol"

PLAY_BASELINE_FILTER = "baseline"
PLAY_GAUSSIAN_GENERAL_FILTER = "gaussian-general"
PLAY_HYPERBOLIC_GENERAL_FILTER = "hyperbolic-general"
PLAY_GAUSSIAN_MATRIX_PRODUCT_FILTER = "gaussian-matrix-product"
PLAY_HYPERBOLIC_MATRIX_PRODUCT_FILTER = "hyperbolic-matrix-product"
PLAY_GAUSSIAN_PRIME_RATIO_FILTER = "gaussian-prime-ratio"
PLAY_HYPERBOLIC_PRIME_RATIO_FILTER = "hyperbolic-prime-ratio"
PLAY_GAUSSIAN_PDE_MATRIX_PRODUCT_FILTER = "gaussian-pde-matrix-product"
PLAY_HYPERBOLIC_PDE_MATRIX_PRODUCT_FILTER = "hyperbolic-pde-matrix-product"
PLAY_GAUSSIAN_PDE_PRIME_RATIO_FILTER = "gaussian-pde-prime-ratio"
PLAY_HYPERBOLIC_PDE_PRIME_RATIO_FILTER = "hyperbolic-pde-prime-ratio"
PLAY_GAUSSIAN_QUATERNION_GENERAL_FILTER = "gaussian-quaternion-general"
PLAY_HYPERBOLIC_QUATERNION_GENERAL_FILTER = "hyperbolic-quaternion-general"
PLAY_GAUSSIAN_QUATERNION_MATRIX_PRODUCT_FILTER = "gaussian-quaternion-matrix-product"
PLAY_HYPERBOLIC_QUATERNION_MATRIX_PRODUCT_FILTER = "hyperbolic-quaternion-matrix-product"
PLAY_GAUSSIAN_QUATERNION_PRIME_RATIO_FILTER = "gaussian-quaternion-prime-ratio"
PLAY_HYPERBOLIC_QUATERNION_PRIME_RATIO_FILTER = "hyperbolic-quaternion-prime-ratio"
PLAY_GAUSSIAN_QUATERNION_PDE_MATRIX_PRODUCT_FILTER = "gaussian-quaternion-pde-matrix-product"
PLAY_HYPERBOLIC_QUATERNION_PDE_MATRIX_PRODUCT_FILTER = "hyperbolic-quaternion-pde-matrix-product"
PLAY_GAUSSIAN_QUATERNION_PDE_PRIME_RATIO_FILTER = "gaussian-quaternion-pde-prime-ratio"
PLAY_HYPERBOLIC_QUATERNION_PDE_PRIME_RATIO_FILTER = "hyperbolic-quaternion-pde-prime-ratio"

GENERATOR_NAMES = (
    PLAY_SMALL_CAPS_STRATEGY,
    PLAY_ESTIMATED_STDEV_STRATEGY,
    PLAY_LOG_VARIANCE_STRATEGY,
    PLAY_AR_LOG_VOL_STRATEGY,
)

FILTER_NAMES = (
    PLAY_BASELINE_FILTER,
    # PLAY_GAUSSIAN_GENERAL_FILTER,
    PLAY_HYPERBOLIC_GENERAL_FILTER,
    # PLAY_GAUSSIAN_MATRIX_PRODUCT_FILTER,
    # PLAY_HYPERBOLIC_MATRIX_PRODUCT_FILTER,
    # PLAY_GAUSSIAN_PRIME_RATIO_FILTER,
    PLAY_HYPERBOLIC_PRIME_RATIO_FILTER,
    # PLAY_GAUSSIAN_PDE_MATRIX_PRODUCT_FILTER,
    PLAY_HYPERBOLIC_PDE_MATRIX_PRODUCT_FILTER,
    # PLAY_GAUSSIAN_PDE_PRIME_RATIO_FILTER,
    PLAY_HYPERBOLIC_PDE_PRIME_RATIO_FILTER,
    # PLAY_GAUSSIAN_QUATERNION_GENERAL_FILTER,
    # PLAY_HYPERBOLIC_QUATERNION_GENERAL_FILTER,
    # PLAY_GAUSSIAN_QUATERNION_MATRIX_PRODUCT_FILTER,
    # PLAY_HYPERBOLIC_QUATERNION_MATRIX_PRODUCT_FILTER,
    # PLAY_GAUSSIAN_QUATERNION_PRIME_RATIO_FILTER,
    # PLAY_HYPERBOLIC_QUATERNION_PRIME_RATIO_FILTER,
    # PLAY_GAUSSIAN_QUATERNION_PDE_MATRIX_PRODUCT_FILTER,
    PLAY_HYPERBOLIC_QUATERNION_PDE_MATRIX_PRODUCT_FILTER,
    # PLAY_GAUSSIAN_QUATERNION_PDE_PRIME_RATIO_FILTER,
    # PLAY_HYPERBOLIC_QUATERNION_PDE_PRIME_RATIO_FILTER,
)

TRANSFORM_FILTER_NAMES = (
    # PLAY_GAUSSIAN_GENERAL_FILTER,
    PLAY_HYPERBOLIC_GENERAL_FILTER,
    # PLAY_GAUSSIAN_MATRIX_PRODUCT_FILTER,
    # PLAY_HYPERBOLIC_MATRIX_PRODUCT_FILTER,
    # PLAY_GAUSSIAN_PRIME_RATIO_FILTER,
    PLAY_HYPERBOLIC_PRIME_RATIO_FILTER,
    # PLAY_GAUSSIAN_PDE_MATRIX_PRODUCT_FILTER,
    PLAY_HYPERBOLIC_PDE_MATRIX_PRODUCT_FILTER,
    # PLAY_GAUSSIAN_PDE_PRIME_RATIO_FILTER,
    PLAY_HYPERBOLIC_PDE_PRIME_RATIO_FILTER,
    # PLAY_GAUSSIAN_QUATERNION_GENERAL_FILTER,
    # PLAY_HYPERBOLIC_QUATERNION_GENERAL_FILTER,
    # PLAY_GAUSSIAN_QUATERNION_MATRIX_PRODUCT_FILTER,
    # PLAY_HYPERBOLIC_QUATERNION_MATRIX_PRODUCT_FILTER,
    # PLAY_GAUSSIAN_QUATERNION_PRIME_RATIO_FILTER,
    # PLAY_HYPERBOLIC_QUATERNION_PRIME_RATIO_FILTER,
    # PLAY_GAUSSIAN_QUATERNION_PDE_MATRIX_PRODUCT_FILTER,
    PLAY_HYPERBOLIC_QUATERNION_PDE_MATRIX_PRODUCT_FILTER,
    # PLAY_GAUSSIAN_QUATERNION_PDE_PRIME_RATIO_FILTER,
    # PLAY_HYPERBOLIC_QUATERNION_PDE_PRIME_RATIO_FILTER,
)

TRANSFORM_FAMILY_PAIRS = (
    # (PLAY_GAUSSIAN_GENERAL_FILTER, PLAY_HYPERBOLIC_GENERAL_FILTER),
    # (PLAY_GAUSSIAN_MATRIX_PRODUCT_FILTER, PLAY_HYPERBOLIC_MATRIX_PRODUCT_FILTER),
    # (PLAY_GAUSSIAN_PRIME_RATIO_FILTER, PLAY_HYPERBOLIC_PRIME_RATIO_FILTER),
    # (PLAY_GAUSSIAN_PDE_MATRIX_PRODUCT_FILTER, PLAY_HYPERBOLIC_PDE_MATRIX_PRODUCT_FILTER),
    # (PLAY_GAUSSIAN_PDE_PRIME_RATIO_FILTER, PLAY_HYPERBOLIC_PDE_PRIME_RATIO_FILTER),
    # (PLAY_GAUSSIAN_QUATERNION_GENERAL_FILTER, PLAY_HYPERBOLIC_QUATERNION_GENERAL_FILTER),
    # (PLAY_GAUSSIAN_QUATERNION_MATRIX_PRODUCT_FILTER, PLAY_HYPERBOLIC_QUATERNION_MATRIX_PRODUCT_FILTER),
    # (PLAY_GAUSSIAN_QUATERNION_PRIME_RATIO_FILTER, PLAY_HYPERBOLIC_QUATERNION_PRIME_RATIO_FILTER),
    # (PLAY_GAUSSIAN_QUATERNION_PDE_MATRIX_PRODUCT_FILTER, PLAY_HYPERBOLIC_QUATERNION_PDE_MATRIX_PRODUCT_FILTER),
    # (PLAY_GAUSSIAN_QUATERNION_PDE_PRIME_RATIO_FILTER, PLAY_HYPERBOLIC_QUATERNION_PDE_PRIME_RATIO_FILTER),
)

# ==============================================================================
# FIXED TRADING & BROKERAGE FEE CONSTANTS (from alpaca-trade.py)
# ==============================================================================

INITIAL_CAPITAL = 15000.0
RISK_PCT = 0.01             # 1% risk per trade at stop loss
MAX_POSITION_PCT = 0.25     # Maximum 25% portfolio buying power per position
MAX_LEVERAGE = 4.0          # Max leverage cap
MIN_RECORDS = 500           # Minimum history length in CSV
SLIPPAGE_BPS = 5.0          # 5.0 bps (0.05%) execution slippage per leg
SEC_FEE_RATE = 0.0000206    # SEC fee on sell side
FINRA_TAF_RATE = 0.0        # FINRA TAF rate (equities capped at $8.30)
FINRA_CAT_RATE = 0.000003   # FINRA CAT rate per executed share
ALPACA_MIN_MARGINABLE_PRICE = 5.0  # Under $5.00 leverage capped at 1x
DEFAULT_MIN_ENTRY_PRICE = 10.0     # Causal minimum decision close price ($) to filter penny/micro-cap drag
SPLIT_DISCONTINUITY_MAX_RATIO = 4.0  # > 300% jump/drop filter (single-bar trade-path guard)
SPLIT_WINDOW_MAX_RATIO = 1.85        # >= 1.85x bar-to-bar jump/drop in trailing 60-bar window (catches >=2:1 splits & spin-offs; matches C++ Generator)
MIN_RR_RATIO = 0.65         # Reject inverted setups where TP/SL < 0.65
MIN_TP_PCT = 0.04           # Require >= 4% TP move so fees don't eat small targets

# 3-Stage Non-Conflicting REVERSAL Execution Constants
KINEMATIC_FILTER_BARS = 60            # Matches C++ constants::MIN_FILTER_BARS = 60
REVERSAL_MAX_TURNAROUND_RATIO = 0.85  # Stage 1 (Inflection Gate): require tau* / W <= 0.85
REVERSAL_MAX_OVERSHOOT_SL_RATIO = 0.50  # Cap kinematic overshoot C = min(v^2/(2|a|), 0.50 * base_sl_dist)
REVERSAL_SL_CUSHION_FRAC = 0.50       # Stage 2 (SL Cushion): pad SL outward by 0.50 * C
REVERSAL_PULLBACK_TRANCHE_WEIGHT = 0.15  # Stage 3 (Staged Entry): 85% market-on-open + 15% pullback limit
REVERSAL_PULLBACK_LIMIT_FRAC = 0.35   # Pullback limit offset = close[t] - direction * (0.35 * C)
REVERSAL_PULLBACK_MAX_TTL = 2         # Max bars (<= ceil(tau*)) for resting pullback limit tranche

# Continuous Integral-Transform State Constants (aligned with trading.py)
CONTINUOUS_MIN_R2 = 0.50              # Minimum QR coherence R^2 to accept a continuous transform candidate
CONTINUOUS_MAX_COEFF_DRIFT = 6.0      # Abort candidate during extreme structural break (||d_alpha|| / ||alpha||)
CONTINUOUS_MIN_PRED_Z = -0.50         # Veto trade when forward Fourier synthesis strongly opposes direction (< -0.5 sigma)
CONTINUOUS_TAIL_RISK_SL_SCALE = 0.25  # Extra SL cushion fraction scaled by Gaussian-vs-Hyperbolic tail contrast
CONTINUOUS_HIGH_FREQ_NU = 1.60        # Spectral centroid threshold for high-frequency choppy microstructure
CONTINUOUS_LOW_FREQ_NU = 1.00         # Spectral centroid threshold for smooth macro trend regime
DRIFT_BARRIER_MAX_LOG = 0.20          # Max +/-20% GBM expected-return log-shift exp(clip(mu * W, -0.20, 0.20))
DEFAULT_BARRIER_MODE = "m7"           # Barrier model: 'm7' (B4 parametric M7 + exp(mu*W)) or 'legacy'
DEFAULT_VOL_BLEND_ALPHA = 1.0         # Blend weight on S*sigma*sqrt(W) vs swing distance (1.0=B4, 0.5=B1)
DEFAULT_M7_K_TP = 1.0                 # Volatility excursion multiple added to expected move in M7
DEFAULT_M7_MIN_RR = 1.5               # Minimum pre-drift TP/SL floor in M7

# Layer 2 — Causal Walk-Forward Eligibility Constants (PortfolioContruction.md Sec 3)
LAYER2_DECAY_GAMMA = 0.90             # Exponential recency decay per resolved trade (half-life ~6.6 trades)
LAYER2_BAYES_PRIOR_N0 = 5.0           # Empirical Bayes shrinkage prior pseudo-count N_0
LAYER2_BAYES_PRIOR_MU0 = 0.0          # Conservative prior mean expectancy (0.0 R)
LAYER2_MIN_RESOLVED = 4               # Minimum resolved trades for Active Eligible tier
LAYER2_MIN_PF = 1.10                  # Minimum exponentially decayed Profit Factor
LAYER2_HIGH_CONV_PF = 1.50            # Decayed Profit Factor threshold for High-Conviction 1.25x sizing
LAYER2_MAX_WHIPSAW_PCT = 25.0         # Maximum allowed SL whipsaw rate (< 25% excludes STOP-HUNTERs)
LAYER2_COLD_START_RISK = 0.50         # Cold-Start (N < 4) risk multiplier (requires Formulation C PDE confirm)
LAYER2_HIGH_CONV_RISK = 1.25          # High-Conviction risk multiplier (PF >= 1.50, N >= 4)

PDE_CONFIRM_FILTERS = (
    PLAY_HYPERBOLIC_PDE_MATRIX_PRODUCT_FILTER,
    PLAY_HYPERBOLIC_PDE_PRIME_RATIO_FILTER,
    PLAY_HYPERBOLIC_QUATERNION_PDE_MATRIX_PRODUCT_FILTER,
    # PLAY_HYPERBOLIC_QUATERNION_PDE_PRIME_RATIO_FILTER,
)

_VELOCITY_WEIGHTS = np.arange(1, KINEMATIC_FILTER_BARS, dtype=float)
_VELOCITY_WEIGHT_SUM = float(KINEMATIC_FILTER_BARS * (KINEMATIC_FILTER_BARS - 1)) / 2.0


def compute_weighted_velocity_series(closes: np.ndarray) -> np.ndarray:
    """
    Exact vectorized counterpart of C++ stats::weighted_kinematics velocity over trailing
    KINEMATIC_FILTER_BARS closes (linearly weighted average of the 59 first-order close differences).
    """
    n = len(closes)
    vel = np.zeros(n, dtype=float)
    if n < KINEMATIC_FILTER_BARS:
        return vel
    diffs = np.diff(closes)
    conv = np.convolve(diffs, _VELOCITY_WEIGHTS[::-1], mode="valid") / _VELOCITY_WEIGHT_SUM
    vel[KINEMATIC_FILTER_BARS - 1:] = conv
    return vel


def compute_causal_base_sigma_series(closes: np.ndarray, window: int = KINEMATIC_FILTER_BARS) -> np.ndarray:
    """
    Strictly causal trailing daily log-return std dev (exact counterpart of C++
    log_return_moments(bars_span)->sigma over trailing `window` bars = `window - 1` log returns).
    Used by M7 barriers instead of transformed generator sigma (which is 3-6x smaller on
    estimated-stdev and log-variance generators).
    """
    n = len(closes)
    out = np.zeros(n, dtype=np.float64)
    if n < 2:
        return out
    lr = np.zeros(n, dtype=np.float64)
    prev_c = closes[:-1]
    cur_c = closes[1:]
    valid = np.isfinite(prev_c) & (prev_c > 0.0) & np.isfinite(cur_c) & (cur_c > 0.0)
    safe_prev = np.where(valid, prev_c, 1.0)
    safe_cur = np.where(valid, cur_c, 1.0)
    lr[1:] = np.where(valid, np.log(safe_cur / safe_prev), 0.0)

    c1 = np.concatenate(([0.0], np.cumsum(lr)))
    c2 = np.concatenate(([0.0], np.cumsum(lr * lr)))
    idx = np.arange(n, dtype=np.int64)
    s0 = np.maximum(1, idx - (window - 2))
    cnt = np.maximum(idx + 1 - s0, 0).astype(np.float64)
    sum1 = np.where(idx >= 1, c1[idx + 1] - c1[s0], 0.0)
    sum2 = np.where(idx >= 1, c2[idx + 1] - c2[s0], 0.0)
    mean_v = np.where(cnt > 0.0, sum1 / np.maximum(cnt, 1.0), 0.0)
    # Sample variance (ddof=1) over the trailing window-1 log returns
    var = np.where(cnt >= 5.0, np.maximum(0.0, (sum2 - cnt * mean_v * mean_v) / np.maximum(cnt - 1.0, 1.0)), 0.0)
    return np.sqrt(var)


def compute_base_sigma_at_bar(closes: np.ndarray, t: int, window: int = KINEMATIC_FILTER_BARS) -> float:
    """Point-in-time causal trailing daily log-return std dev at bar t."""
    if t < 5 or t >= len(closes):
        return 0.0
    s0 = max(1, t - (window - 2))
    prev_c = closes[s0 - 1 : t]
    cur_c = closes[s0 : t + 1]
    valid = np.isfinite(prev_c) & (prev_c > 0.0) & np.isfinite(cur_c) & (cur_c > 0.0)
    if int(np.sum(valid)) < 5:
        return 0.0
    lr = np.log(cur_c[valid] / prev_c[valid])
    return float(np.std(lr, ddof=1))


def round_up_cent(value: float) -> float:
    if value <= 0.0:
        return 0.0
    return math.ceil((value - 1e-12) * 100.0) / 100.0


def is_split_discontinuity(
    prev_close: float,
    b_open: float,
    b_high: float = None,
    b_low: float = None,
    max_ratio: float = SPLIT_DISCONTINUITY_MAX_RATIO
) -> bool:
    if not np.isfinite(prev_close) or prev_close <= 0.0 or not np.isfinite(b_open) or b_open <= 0.0:
        return True
    min_ratio = 1.0 / max_ratio
    open_ratio = b_open / prev_close
    if open_ratio > max_ratio or open_ratio < min_ratio:
        return True
    if b_high is not None and np.isfinite(b_high) and b_high > 0.0:
        if (b_high / prev_close) > max_ratio:
            return True
    if b_low is not None and np.isfinite(b_low) and b_low > 0.0:
        if (b_low / prev_close) < min_ratio:
            return True
    return False


def compute_trailing_split_mask(
    opens: np.ndarray,
    highs: np.ndarray,
    lows: np.ndarray,
    closes: np.ndarray,
    window: int = KINEMATIC_FILTER_BARS,
    max_ratio: float = SPLIT_WINDOW_MAX_RATIO,
) -> np.ndarray:
    """
    Vectorized O(n) exact counterpart of C++ Generator::has_window_split_discontinuity.
    Returns boolean array `mask` of length n where mask[t] is True iff any adjacent bar pair
    inside the trailing `window` bars [max(0, t - window + 1) .. t] exhibits an unadjusted
    split/spin-off discontinuity (ratio >= max_ratio or <= 1 / max_ratio).
    """
    n = len(closes)
    mask = np.zeros(n, dtype=bool)
    if n < 2 or max_ratio <= 1.0:
        return mask

    min_ratio = 1.0 / max_ratio
    prev_c = closes[:-1]
    o = opens[1:]
    h = highs[1:]
    l = lows[1:]
    c = closes[1:]

    invalid = (
        ~np.isfinite(prev_c) | (prev_c <= 0.0)
        | ~np.isfinite(o) | (o <= 0.0)
        | ~np.isfinite(c) | (c <= 0.0)
    )
    safe_prev = np.where(prev_c > 0.0, prev_c, 1.0)
    o_ratio = o / safe_prev
    c_ratio = c / safe_prev
    step_bad = invalid | (o_ratio >= max_ratio) | (o_ratio <= min_ratio) | (c_ratio >= max_ratio) | (c_ratio <= min_ratio)
    h_valid = np.isfinite(h) & (h > 0.0)
    l_valid = np.isfinite(l) & (l > 0.0)
    step_bad |= h_valid & ((h / safe_prev) >= max_ratio)
    step_bad |= l_valid & ((l / safe_prev) <= min_ratio)

    flags = np.zeros(n, dtype=np.int32)
    flags[1:] = step_bad.astype(np.int32)
    ps = np.concatenate(([0], np.cumsum(flags)))
    idx = np.arange(n, dtype=np.int64)
    start_step = np.maximum(1, idx - (window - 2))
    counts = np.where(idx >= 1, ps[idx + 1] - ps[start_step], 0)
    return counts > 0


def has_trailing_split_discontinuity(
    opens: np.ndarray,
    highs: np.ndarray,
    lows: np.ndarray,
    closes: np.ndarray,
    t: int,
    window: int = KINEMATIC_FILTER_BARS,
    max_ratio: float = SPLIT_WINDOW_MAX_RATIO,
) -> bool:
    """Point-in-time exact counterpart of C++ Generator::has_window_split_discontinuity at bar t."""
    if t < 1 or max_ratio <= 1.0:
        return False
    min_ratio = 1.0 / max_ratio
    s0 = max(0, t - window + 1)
    for k in range(s0 + 1, t + 1):
        prev_c = float(closes[k - 1])
        o = float(opens[k])
        h = float(highs[k])
        l = float(lows[k])
        c = float(closes[k])
        if not np.isfinite(prev_c) or prev_c <= 0.0 or not np.isfinite(o) or o <= 0.0 or not np.isfinite(c) or c <= 0.0:
            return True
        o_ratio = o / prev_c
        c_ratio = c / prev_c
        if o_ratio >= max_ratio or o_ratio <= min_ratio or c_ratio >= max_ratio or c_ratio <= min_ratio:
            return True
        if np.isfinite(h) and h > 0.0 and (h / prev_c) >= max_ratio:
            return True
        if np.isfinite(l) and l > 0.0 and (l / prev_c) <= min_ratio:
            return True
    return False


def compute_optimal_leverage(
    direction: int,
    entry_price: float,
    sl_price: float,
    tp_price: float,
    x_min: float,
    x_max: float,
    delta: float,
    mu: float,
    sigma: float,
    r_sq: float,
    max_leverage: float = MAX_LEVERAGE
) -> int:
    if (
        not np.isfinite(entry_price) or entry_price <= 0.0
        or not np.isfinite(delta) or delta <= 0.0
        or not np.isfinite(sigma) or sigma <= 0.0
    ):
        return 1

    if entry_price < ALPACA_MIN_MARGINABLE_PRICE:
        return 1

    channel_width = abs(x_max - x_min)
    if not np.isfinite(channel_width) or channel_width <= 0.0:
        channel_width = 2.0 * delta

    tp_dist = abs(tp_price - entry_price)
    sl_dist = abs(entry_price - sl_price)

    if not np.isfinite(sl_dist) or sl_dist <= 0.0:
        sl_dist = 0.5 * delta
    if not np.isfinite(tp_dist) or tp_dist <= 0.0:
        tp_dist = 1.5 * delta

    b = tp_dist / sl_dist
    vol_ratio = delta / channel_width
    z_drift = (direction * mu) / sigma if np.isfinite(mu) else 0.0
    drift_term = 1.0 + 0.5 * math.tanh(z_drift)

    r_sq_clean = float(r_sq) if (np.isfinite(r_sq) and r_sq >= 0.0) else 0.0
    if 0.5 <= r_sq_clean <= 1.0:
        r2_term = r_sq_clean
    else:
        denom = sigma * sigma + r_sq_clean
        r2_term = 1.0 + (r_sq_clean / denom) if denom > 0.0 else 1.0

    raw_leverage = b * vol_ratio * drift_term * r2_term
    return int(math.ceil(float(np.clip(raw_leverage, 0.5, max_leverage))))


def compute_alpaca_fees_and_costs(
    shares: float,
    entry_price: float,
    exit_price: float,
    direction: int,
    sec_rate: float = SEC_FEE_RATE,
    taf_rate: float = FINRA_TAF_RATE,
    cat_rate: float = FINRA_CAT_RATE,
    slippage_bps: float = SLIPPAGE_BPS,
    round_to_cent: bool = True
) -> dict:
    qty = abs(float(shares))
    if qty <= 0.0 or entry_price <= 0.0 or exit_price <= 0.0:
        return {
            "commission": 0.0, "sec_fee": 0.0, "taf_fee": 0.0, "cat_fee": 0.0,
            "slippage_cost": 0.0, "total_cost": 0.0, "per_share_cost": 0.0
        }

    if direction == 1:
        buy_price = entry_price
        sell_price = exit_price
    else:
        sell_price = entry_price
        buy_price = exit_price

    sell_notional = qty * sell_price
    commission = 0.0

    raw_sec = sec_rate * sell_notional
    raw_taf = min(taf_rate * qty, 8.30) if taf_rate > 0.0 else 0.0
    raw_cat = cat_rate * qty * 2.0

    if round_to_cent:
        sec_fee = round_up_cent(raw_sec)
        taf_fee = round_up_cent(raw_taf)
        cat_fee = round_up_cent(raw_cat)
    else:
        sec_fee = raw_sec
        taf_fee = raw_taf
        cat_fee = raw_cat

    slippage_cost = qty * (buy_price + sell_price) * (slippage_bps * 1e-4) if slippage_bps > 0.0 else 0.0
    total_cost = commission + sec_fee + taf_fee + cat_fee + slippage_cost

    return {
        "commission": commission, "sec_fee": sec_fee, "taf_fee": taf_fee, "cat_fee": cat_fee,
        "slippage_cost": slippage_cost, "total_cost": total_cost, "per_share_cost": total_cost / qty
    }


def compute_barriers(
    direction: int,
    last_close: float,
    x_min: float,
    x_max: float,
    delta: float,
    mu: float = 0.0,
    window_size: int = 0,
    apply_drift_shift: bool = True,
    barrier_mode: str = "legacy",
    vol_blend_alpha: float = DEFAULT_VOL_BLEND_ALPHA,
    m7_k_tp: float = DEFAULT_M7_K_TP,
    m7_min_rr: float = DEFAULT_M7_MIN_RR,
    sigma: float = 0.0,
    mean_price: float = 0.0,
    reason: str = "CONTINUATION",
    velocity: float = 0.0,
    acceleration: float = 0.0,
):
    """
    Compute trade TP/SL barriers:
      - 'legacy': Long TP = x_max, SL = x_min; Short TP = x_min, SL = x_max.
      - 'm7':     Regime-aware expected return + blended volatility scale
                  V_alpha = (1 - alpha) * swing_dist + alpha * (last_close * sigma * sqrt(W)),
                  SL = last_close - d * V_alpha, TP anchored to expected move + m7_k_tp * V_alpha.
    When apply_drift_shift is True and window_size > 0, shifts both barriers by the
    bounded GBM expected-return factor exp(clip(mu * W, -0.20, +0.20)) (preserving the
    falling-knife veto and asymmetric stop cushion on REVERSAL trades).
    """
    if (
        not np.isfinite(last_close) or last_close <= 0.0
        or not np.isfinite(x_min) or x_min <= 0.0
        or not np.isfinite(x_max) or x_max <= 0.0
        or not np.isfinite(delta) or delta < 0.0
    ):
        return None, None

    if barrier_mode == "m7" and np.isfinite(sigma) and sigma > 0.0 and int(window_size) > 0:
        w_f = float(int(window_size))
        alpha = float(np.clip(vol_blend_alpha, 0.0, 1.0))
        swing_dist = (last_close - x_min) if direction == 1 else (x_max - last_close)
        sig_dist = last_close * max(float(sigma), 1e-4) * math.sqrt(w_f)
        if not np.isfinite(swing_dist) or swing_dist <= 0.0:
            v_scale = sig_dist
        else:
            v_scale = (1.0 - alpha) * swing_dist + alpha * sig_dist

        if reason == "CONTINUATION":
            log_e = float(np.clip((float(mu) + 0.5 * float(sigma) * float(sigma)) * w_f, -0.25, 0.25))
            e_move = direction * (last_close * (math.exp(log_e) - 1.0))
        else:
            m_ref = float(mean_price) if (np.isfinite(mean_price) and mean_price > 0.0) else last_close
            mean_rev = max(0.0, direction * (m_ref - last_close))
            kin_proj = max(0.0, direction * (float(velocity) * w_f + 0.5 * float(acceleration) * w_f))
            e_move = mean_rev + min(kin_proj, v_scale)

        tp_raw_dist = max(e_move + float(m7_k_tp) * v_scale, float(m7_min_rr) * v_scale)
        tp_price = last_close + direction * tp_raw_dist
        sl_price = last_close - direction * v_scale
    else:
        if direction == 1:
            tp_price = x_max
            sl_price = x_min
        else:
            tp_price = x_min
            sl_price = x_max

    if apply_drift_shift and np.isfinite(mu) and int(window_size) > 0:
        drift_shift = math.exp(
            float(np.clip(float(mu) * int(window_size), -DRIFT_BARRIER_MAX_LOG, DRIFT_BARRIER_MAX_LOG))
        )
        tp_price *= drift_shift
        sl_price *= drift_shift

    if not np.isfinite(tp_price) or tp_price <= 0.0 or not np.isfinite(sl_price) or sl_price <= 0.0:
        return None, None

    tp_dist = direction * (tp_price - last_close)
    sl_dist = direction * (last_close - sl_price)
    if tp_dist <= 0.0 or sl_dist <= 0.0:
        return None, None

    return float(tp_price), float(sl_price)


def score_signal_candidate(
    direction: int,
    entry_price: float,
    tp_price: float,
    sl_price: float,
    x_min: float,
    x_max: float,
    delta: float,
    mu: float,
    sigma: float,
    r_sq: float,
    window_size: int,
    consensus_ratio: float,
    filter_agreement_ratio: float,
    selectivity: float = 0.0,
    transform_state_mult: float = 1.0,
) -> float:
    """
    Score a candidate signal at time t to pick the best signal across all (generator, filter) models.
    Combines:
      1. Ensemble directional consensus across active models at bar t
      2. Filter survival ratio across filters for that generator at bar t
      3. Reward-to-risk ratio (TP distance / SL distance)
      4. Horizon drift-to-volatility alignment: 1 + 0.5 * tanh(direction * μ * sqrt(W) / σ)
      5. Volatility-to-channel ratio: δ / |x_max - x_min|
      6. Squared return / determination factor
      7. Filter selectivity tie-breaker (1 - signal_rate)
    """
    tp_dist = abs(tp_price - entry_price)
    sl_dist = abs(entry_price - sl_price)
    if sl_dist <= 0.0 or tp_dist <= 0.0:
        return -1.0

    rr_ratio = tp_dist / sl_dist
    channel_width = abs(x_max - x_min)
    if not np.isfinite(channel_width) or channel_width <= 0.0:
        channel_width = 2.0 * max(delta, 1e-6)

    vol_ratio = delta / channel_width
    sqrt_w = math.sqrt(max(int(window_size), 1))
    if np.isfinite(mu) and np.isfinite(sigma) and sigma > 0.0:
        z_drift = (direction * mu * sqrt_w) / sigma
    else:
        z_drift = 0.0
    drift_term = 1.0 + 0.5 * math.tanh(z_drift)

    r_sq_clean = float(r_sq) if (np.isfinite(r_sq) and r_sq >= 0.0) else 0.0
    if 0.5 <= r_sq_clean <= 1.0:
        r2_term = 1.0 + r_sq_clean
    elif np.isfinite(sigma) and sigma > 0.0:
        denom = sigma * sigma + r_sq_clean
        r2_term = 1.0 + (r_sq_clean / denom) if denom > 0.0 else 1.0
    else:
        r2_term = 1.0

    selectivity_term = 1.0 + 0.05 * max(0.0, min(1.0, float(selectivity)))
    tstate_term = float(transform_state_mult) if np.isfinite(transform_state_mult) and transform_state_mult > 0.0 else 1.0

    return float(
        (0.5 + 0.5 * consensus_ratio)
        * (0.5 + 0.5 * filter_agreement_ratio)
        * rr_ratio
        * drift_term
        * vol_ratio
        * r2_term
        * selectivity_term
        * tstate_term
    )


def discover_symbol_files(input_dir: Path) -> dict:
    """
    Discover all CSV files under input_dir/<generator>/<filter>/<symbol>.csv
    Returns: { symbol: [ (generator_name, filter_name, csv_path), ... ] }
    """
    symbol_map = {}

    generators = [g for g in GENERATOR_NAMES if (input_dir / g).is_dir()]
    if not generators:
        generators = sorted([p.name for p in input_dir.iterdir() if p.is_dir()])

    for gen_name in generators:
        gen_dir = input_dir / gen_name
        filters = [f for f in FILTER_NAMES if (gen_dir / f).is_dir()]
        if not filters:
            filters = sorted([p.name for p in gen_dir.iterdir() if p.is_dir()])

        for fil_name in filters:
            fil_dir = gen_dir / fil_name
            for csv_path in fil_dir.glob("*.csv"):
                if csv_path.name.startswith("._"):
                    continue
                sym = csv_path.stem
                symbol_map.setdefault(sym, []).append((gen_name, fil_name, csv_path))

    return symbol_map


def load_symbol_ensemble_data(
    symbol_entries,
    transform_mode: str = "continuous",
    exclude_baseline_signals: bool = False,
):
    """
    Loads the base OHLC series once for a symbol and extracts active signals across all
    (generator, filter) CSV files indexed by bar index t.

    Modes:
      - 'continuous': Reads generator signals from 'baseline' and joins the full continuous
        transform state (p, r_squared, predicted_return, weyl_bias, spectral_centroid, coeff_drift)
        across all 10 integral-transform filters, excluding raw 'baseline' as a tradable filter.
      - 'binary-strict': Consumes only the 10 transform filters' binary-masked signals (excludes 'baseline').
      - 'binary': Legacy binary mode across all filters including 'baseline'.
    """
    base_df = None
    ts_to_idx = None
    vel_arr = None
    base_sigma_arr = None
    signals_by_bar = {}

    if transform_mode == "continuous":
        by_gen = {}
        for gen_name, fil_name, csv_path in symbol_entries:
            by_gen.setdefault(gen_name, {})[fil_name] = csv_path

        # 1. Load base OHLC and generator signals from 'baseline'
        gen_base_cands = {}  # (gen_name, t_idx) -> base candidate dict
        for gen_name, fil_map in by_gen.items():
            base_path = fil_map.get(PLAY_BASELINE_FILTER)
            if base_path is None:
                continue
            try:
                df = pd.read_csv(base_path)
            except Exception:
                continue
            if df.empty or len(df) < MIN_RECORDS:
                continue
            df.columns = [str(c).strip().lower() for c in df.columns]
            required_cols = {"timestamp", "close", "signal", "window_size", "x_min", "x_max"}
            if not required_cols.issubset(df.columns):
                continue

            if base_df is None:
                df = df.sort_values("timestamp").reset_index(drop=True)
                base_df = (
                    df[["timestamp", "open", "high", "low", "close"]].copy()
                    if "open" in df.columns
                    else df[["timestamp", "close"]].copy()
                )
                ts_list = base_df["timestamp"].astype(str).tolist()
                ts_to_idx = {ts: idx for idx, ts in enumerate(ts_list)}
                closes_base = base_df["close"].astype(float).values
                vel_arr = compute_weighted_velocity_series(closes_base)
                base_sigma_arr = compute_causal_base_sigma_series(closes_base)

            sig_mask = df["signal"].isin([1, -1, 1.0, -1.0])
            if not sig_mask.any():
                continue

            active_rows = df[sig_mask]
            timestamps = active_rows["timestamp"].astype(str).values
            directions = active_rows["signal"].astype(int).values
            windows = active_rows["window_size"].values
            x_mins = active_rows["x_min"].astype(float).values
            x_maxs = active_rows["x_max"].astype(float).values
            deltas = active_rows["δ"].astype(float).values if "δ" in active_rows.columns else np.zeros(len(active_rows))
            ms = active_rows["m"].astype(float).values if "m" in active_rows.columns else active_rows["close"].astype(float).values
            mus = active_rows["μ"].astype(float).values if "μ" in active_rows.columns else np.zeros(len(active_rows))
            sigmas = active_rows["σ"].astype(float).values if "σ" in active_rows.columns else np.ones(len(active_rows)) * 0.01
            rs = active_rows["r"].astype(float).values if "r" in active_rows.columns else np.zeros(len(active_rows))
            accs = active_rows["acceleration"].astype(float).values if "acceleration" in active_rows.columns else np.zeros(len(active_rows))
            has_reason_col = "reason" in active_rows.columns
            reasons = active_rows["reason"].astype(str).values if has_reason_col else None

            for i in range(len(active_rows)):
                t_idx = ts_to_idx.get(timestamps[i])
                if t_idx is None:
                    continue
                w = windows[i]
                if pd.isna(w) or int(w) < 1:
                    continue
                d_val = int(directions[i])
                v_val = float(vel_arr[t_idx]) if (vel_arr is not None and np.isfinite(vel_arr[t_idx])) else 0.0
                a_val = float(accs[i]) if pd.notna(accs[i]) and np.isfinite(accs[i]) else 0.0
                if has_reason_col:
                    raw_reason = reasons[i].strip().upper()
                    reason_str = raw_reason if raw_reason in ("REVERSAL", "CONTINUATION") else (
                        "REVERSAL" if (d_val * v_val < 0.0 and d_val * a_val > 0.0) else "CONTINUATION"
                    )
                else:
                    reason_str = "REVERSAL" if (d_val * v_val < 0.0 and d_val * a_val > 0.0) else "CONTINUATION"

                r_val = float(rs[i]) if pd.notna(rs[i]) else 0.0
                gen_base_cands[(gen_name, t_idx)] = {
                    "generator": gen_name,
                    "direction": d_val,
                    "reason": reason_str,
                    "velocity": v_val,
                    "acceleration": a_val,
                    "window_size": int(w),
                    "x_min": float(x_mins[i]),
                    "x_max": float(x_maxs[i]),
                    "mean_price": float(ms[i]) if pd.notna(ms[i]) and np.isfinite(ms[i]) else 0.0,
                    "delta": float(deltas[i]) if pd.notna(deltas[i]) else 0.0,
                    "mu": float(mus[i]) if pd.notna(mus[i]) else 0.0,
                    "sigma": float(sigmas[i]) if pd.notna(sigmas[i]) else 0.01,
                    "base_sigma": (
                        float(base_sigma_arr[t_idx])
                        if (base_sigma_arr is not None and base_sigma_arr[t_idx] > 0.0)
                        else (float(sigmas[i]) if pd.notna(sigmas[i]) else 0.01)
                    ),
                    "r_val": r_val,
                }

        if base_df is None or not gen_base_cands:
            return base_df, signals_by_bar

        # 2. Load continuous transform-state columns from all transform filters at active generator bars
        gen_active_ts_sets = {}
        for gen_name, t_idx in gen_base_cands.keys():
            gen_active_ts_sets.setdefault(gen_name, set()).add(t_idx)

        transform_states = {}  # (gen_name, t_idx) -> {fil_name: state_dict}
        diag_cols = ("p", "r_squared", "predicted_return", "weyl_bias", "spectral_centroid", "coeff_drift")

        for gen_name, fil_map in by_gen.items():
            active_bars = gen_active_ts_sets.get(gen_name)
            if not active_bars:
                continue
            for fil_name in TRANSFORM_FILTER_NAMES:
                csv_path = fil_map.get(fil_name)
                if csv_path is None:
                    continue
                try:
                    df_f = pd.read_csv(csv_path)
                except Exception:
                    continue
                if df_f.empty:
                    continue
                df_f.columns = [str(c).strip().lower() for c in df_f.columns]
                if "timestamp" not in df_f.columns or "r_squared" not in df_f.columns:
                    continue

                n_rows = max(len(df_f), 1)
                bin_sig_series = df_f["signal"] if "signal" in df_f.columns else pd.Series(0, index=df_f.index)
                selectivity = 1.0 - (int(bin_sig_series.isin([1, -1, 1.0, -1.0]).sum()) / n_rows)

                ts_vals = df_f["timestamp"].astype(str).values
                sig_vals = bin_sig_series.values
                col_arrays = {
                    col: pd.to_numeric(df_f[col], errors="coerce").fillna(0.0).values
                    if col in df_f.columns else np.zeros(len(df_f), dtype=float)
                    for col in diag_cols
                }

                for i in range(len(df_f)):
                    t_idx = ts_to_idx.get(ts_vals[i])
                    if t_idx not in active_bars:
                        continue
                    spec_c = float(col_arrays["spectral_centroid"][i])
                    if not np.isfinite(spec_c) or spec_c <= 0.0:
                        continue
                    r2_val = float(col_arrays["r_squared"][i])
                    p_val = float(col_arrays["p"][i])
                    pred_r = float(col_arrays["predicted_return"][i])
                    weyl_b = float(col_arrays["weyl_bias"][i])
                    drift_v = float(col_arrays["coeff_drift"][i])
                    bin_dir = int(sig_vals[i]) if pd.notna(sig_vals[i]) and sig_vals[i] in (1, -1, 1.0, -1.0) else 0
                    transform_states.setdefault((gen_name, t_idx), {})[fil_name] = {
                        "p": float(np.clip(p_val, 0.0, 1.0)) if np.isfinite(p_val) else 0.5,
                        "r_squared": r2_val if np.isfinite(r2_val) else 0.0,
                        "r2_pos": float(np.clip(r2_val, 0.0, 1.0)) if np.isfinite(r2_val) else 0.0,
                        "predicted_return": pred_r if np.isfinite(pred_r) else 0.0,
                        "weyl_bias": weyl_b if np.isfinite(weyl_b) else 0.0,
                        "spectral_centroid": spec_c,
                        "coeff_drift": max(0.0, drift_v) if np.isfinite(drift_v) else 0.0,
                        "binary_dir": bin_dir,
                        "selectivity": selectivity,
                    }

        # 3. Synthesize enriched candidates with cross-filter coherence, causal Weyl centering & tail contrast
        weyl_running = {}
        for (gen_name, t_idx) in sorted(gen_base_cands.keys(), key=lambda k: (k[1], k[0])):
            base_cand = gen_base_cands[(gen_name, t_idx)]
            f_map = transform_states.get((gen_name, t_idx))
            if not f_map:
                continue

            r2_diffs = []
            p_diffs = []
            for g_fil, h_fil in TRANSFORM_FAMILY_PAIRS:
                if g_fil in f_map and h_fil in f_map:
                    r2_diffs.append(f_map[h_fil]["r2_pos"] - f_map[g_fil]["r2_pos"])
                    p_diffs.append(abs(f_map[h_fil]["p"] - f_map[g_fil]["p"]))
            delta_r2_tail = float(np.mean(r2_diffs)) if r2_diffs else 0.0
            delta_p_tail = float(np.mean(p_diffs)) if p_diffs else 0.0
            tail_risk_index = max(0.0, delta_r2_tail) + 0.5 * delta_p_tail

            w_sum = sum(st["r2_pos"] for st in f_map.values())
            if w_sum > 1e-9:
                ens_pred_ret = sum(st["r2_pos"] * st["predicted_return"] for st in f_map.values()) / w_sum
            else:
                ens_pred_ret = 0.0

            d_val = base_cand["direction"]
            bin_confirms = sum(1 for st in f_map.values() if st["binary_dir"] == d_val)
            for fil_name, st in f_map.items():
                wb = st["weyl_bias"]
                if "general" in fil_name:
                    wb_centered = 0.0
                else:
                    acc = weyl_running.setdefault((gen_name, fil_name), [0.0, 0])
                    prior_mean = (acc[0] / acc[1]) if acc[1] >= 5 else -0.50
                    wb_centered = wb - prior_mean
                    acc[0] += wb
                    acc[1] += 1

                cand = {
                    **base_cand,
                    "filter": fil_name,
                    "r_sq": st["r2_pos"],
                    "r_squared_raw": st["r_squared"],
                    "p": st["p"],
                    "predicted_return": st["predicted_return"],
                    "ensemble_pred_return": ens_pred_ret,
                    "weyl_bias": wb,
                    "weyl_bias_centered": wb_centered,
                    "spectral_centroid": st["spectral_centroid"],
                    "coeff_drift": st["coeff_drift"],
                    "delta_r2_tail": delta_r2_tail,
                    "delta_p_tail": delta_p_tail,
                    "tail_risk_index": tail_risk_index,
                    "binary_passed": (st["binary_dir"] == d_val),
                    "binary_confirmations": bin_confirms,
                    "selectivity": st["selectivity"],
                    "has_transform_state": True,
                }
                signals_by_bar.setdefault(t_idx, []).append(cand)

        return base_df, signals_by_bar

    for gen_name, fil_name, csv_path in symbol_entries:
        if (transform_mode == "binary-strict" or exclude_baseline_signals) and fil_name == PLAY_BASELINE_FILTER:
            if base_df is None:
                try:
                    df_b = pd.read_csv(csv_path)
                    if not df_b.empty and len(df_b) >= MIN_RECORDS:
                        df_b.columns = [str(c).strip().lower() for c in df_b.columns]
                        if {"timestamp", "close"}.issubset(df_b.columns):
                            df_b = df_b.sort_values("timestamp").reset_index(drop=True)
                            base_df = (
                                df_b[["timestamp", "open", "high", "low", "close"]].copy()
                                if "open" in df_b.columns
                                else df_b[["timestamp", "close"]].copy()
                            )
                            ts_list = base_df["timestamp"].astype(str).tolist()
                            ts_to_idx = {ts: idx for idx, ts in enumerate(ts_list)}
                            vel_arr = compute_weighted_velocity_series(base_df["close"].astype(float).values)
                except Exception:
                    pass
            continue

        try:
            df = pd.read_csv(csv_path)
        except Exception:
            continue

        if df.empty or len(df) < MIN_RECORDS:
            continue

        df.columns = [str(c).strip().lower() for c in df.columns]
        required_cols = {"timestamp", "close", "signal", "window_size", "x_min", "x_max"}
        if not required_cols.issubset(df.columns):
            continue

        if base_df is None:
            df = df.sort_values("timestamp").reset_index(drop=True)
            base_df = df[["timestamp", "open", "high", "low", "close"]].copy() if "open" in df.columns else df[["timestamp", "close"]].copy()
            ts_list = base_df["timestamp"].astype(str).tolist()
            ts_to_idx = {ts: idx for idx, ts in enumerate(ts_list)}
            vel_arr = compute_weighted_velocity_series(base_df["close"].astype(float).values)

        sig_Mask = df["signal"].isin([1, -1, 1.0, -1.0])
        if not sig_Mask.any():
            continue

        active_rows = df[sig_Mask]
        selectivity = 1.0 - (len(active_rows) / max(len(df), 1))
        timestamps = active_rows["timestamp"].astype(str).values
        directions = active_rows["signal"].astype(int).values
        windows = active_rows["window_size"].values
        x_mins = active_rows["x_min"].astype(float).values
        x_maxs = active_rows["x_max"].astype(float).values
        deltas = active_rows["δ"].astype(float).values if "δ" in active_rows.columns else np.zeros(len(active_rows))
        mus = active_rows["μ"].astype(float).values if "μ" in active_rows.columns else np.zeros(len(active_rows))
        sigmas = active_rows["σ"].astype(float).values if "σ" in active_rows.columns else np.ones(len(active_rows)) * 0.01
        rs = active_rows["r"].astype(float).values if "r" in active_rows.columns else np.zeros(len(active_rows))
        r2_col = active_rows["r_squared"].astype(float).values if "r_squared" in active_rows.columns else None
        accs = active_rows["acceleration"].astype(float).values if "acceleration" in active_rows.columns else np.zeros(len(active_rows))
        has_reason_col = "reason" in active_rows.columns
        reasons = active_rows["reason"].astype(str).values if has_reason_col else None

        for i in range(len(active_rows)):
            t_idx = ts_to_idx.get(timestamps[i])
            if t_idx is None:
                continue
            w = windows[i]
            if pd.isna(w) or int(w) < 1:
                continue
            d_val = int(directions[i])
            v_val = float(vel_arr[t_idx]) if (vel_arr is not None and np.isfinite(vel_arr[t_idx])) else 0.0
            a_val = float(accs[i]) if pd.notna(accs[i]) and np.isfinite(accs[i]) else 0.0
            if has_reason_col:
                raw_reason = reasons[i].strip().upper()
                reason_str = raw_reason if raw_reason in ("REVERSAL", "CONTINUATION") else (
                    "REVERSAL" if (d_val * v_val < 0.0 and d_val * a_val > 0.0) else "CONTINUATION"
                )
            else:
                reason_str = "REVERSAL" if (d_val * v_val < 0.0 and d_val * a_val > 0.0) else "CONTINUATION"

            r_val = float(rs[i]) if pd.notna(rs[i]) else 0.0
            if r2_col is not None and pd.notna(r2_col[i]) and np.isfinite(r2_col[i]) and r2_col[i] > 0.0:
                r_sq_val = float(np.clip(r2_col[i], 0.0, 1.0))
            else:
                r_sq_val = r_val * r_val
            cand = {
                "generator": gen_name,
                "filter": fil_name,
                "direction": d_val,
                "reason": reason_str,
                "velocity": v_val,
                "acceleration": a_val,
                "window_size": int(w),
                "x_min": float(x_mins[i]),
                "x_max": float(x_maxs[i]),
                "delta": float(deltas[i]) if pd.notna(deltas[i]) else 0.0,
                "mu": float(mus[i]) if pd.notna(mus[i]) else 0.0,
                "sigma": float(sigmas[i]) if pd.notna(sigmas[i]) else 0.01,
                "r_sq": r_sq_val,
                "selectivity": selectivity,
                "has_transform_state": False,
            }
            signals_by_bar.setdefault(t_idx, []).append(cand)

    return base_df, signals_by_bar


def select_best_candidate_at_bar(
    candidates,
    last_close: float,
    capital: float,
    enable_drift_barriers: bool = True,
    risk_mult: float = 1.0,
    barrier_mode: str = "legacy",
    vol_blend_alpha: float = DEFAULT_VOL_BLEND_ALPHA,
    m7_k_tp: float = DEFAULT_M7_K_TP,
):
    """
    Given all candidate signals at bar t, filter to tradeable signals under Alpaca rules
    and return the candidate with the highest ensemble score.
    Returns: (best_candidate_dict, skipped_invalid_count)
    """
    if not candidates:
        return None, 0

    dir_counts = Counter(c["direction"] for c in candidates)
    total_cands = len(candidates)
    gen_filter_counts = Counter(c["generator"] for c in candidates)
    max_filters = max(len(FILTER_NAMES), 1)
    max_models = max(len(GENERATOR_NAMES) * len(FILTER_NAMES), total_cands, 1)

    best_cand = None
    best_score = -1.0
    skipped = 0

    for cand in candidates:
        direction = cand["direction"]
        reason = cand.get("reason", "CONTINUATION")
        velocity = float(cand.get("velocity", 0.0))
        acceleration = float(cand.get("acceleration", 0.0))
        x_min_val = cand["x_min"]
        x_max_val = cand["x_max"]
        delta = cand["delta"]
        mu = cand["mu"]
        sigma = cand["sigma"]
        phys_sigma = float(cand.get("base_sigma", sigma))
        if not np.isfinite(phys_sigma) or phys_sigma <= 0.0:
            phys_sigma = sigma
        r_sq = cand["r_sq"]
        window_size = cand["window_size"]

        tp_price, sl_raw = compute_barriers(
            direction,
            last_close,
            x_min_val,
            x_max_val,
            delta,
            mu=mu,
            window_size=window_size,
            apply_drift_shift=enable_drift_barriers,
            barrier_mode=barrier_mode,
            vol_blend_alpha=vol_blend_alpha,
            m7_k_tp=m7_k_tp,
            sigma=phys_sigma,
            mean_price=float(cand.get("mean_price", last_close)),
            reason=reason,
            velocity=velocity,
            acceleration=acceleration,
        )
        if tp_price is None or sl_raw is None:
            skipped += 1
            continue

        base_sl_dist = abs(last_close - sl_raw)
        tau_star = 0.0
        overshoot_c = 0.0

        if (
            reason == "REVERSAL"
            and (direction * velocity < 0.0)
            and (direction * acceleration > 0.0)
            and abs(acceleration) > 1e-12
        ):
            tau_star = abs(velocity) / abs(acceleration)
            turnaround_ratio = tau_star / max(float(window_size), 1.0)
            # Stage 1: Inflection Confirmation Gate (reject sluggish reversals that turn too late in W)
            if turnaround_ratio > REVERSAL_MAX_TURNAROUND_RATIO:
                skipped += 1
                continue
            raw_overshoot = (velocity * velocity) / (2.0 * abs(acceleration))
            overshoot_c = min(raw_overshoot, REVERSAL_MAX_OVERSHOOT_SL_RATIO * base_sl_dist)

        # Continuous integral-transform state gating & regime adaptation (aligned with trading.py)
        has_tstate = bool(cand.get("has_transform_state", False))
        beta_sl_eff = REVERSAL_SL_CUSHION_FRAC
        stability_mult = 1.0
        tail_throttle = 1.0
        transform_state_mult = 1.0

        if has_tstate:
            coeff_drift = float(cand.get("coeff_drift", 0.0))
            tail_risk_idx = float(cand.get("tail_risk_index", 0.0))
            spec_centroid = float(cand.get("spectral_centroid", 0.0))
            weyl_c = float(cand.get("weyl_bias_centered", 0.0))
            p_val = float(cand.get("p", 0.5))
            pred_ret = float(cand.get("predicted_return", 0.0))
            ens_pred_ret = float(cand.get("ensemble_pred_return", pred_ret))
            binary_passed = bool(cand.get("binary_passed", False))
            bin_confirms = int(cand.get("binary_confirmations", 0))

            if not binary_passed:
                skipped += 1
                continue
            if r_sq < CONTINUOUS_MIN_R2 or coeff_drift > CONTINUOUS_MAX_COEFF_DRIFT:
                skipped += 1
                continue

            eff_pred_ret = 0.5 * pred_ret + 0.5 * ens_pred_ret
            z_pred = (direction * eff_pred_ret) / max(phys_sigma, 1e-4) if np.isfinite(phys_sigma) else 0.0
            if z_pred < CONTINUOUS_MIN_PRED_Z:
                skipped += 1
                continue

            if reason == "REVERSAL":
                beta_sl_eff = REVERSAL_SL_CUSHION_FRAC + min(0.15, CONTINUOUS_TAIL_RISK_SL_SCALE * tail_risk_idx)
                if spec_centroid > CONTINUOUS_HIGH_FREQ_NU:
                    beta_sl_eff = min(0.75, beta_sl_eff + 0.05)

            stability_mult = 1.0 / (1.0 + 0.15 * min(coeff_drift, 10.0))
            tail_throttle = max(0.85, 1.0 - 0.20 * tail_risk_idx)

            pred_term = 1.0 + 0.25 * math.tanh(z_pred)
            p_dir = p_val if direction == 1 else (1.0 - p_val)
            cdf_term = 0.85 + 0.30 * float(np.clip(p_dir, 0.0, 1.0))
            weyl_term = 1.0 + 0.10 * math.tanh(direction * weyl_c)
            if reason == "CONTINUATION" and spec_centroid < CONTINUOUS_LOW_FREQ_NU:
                spec_term = 1.08
            elif reason == "REVERSAL" and spec_centroid > CONTINUOUS_HIGH_FREQ_NU:
                spec_term = 1.06
            else:
                spec_term = 1.0
            consensus_bonus = 1.0 + 0.04 * min(bin_confirms, 6)
            transform_state_mult = stability_mult * pred_term * cdf_term * weyl_term * spec_term * consensus_bonus

        # Stage 2: Bounded Kinematic Overshoot Cushion on SL
        sl_price = sl_raw - direction * (beta_sl_eff * overshoot_c)
        if not np.isfinite(sl_price) or sl_price <= 0.0:
            skipped += 1
            continue

        # Stage 3 Planning: Two-Tranche Staged Limit/Pullback Entry when tau* >= 1.0 bar
        use_staged_pb = (
            reason == "REVERSAL"
            and REVERSAL_PULLBACK_TRANCHE_WEIGHT > 0.0
            and REVERSAL_PULLBACK_LIMIT_FRAC > 0.0
            and overshoot_c > 0.0
            and tau_star >= 1.0
        )
        pb_limit_price = last_close - direction * (REVERSAL_PULLBACK_LIMIT_FRAC * overshoot_c)
        if use_staged_pb and (
            not np.isfinite(pb_limit_price)
            or pb_limit_price <= 0.0
            or (direction == 1 and pb_limit_price <= sl_price)
            or (direction == -1 and pb_limit_price >= sl_price)
        ):
            use_staged_pb = False

        eff_entry_ref = (
            (1.0 - REVERSAL_PULLBACK_TRANCHE_WEIGHT) * last_close
            + REVERSAL_PULLBACK_TRANCHE_WEIGHT * pb_limit_price
        ) if use_staged_pb else last_close

        tp_distance = direction * (tp_price - eff_entry_ref)
        sl_distance = direction * (eff_entry_ref - sl_price)
        if (
            sl_distance <= 0.0
            or tp_distance <= 0.0
            or (tp_distance / sl_distance) < MIN_RR_RATIO
            or (tp_distance / eff_entry_ref) < MIN_TP_PCT
        ):
            skipped += 1
            continue

        x_min_eff = min(x_min_val, sl_price) if direction == 1 else x_min_val
        x_max_eff = max(x_max_val, sl_price) if direction == -1 else x_max_val

        raw_leverage = compute_optimal_leverage(
            direction=direction,
            entry_price=eff_entry_ref,
            sl_price=sl_price,
            tp_price=tp_price,
            x_min=x_min_eff,
            x_max=x_max_eff,
            delta=delta,
            mu=mu,
            sigma=sigma,
            r_sq=r_sq,
            max_leverage=MAX_LEVERAGE,
        )
        if has_tstate:
            lev_scale = min(1.0, (0.80 + 0.20 * stability_mult) * tail_throttle)
            leverage = max(1, int(math.floor(raw_leverage * lev_scale + 0.5)))
        else:
            leverage = raw_leverage

        risk_budget = capital * (RISK_PCT * risk_mult * (tail_throttle if has_tstate else 1.0)) * leverage
        desired_shares = risk_budget / sl_distance
        max_shares_by_capital = (capital * MAX_POSITION_PCT * leverage) / eff_entry_ref
        shares = float(math.floor(min(desired_shares, max_shares_by_capital)))
        if shares < 1.0:
            skipped += 1
            continue

        est_exit_price = tp_price
        unit_fee_info = compute_alpaca_fees_and_costs(
            shares=1.0, entry_price=eff_entry_ref, exit_price=est_exit_price, direction=direction
        )
        pos_fee_info = compute_alpaca_fees_and_costs(
            shares=shares, entry_price=eff_entry_ref, exit_price=est_exit_price, direction=direction
        )
        required_min_delta = max(unit_fee_info["per_share_cost"], pos_fee_info["per_share_cost"])
        if delta < required_min_delta:
            skipped += 1
            continue

        consensus_ratio = dir_counts[direction] / max_models
        filter_agreement_ratio = gen_filter_counts[cand["generator"]] / max_filters

        score = score_signal_candidate(
            direction=direction,
            entry_price=eff_entry_ref,
            tp_price=tp_price,
            sl_price=sl_price,
            x_min=x_min_eff,
            x_max=x_max_eff,
            delta=delta,
            mu=mu,
            sigma=sigma,
            r_sq=r_sq,
            window_size=window_size,
            consensus_ratio=consensus_ratio,
            filter_agreement_ratio=filter_agreement_ratio,
            selectivity=cand.get("selectivity", 0.0),
            transform_state_mult=transform_state_mult,
        )

        if score > best_score:
            best_score = score
            pb_ttl = min(int(math.ceil(tau_star)), REVERSAL_PULLBACK_MAX_TTL) if use_staged_pb else 0
            best_cand = {
                **cand,
                "tp_price": tp_price,
                "sl_price": sl_price,
                "leverage": leverage,
                "shares": shares,
                "score": score,
                "use_staged_pb": use_staged_pb,
                "pb_limit_price": pb_limit_price,
                "pb_ttl": pb_ttl,
            }

    return best_cand, skipped


def compute_layer2_state(events, up_to_bar: int = None) -> dict:
    """
    Compute Layer 2 causal walk-forward eligibility metrics (PortfolioContruction.md Sec 3.1):
      - Exponentially decayed Profit Factor (gamma = 0.90)
      - Empirical Bayes shrunk expectancy E_Bayes(R) (N_0 = 5, mu_0 = 0.0)
      - Causal SL whipsaw rate (%)
    Each event is (exit_idx, check_end_idx, r_mult, hit_sl, is_whipsaw).
    When up_to_bar is provided, only trade outcomes with exit_idx <= up_to_bar and
    SL whipsaw checks with check_end_idx <= up_to_bar are visible.
    """
    if up_to_bar is None:
        r_vals = [float(ev[2]) for ev in events]
        sl_events = [ev for ev in events if ev[3]]
    else:
        r_vals = [float(ev[2]) for ev in events if ev[0] <= up_to_bar]
        sl_events = [ev for ev in events if ev[3] and ev[1] <= up_to_bar]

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
        eligible = True
        tier = "COLD_START"
        require_pde = True
        risk_mult = LAYER2_COLD_START_RISK
    elif (
        pf >= LAYER2_MIN_PF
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


def align_baseline_events_to_df(baseline_ts_events, base_df: pd.DataFrame) -> list:
    """Map timestamp-keyed baseline events onto base_df bar indices."""
    if not baseline_ts_events or base_df is None or base_df.empty:
        return []
    ts_list = base_df["timestamp"].astype(str).tolist()
    ts_to_idx = {ts: idx for idx, ts in enumerate(ts_list)}
    aligned = []
    for exit_ts, check_end_ts, r_mult, hit_sl, is_whipsaw in baseline_ts_events:
        ex_idx = ts_to_idx.get(exit_ts)
        if ex_idx is None:
            pos = bisect_right(ts_list, exit_ts) - 1
            ex_idx = max(0, pos)
        chk_idx = ts_to_idx.get(check_end_ts)
        if chk_idx is None:
            pos = bisect_right(ts_list, check_end_ts) - 1
            chk_idx = max(ex_idx, pos)
        aligned.append((ex_idx, chk_idx, r_mult, hit_sl, is_whipsaw))
    return aligned


def evaluate_baseline_eligibility(
    symbol_entries,
    enable_drift_barriers: bool = True,
    min_entry_price: float = DEFAULT_MIN_ENTRY_PRICE,
):
    """
    Evaluate Layer 2 eligibility strictly over all 'baseline' generator streams.
    Returns: (passed_overall: bool, baseline_ts_events: list, overall_state: dict)
    Baseline transactions are used ONLY for eligibility gating and are never emitted to CSV.
    """
    baseline_entries = [
        (g, f, p) for (g, f, p) in symbol_entries if f == PLAY_BASELINE_FILTER
    ]
    if not baseline_entries:
        return False, [], None

    base_df, signals_by_bar = load_symbol_ensemble_data(
        baseline_entries, transform_mode="binary", exclude_baseline_signals=False
    )
    if base_df is None or len(base_df) < MIN_RECORDS or not signals_by_bar:
        return False, [], None

    timestamps = base_df["timestamp"].astype(str).values
    closes = base_df["close"].astype(float).values
    opens = base_df["open"].astype(float).values if "open" in base_df.columns else closes
    highs = base_df["high"].astype(float).values if "high" in base_df.columns else closes
    lows = base_df["low"].astype(float).values if "low" in base_df.columns else closes
    split_mask = compute_trailing_split_mask(opens, highs, lows, closes)
    n = len(base_df)

    capital = float(INITIAL_CAPITAL)
    active_until_idx = -1
    baseline_events = []

    for t in sorted(signals_by_bar.keys()):
        if t <= active_until_idx or t + 1 >= n:
            continue
        if split_mask[t]:
            continue
        if capital <= 0.0:
            break

        decision_price = float(closes[t])
        if not np.isfinite(decision_price) or decision_price <= 0.0 or decision_price < min_entry_price:
            continue

        best_cand, _ = select_best_candidate_at_bar(
            signals_by_bar[t], decision_price, capital, enable_drift_barriers=enable_drift_barriers
        )
        if best_cand is None:
            continue

        entry_price = float(opens[t + 1])
        if not np.isfinite(entry_price) or entry_price <= 0.0:
            continue
        if is_split_discontinuity(decision_price, entry_price, float(highs[t + 1]), float(lows[t + 1])):
            continue

        direction = best_cand["direction"]
        tp_price = best_cand["tp_price"]
        sl_price = best_cand["sl_price"]
        total_shares = best_cand["shares"]
        horizon_end_idx = t + int(best_cand["window_size"])

        exit_price = None
        exit_idx = None
        exit_reason = None

        for idx in range(t + 1, n):
            b_open = float(opens[idx])
            b_high = float(highs[idx])
            b_low = float(lows[idx])
            b_close = float(closes[idx])

            if idx > (t + 1) and is_split_discontinuity(float(closes[idx - 1]), b_open, b_high, b_low):
                exit_price = float(closes[idx - 1])
                exit_idx = idx - 1
                exit_reason = "TIMEOUT"
                break

            if direction == 1:
                if b_open <= sl_price:
                    exit_price = b_open; exit_idx = idx; exit_reason = "SL"; break
                if b_open >= tp_price:
                    exit_price = b_open; exit_idx = idx; exit_reason = "TP"; break
                if b_low <= sl_price:
                    exit_price = sl_price; exit_idx = idx; exit_reason = "SL"; break
                if b_high >= tp_price:
                    exit_price = tp_price; exit_idx = idx; exit_reason = "TP"; break
            else:
                if b_open >= sl_price:
                    exit_price = b_open; exit_idx = idx; exit_reason = "SL"; break
                if b_open <= tp_price:
                    exit_price = b_open; exit_idx = idx; exit_reason = "TP"; break
                if b_high >= sl_price:
                    exit_price = sl_price; exit_idx = idx; exit_reason = "SL"; break
                if b_low <= tp_price:
                    exit_price = tp_price; exit_idx = idx; exit_reason = "TP"; break

            if idx == n - 1:
                exit_price = b_close; exit_idx = idx; exit_reason = "TIMEOUT"; break

        fees = compute_alpaca_fees_and_costs(
            shares=total_shares, entry_price=entry_price, exit_price=exit_price, direction=direction
        )["total_cost"]
        net_pnl = total_shares * (exit_price - entry_price) * direction - fees
        risk_dollars = max(total_shares * abs(entry_price - sl_price), 1e-6)
        r_mult = net_pnl / risk_dollars

        hit_sl = (exit_reason == "SL")
        is_whipsaw = False
        check_end_idx = exit_idx
        if hit_sl:
            check_end_idx = min(max(horizon_end_idx, exit_idx), n - 1)
            for k_w in range(exit_idx + 1, check_end_idx + 1):
                if (direction == 1 and highs[k_w] >= tp_price) or (direction == -1 and lows[k_w] <= tp_price):
                    is_whipsaw = True
                    break

        baseline_events.append((
            str(timestamps[exit_idx]),
            str(timestamps[check_end_idx]),
            float(r_mult),
            bool(hit_sl),
            bool(is_whipsaw),
        ))
        capital += net_pnl
        active_until_idx = exit_idx

    overall_state = compute_layer2_state(baseline_events, up_to_bar=None)
    passed_overall = (
        overall_state["n_trades"] >= LAYER2_MIN_RESOLVED
        and overall_state["pf"] >= LAYER2_MIN_PF
        and overall_state["e_bayes"] > 0.0
        and overall_state["whipsaw_pct"] < LAYER2_MAX_WHIPSAW_PCT
    )
    return passed_overall, baseline_events, overall_state


def extract_today_signal_from_loaded(
    symbol: str,
    base_df: pd.DataFrame,
    signals_by_bar: dict,
    enable_drift_barriers: bool = True,
    min_price: float = DEFAULT_MIN_ENTRY_PRICE,
    layer2_events: list = None,
    barrier_mode: str = DEFAULT_BARRIER_MODE,
    vol_blend_alpha: float = DEFAULT_VOL_BLEND_ALPHA,
    m7_k_tp: float = DEFAULT_M7_K_TP,
):
    if base_df is None or base_df.empty or not signals_by_bar:
        return None

    today_date = datetime.date.today()
    today_str = today_date.isoformat()
    ts_str = base_df["timestamp"].astype(str).str.slice(0, 10)
    is_today = ts_str == today_str
    if not is_today.any():
        try:
            ts_dt = pd.to_datetime(base_df["timestamp"], errors="coerce")
            is_today = ts_dt.dt.date == today_date
        except Exception:
            return None

    today_indices = [idx for idx in base_df.index[is_today] if idx in signals_by_bar]
    if not today_indices:
        return None

    t = today_indices[-1]
    last_close = float(base_df.at[t, "close"])
    if not np.isfinite(last_close) or last_close < min_price:
        return None
    closes_arr = base_df["close"].astype(float).values
    opens_arr = base_df["open"].astype(float).values if "open" in base_df.columns else closes_arr
    highs_arr = base_df["high"].astype(float).values if "high" in base_df.columns else closes_arr
    lows_arr = base_df["low"].astype(float).values if "low" in base_df.columns else closes_arr
    if has_trailing_split_discontinuity(opens_arr, highs_arr, lows_arr, closes_arr, int(t)):
        return None
    timestamp = str(base_df.at[t, "timestamp"])

    candidates = signals_by_bar[t]
    risk_mult = 1.0
    if layer2_events is not None:
        l2_state = compute_layer2_state(layer2_events, up_to_bar=t)
        if not l2_state["eligible"]:
            return None
        if l2_state["require_pde"]:
            candidates = [c for c in candidates if c["filter"] in PDE_CONFIRM_FILTERS]
            if not candidates:
                return None
        risk_mult = l2_state["risk_mult"]

    best_cand, _ = select_best_candidate_at_bar(
        candidates,
        last_close,
        INITIAL_CAPITAL,
        enable_drift_barriers=enable_drift_barriers,
        risk_mult=risk_mult,
        barrier_mode=barrier_mode,
        vol_blend_alpha=vol_blend_alpha,
        m7_k_tp=m7_k_tp,
    )
    if best_cand is None:
        return None

    direction = best_cand["direction"]
    reason = best_cand.get("reason", "CONTINUATION")
    tp_price = best_cand["tp_price"]
    sl_price = best_cand["sl_price"]
    use_pb = bool(best_cand.get("use_staged_pb", False))
    pb_lim = float(best_cand.get("pb_limit_price", last_close))
    eff_ref = (
        (1.0 - REVERSAL_PULLBACK_TRANCHE_WEIGHT) * last_close
        + REVERSAL_PULLBACK_TRANCHE_WEIGHT * pb_lim
    ) if use_pb else last_close
    sl_dist = abs(eff_ref - sl_price)
    tp_dist = abs(tp_price - eff_ref)
    rr_ratio = round(tp_dist / sl_dist, 2) if sl_dist > 0.0 else 0.0
    entry_plan = f"85% MKT + 15% LMT@{pb_lim:.2f}" if use_pb else "100% MKT"

    rec = {
        "Symbol": symbol,
        "Timestamp": timestamp,
        "Generator": best_cand["generator"],
        "Filter": best_cand["filter"],
        "Signal": "BUY (LONG)" if direction == 1 else "SELL (SHORT)",
        "Reason": reason,
        "Entry Plan": entry_plan,
        "Close ($)": round(last_close, 4),
        "TP ($)": round(tp_price, 4),
        "SL ($)": round(sl_price, 4),
        "R/R": rr_ratio,
        "Leverage": f"{best_cand['leverage']}x",
        "Horizon (Bars)": best_cand["window_size"],
        "μ (%)": round(best_cand["mu"] * 100.0, 3),
        "σ (%)": round(best_cand["sigma"] * 100.0, 3),
        "δ ($)": round(best_cand["delta"], 4),
    }
    if best_cand.get("has_transform_state", False):
        rec["R^2"] = round(float(best_cand.get("r_sq", 0.0)), 4)
        rec["PredRet (%)"] = round(float(best_cand.get("predicted_return", 0.0)) * 100.0, 3)
        rec["Weyl"] = round(float(best_cand.get("weyl_bias", 0.0)), 4)
        rec["Nu"] = round(float(best_cand.get("spectral_centroid", 0.0)), 3)
        rec["Drift"] = round(float(best_cand.get("coeff_drift", 0.0)), 3)
    return rec


def evaluate_symbol_task(task_tuple):
    barrier_mode = DEFAULT_BARRIER_MODE
    vol_blend_alpha = DEFAULT_VOL_BLEND_ALPHA
    m7_k_tp = DEFAULT_M7_K_TP
    if len(task_tuple) == 9:
        symbol, symbol_entries, transform_mode, enable_drift_barriers, min_entry_price, enable_layer2, barrier_mode, vol_blend_alpha, m7_k_tp = task_tuple
    elif len(task_tuple) == 6:
        symbol, symbol_entries, transform_mode, enable_drift_barriers, min_entry_price, enable_layer2 = task_tuple
    elif len(task_tuple) == 5:
        symbol, symbol_entries, transform_mode, enable_drift_barriers, min_entry_price = task_tuple
        enable_layer2 = True
    elif len(task_tuple) == 4:
        symbol, symbol_entries, transform_mode, enable_drift_barriers = task_tuple
        min_entry_price = DEFAULT_MIN_ENTRY_PRICE
        enable_layer2 = True
    elif len(task_tuple) == 3:
        symbol, symbol_entries, transform_mode = task_tuple
        enable_drift_barriers = True
        min_entry_price = DEFAULT_MIN_ENTRY_PRICE
        enable_layer2 = True
    else:
        symbol, symbol_entries = task_tuple
        transform_mode = "continuous"
        enable_drift_barriers = True
        min_entry_price = DEFAULT_MIN_ENTRY_PRICE
        enable_layer2 = True

    baseline_ts_events = None
    baseline_overall = None
    if enable_layer2:
        passed_l2, baseline_ts_events, baseline_overall = evaluate_baseline_eligibility(
            symbol_entries,
            enable_drift_barriers=enable_drift_barriers,
            min_entry_price=min_entry_price,
        )
        if not passed_l2:
            return None

    base_df, signals_by_bar = load_symbol_ensemble_data(
        symbol_entries,
        transform_mode=transform_mode,
        exclude_baseline_signals=enable_layer2,
    )
    if base_df is None or len(base_df) < MIN_RECORDS or not signals_by_bar:
        return None

    layer2_events = (
        align_baseline_events_to_df(baseline_ts_events, base_df) if enable_layer2 else None
    )

    today_sig = extract_today_signal_from_loaded(
        symbol,
        base_df,
        signals_by_bar,
        enable_drift_barriers=enable_drift_barriers,
        min_price=min_entry_price,
        layer2_events=layer2_events,
        barrier_mode=barrier_mode,
        vol_blend_alpha=vol_blend_alpha,
        m7_k_tp=m7_k_tp,
    )

    closes = base_df["close"].astype(float).values
    opens = base_df["open"].astype(float).values if "open" in base_df.columns else closes
    highs = base_df["high"].astype(float).values if "high" in base_df.columns else closes
    lows = base_df["low"].astype(float).values if "low" in base_df.columns else closes
    split_mask = compute_trailing_split_mask(opens, highs, lows, closes)
    n = len(base_df)

    capital = float(INITIAL_CAPITAL)
    peak_capital = capital
    max_drawdown_pct = 0.0

    evaluations = 0
    skipped_low_delta = 0
    tp_hits = 0
    sl_hits = 0
    timeout_exits = 0
    winning_trades = 0
    long_wins = 0
    short_wins = 0

    gross_profit = 0.0
    gross_loss = 0.0
    total_fees_paid = 0.0
    holding_bars_list = []
    leverages_used = []
    generator_Selections = Counter()
    filter_selections = Counter()

    active_until_idx = -1

    for t in sorted(signals_by_bar.keys()):
        if t <= active_until_idx:
            continue
        if t + 1 >= n:
            continue
        if split_mask[t]:
            continue
        if capital <= 0.0:
            break

        decision_price = float(closes[t])
        if not np.isfinite(decision_price) or decision_price <= 0.0 or decision_price < min_entry_price:
            continue

        candidates = signals_by_bar[t]
        l2_risk_mult = 1.0
        if layer2_events is not None:
            l2_state = compute_layer2_state(layer2_events, up_to_bar=t)
            if not l2_state["eligible"]:
                continue
            if l2_state["require_pde"]:
                candidates = [c for c in candidates if c["filter"] in PDE_CONFIRM_FILTERS]
                if not candidates:
                    continue
            l2_risk_mult = l2_state["risk_mult"]

        best_cand, skipped_count = select_best_candidate_at_bar(
            candidates,
            decision_price,
            capital,
            enable_drift_barriers=enable_drift_barriers,
            risk_mult=l2_risk_mult,
            barrier_mode=barrier_mode,
            vol_blend_alpha=vol_blend_alpha,
            m7_k_tp=m7_k_tp,
        )
        if best_cand is None:
            if skipped_count > 0:
                skipped_low_delta += 1
            continue

        entry_price = float(opens[t + 1])
        if not np.isfinite(entry_price) or entry_price <= 0.0:
            continue

        if is_split_discontinuity(decision_price, entry_price, float(highs[t + 1]), float(lows[t + 1])):
            skipped_low_delta += 1
            continue

        direction = best_cand["direction"]
        tp_price = best_cand["tp_price"]
        sl_price = best_cand["sl_price"]
        leverage = best_cand["leverage"]
        total_shares = best_cand["shares"]

        # Stage 3 Execution: Split into core market-on-open tranche + optional pullback limit tranche
        use_pb = bool(best_cand.get("use_staged_pb", False)) and total_shares >= 2.0
        pb_limit_price = float(best_cand.get("pb_limit_price", entry_price))
        pb_ttl = int(best_cand.get("pb_ttl", 0))

        if use_pb:
            # If open[t+1] already opened at or better than pb_limit_price (without gapping past SL), fill 100% at open
            if (
                (direction == 1 and sl_price < entry_price <= pb_limit_price)
                or (direction == -1 and pb_limit_price <= entry_price < sl_price)
            ):
                sh_core = total_shares
                sh_pb = 0.0
                use_pb = False
            else:
                sh_pb = float(math.floor(total_shares * REVERSAL_PULLBACK_TRANCHE_WEIGHT))
                sh_core = total_shares - sh_pb
                if sh_pb < 1.0 or sh_core < 1.0:
                    sh_core = total_shares
                    sh_pb = 0.0
                    use_pb = False
        else:
            sh_core = total_shares
            sh_pb = 0.0

        pb_filled = False
        pb_fill_price = 0.0
        pb_max_idx = t + pb_ttl

        evaluations += 1
        leverages_used.append(leverage)
        generator_Selections[best_cand["generator"]] += 1
        filter_selections[best_cand["filter"]] += 1

        t1_exit_price = None
        t1_exit_idx = None
        t1_exit_reason = None

        for idx in range(t + 1, n):
            b_open = float(opens[idx])
            b_high = float(highs[idx])
            b_low = float(lows[idx])
            b_close = float(closes[idx])

            if idx > (t + 1) and is_split_discontinuity(float(closes[idx - 1]), b_open, b_high, b_low):
                t1_exit_price = float(closes[idx - 1])
                t1_exit_idx = idx - 1
                t1_exit_reason = "TIMEOUT"
                break

            # Fill resting pullback limit tranche if price probes pb_limit_price within [t + 1, t + pb_ttl]
            if use_pb and not pb_filled and idx <= pb_max_idx:
                if direction == 1 and b_open > sl_price:
                    if b_open <= pb_limit_price:
                        pb_filled = True
                        pb_fill_price = b_open
                    elif b_low <= pb_limit_price:
                        pb_filled = True
                        pb_fill_price = pb_limit_price
                elif direction == -1 and b_open < sl_price:
                    if b_open >= pb_limit_price:
                        pb_filled = True
                        pb_fill_price = b_open
                    elif b_high >= pb_limit_price:
                        pb_filled = True
                        pb_fill_price = pb_limit_price

            if direction == 1:
                if b_open <= sl_price:
                    t1_exit_price = b_open; t1_exit_idx = idx; t1_exit_reason = "SL"; break
                if b_open >= tp_price:
                    t1_exit_price = b_open; t1_exit_idx = idx; t1_exit_reason = "TP"; break

                hit_sl = b_low <= sl_price
                hit_tp = b_high >= tp_price
                if hit_sl and hit_tp:
                    t1_exit_price = sl_price; t1_exit_idx = idx; t1_exit_reason = "SL"; break
                elif hit_sl:
                    t1_exit_price = sl_price; t1_exit_idx = idx; t1_exit_reason = "SL"; break
                elif hit_tp:
                    t1_exit_price = tp_price; t1_exit_idx = idx; t1_exit_reason = "TP"; break
            else:
                if b_open >= sl_price:
                    t1_exit_price = b_open; t1_exit_idx = idx; t1_exit_reason = "SL"; break
                if b_open <= tp_price:
                    t1_exit_price = b_open; t1_exit_idx = idx; t1_exit_reason = "TP"; break

                hit_sl = b_high >= sl_price
                hit_tp = b_low <= tp_price
                if hit_sl and hit_tp:
                    t1_exit_price = sl_price; t1_exit_idx = idx; t1_exit_reason = "SL"; break
                elif hit_sl:
                    t1_exit_price = sl_price; t1_exit_idx = idx; t1_exit_reason = "SL"; break
                elif hit_tp:
                    t1_exit_price = tp_price; t1_exit_idx = idx; t1_exit_reason = "TP"; break

            if idx == n - 1:
                t1_exit_price = b_close; t1_exit_idx = idx; t1_exit_reason = "TIMEOUT"; break

        if t1_exit_reason == "TP":
            tp_hits += 1
        elif t1_exit_reason == "SL":
            sl_hits += 1
        else:
            timeout_exits += 1

        core_fees = compute_alpaca_fees_and_costs(
            shares=sh_core, entry_price=entry_price, exit_price=t1_exit_price, direction=direction
        )
        total_fees = core_fees["total_cost"]
        gross_pnl = sh_core * (t1_exit_price - entry_price) * direction

        if pb_filled and sh_pb > 0.0:
            pb_fees = compute_alpaca_fees_and_costs(
                shares=sh_pb, entry_price=pb_fill_price, exit_price=t1_exit_price, direction=direction
            )
            total_fees += pb_fees["total_cost"]
            gross_pnl += sh_pb * (t1_exit_price - pb_fill_price) * direction

        total_fees_paid += total_fees
        net_pnl = gross_pnl - total_fees

        capital += net_pnl
        active_until_idx = t1_exit_idx
        bars_held = (t1_exit_idx - (t + 1)) + 1
        holding_bars_list.append(bars_held)

        if net_pnl > 0.0:
            winning_trades += 1
            if direction == 1:
                long_wins += 1
            else:
                short_wins += 1
            gross_profit += net_pnl
        else:
            gross_loss += abs(net_pnl)

        if capital > peak_capital:
            peak_capital = capital
        elif peak_capital > 0.0:
            dd = ((peak_capital - capital) / peak_capital) * 100.0
            if dd > max_drawdown_pct:
                max_drawdown_pct = dd

    if evaluations == 0:
        return None

    win_rate = (winning_trades / evaluations) * 100.0
    tp_rate = (tp_hits / evaluations) * 100.0
    sl_rate = (sl_hits / evaluations) * 100.0
    total_return_pct = ((capital - INITIAL_CAPITAL) / INITIAL_CAPITAL) * 100.0
    profit_factor = (gross_profit / gross_loss) if gross_loss > 0.0 else np.inf
    avg_hold_bars = float(np.mean(holding_bars_list)) if holding_bars_list else 0.0
    avg_leverage = int(math.ceil(float(np.mean(leverages_used)))) if leverages_used else 1
    top_gen = generator_Selections.most_common(1)[0][0] if generator_Selections else "N/A"
    top_fil = filter_selections.most_common(1)[0][0] if filter_selections else "N/A"

    record = {
        "Symbol": symbol,
        "Best Generator": top_gen,
        "Best Filter": top_fil,
        "Evaluations": evaluations,
        "δ < Fees": skipped_low_delta,
        "Wins": winning_trades,
        "Long Wins": long_wins,
        "Short Wins": short_wins,
        "TP Hits": tp_hits,
        "SL Hits": sl_hits,
        "Timeouts": timeout_exits,
        "Win Rate (%)": round(win_rate, 2),
        "TP Hit Rate (%)": round(tp_rate, 2),
        "SL Hit Rate (%)": round(sl_rate, 2),
        "Optimal Leverage": avg_leverage,
        "Total Fees ($)": round(total_fees_paid, 2),
        "Profit Factor": round(profit_factor, 2),
        "Max Drawdown (%)": round(max_drawdown_pct, 2),
        "Return (%)": round(total_return_pct, 2),
        "Final Capital ($)": round(capital, 2),
        "Avg Hold Bars": round(avg_hold_bars, 2),
        "_today_signal": today_sig,
    }
    if baseline_overall is not None:
        record["Baseline N"] = int(baseline_overall["n_trades"])
        record["Baseline PF"] = round(min(baseline_overall["pf"], 999.99), 2)
        record["Baseline E(R)"] = round(baseline_overall["e_bayes"], 4)
        record["Baseline Whipsaw (%)"] = round(baseline_overall["whipsaw_pct"], 2)
    return record


def extract_latest_ensemble_signal_task(task_tuple):
    if len(task_tuple) == 6:
        symbol, symbol_entries, transform_mode, enable_drift_barriers, min_entry_price, enable_layer2 = task_tuple
    elif len(task_tuple) == 5:
        symbol, symbol_entries, transform_mode, enable_drift_barriers, min_entry_price = task_tuple
        enable_layer2 = True
    elif len(task_tuple) == 4:
        symbol, symbol_entries, transform_mode, enable_drift_barriers = task_tuple
        min_entry_price = DEFAULT_MIN_ENTRY_PRICE
        enable_layer2 = True
    elif len(task_tuple) == 3:
        symbol, symbol_entries, transform_mode = task_tuple
        enable_drift_barriers = True
        min_entry_price = DEFAULT_MIN_ENTRY_PRICE
        enable_layer2 = True
    else:
        symbol, symbol_entries = task_tuple
        transform_mode = "continuous"
        enable_drift_barriers = True
        min_entry_price = DEFAULT_MIN_ENTRY_PRICE
        enable_layer2 = True

    layer2_events = None
    baseline_ts_events = None
    if enable_layer2:
        passed_l2, baseline_ts_events, _ = evaluate_baseline_eligibility(
            symbol_entries,
            enable_drift_barriers=enable_drift_barriers,
            min_entry_price=min_entry_price,
        )
        if not passed_l2:
            return None

    base_df, signals_by_bar = load_symbol_ensemble_data(
        symbol_entries,
        transform_mode=transform_mode,
        exclude_baseline_signals=enable_layer2,
    )
    if enable_layer2 and base_df is not None:
        layer2_events = align_baseline_events_to_df(baseline_ts_events, base_df)
    return extract_today_signal_from_loaded(
        symbol,
        base_df,
        signals_by_bar,
        enable_drift_barriers=enable_drift_barriers,
        min_price=min_entry_price,
        layer2_events=layer2_events,
    )


def notify_active_signals(symbol_tasks, output_file, precomputed_signals=None):
    today_str = datetime.date.today().isoformat()
    print(f"\n{'=' * 125}")
    print(f"  ALPACA ENSEMBLE OVERNIGHT ACTIVE SIGNALS MONITOR — System Date: {today_str}")
    print(f"{'=' * 125}")

    try:
        df_report = pd.read_csv(output_file)
    except Exception:
        df_report = pd.DataFrame()

    report_map = {}
    if not df_report.empty and "Symbol" in df_report.columns:
        for _, row in df_report.iterrows():
            report_map[str(row["Symbol"])] = row

    filtered_tasks = [t for t in symbol_tasks if t[0] in report_map]
    if not filtered_tasks:
        print(f"\n[INFO] No evaluated symbols in {output_file} to scan for signals.\n")
        print(f"{'=' * 125}\n")
        return

    if precomputed_signals is not None:
        raw_signals = [s for s in precomputed_signals if s is not None and s.get("Symbol") in report_map]
    else:
        with Pool(cpu_count()) as pool:
            results = pool.map(extract_latest_ensemble_signal_task, filtered_tasks)
        raw_signals = [r for r in results if r is not None]

    if not raw_signals:
        print(f"\n[INFO] No active signals found for today ({today_str}) across {len(filtered_tasks)} symbols.\n")
        print(f"{'=' * 125}\n")
        return

    active_signals = []
    for r in raw_signals:
        sym = r["Symbol"]
        perf = report_map.get(sym)
        if perf is None:
            continue
        hist_ret = pd.to_numeric(perf.get("Return (%)", np.nan), errors="coerce")
        if pd.isna(hist_ret) or not np.isfinite(hist_ret) or float(hist_ret) <= 0.0:
            continue
        r = dict(r)
        r["Hist Win (%)"] = pd.to_numeric(perf.get("Win Rate (%)", np.nan), errors="coerce")
        r["Hist PF"] = pd.to_numeric(perf.get("Profit Factor", np.nan), errors="coerce")
        r["Hist DD (%)"] = pd.to_numeric(perf.get("Max Drawdown (%)", np.nan), errors="coerce")
        r["Hist Ret (%)"] = float(hist_ret)
        active_signals.append(r)

    if not active_signals:
        print(f"\n[INFO] No active signals with positive Hist Ret (%) generated on {today_str}.\n")
        print(f"{'=' * 125}\n")
        return

    df_signals = pd.DataFrame(active_signals)
    base_cols = [
        "Symbol", "Timestamp", "Generator", "Filter", "Signal", "Reason", "Entry Plan",
        "Close ($)", "TP ($)", "SL ($)",
        "R/R", "Leverage", "Horizon (Bars)", "μ (%)", "σ (%)", "δ ($)",
    ]
    tstate_cols = [c for c in ("R^2", "PredRet (%)", "Weyl", "Nu", "Drift") if c in df_signals.columns]
    hist_cols = ["Hist Win (%)", "Hist PF", "Hist DD (%)", "Hist Ret (%)"]
    ordered_cols = base_cols + tstate_cols + hist_cols
    df_signals = df_signals[ordered_cols].replace([np.inf, -np.inf], np.nan).dropna()
    df_signals = df_signals[df_signals["Hist Ret (%)"] > 0.0]

    if df_signals.empty:
        print(f"\n[INFO] No valid active signals with positive Hist Ret (%) generated on {today_str}.\n")
        print(f"{'=' * 125}\n")
        return

    df_signals = df_signals.sort_values(
        by=["Hist Ret (%)", "Hist PF", "R/R"],
        ascending=[False, False, False],
    ).reset_index(drop=True)

    print(
        f"\nFound {len(df_signals)} active signal(s) with positive Hist Ret (%) on session date "
        f"{today_str} for execution at next open (t + 1):\n"
    )
    print(df_signals.to_string(index=False))
    print(f"\n{'=' * 125}\n")


notify_active_ensemble_signals = notify_active_signals


def process_ensemble_trades(
    input_dir,
    output_file,
    notify_today=False,
    transform_mode="continuous",
    drift_barriers=True,
    min_price=DEFAULT_MIN_ENTRY_PRICE,
    enable_layer2=True,
    barrier_mode=DEFAULT_BARRIER_MODE,
    vol_blend_alpha=DEFAULT_VOL_BLEND_ALPHA,
    m7_k_tp=DEFAULT_M7_K_TP,
):
    input_path = Path(input_dir)
    if not input_path.is_dir():
        raise NotADirectoryError(f"Input directory does not exist: {input_dir}")

    symbol_map = discover_symbol_files(input_path)
    if not symbol_map:
        raise FileNotFoundError(f"No ensemble CSV files found under {input_dir}")

    symbol_tasks = [
        (
            sym, entries, transform_mode, drift_barriers, float(min_price),
            bool(enable_layer2), str(barrier_mode), float(vol_blend_alpha), float(m7_k_tp),
        )
        for sym, entries in sorted(symbol_map.items(), key=lambda item: item[0])
    ]
    l2_tag = "on (baseline pre-screen + causal gate; baseline txns excluded)" if enable_layer2 else "off"
    print(
        f"Simulating Alpaca Ensemble trades (mode={transform_mode}, barriers={barrier_mode}(alpha={vol_blend_alpha:.2f},k={m7_k_tp:.2f}), layer2={l2_tag}) "
        f"across {len(symbol_tasks)} symbols ({len(GENERATOR_NAMES)} generators x {len(TRANSFORM_FILTER_NAMES)} transform filters) using {cpu_count()} CPU cores..."
    )

    with Pool(cpu_count()) as pool:
        summaries = pool.map(evaluate_symbol_task, symbol_tasks)

    valid_records = []
    today_signals = []
    for res in summaries:
        if res is None:
            continue
        today_sig = res.pop("_today_signal", None)
        if today_sig is not None:
            today_signals.append(today_sig)
        valid_records.append(res)

    if not valid_records:
        print("No valid ensemble trade data processed.")
        return

    df_results = pd.DataFrame(valid_records)
    df_results = df_results.sort_values(
        by=["Return (%)", "Max Drawdown (%)"],
        ascending=[False, True],
    ).reset_index(drop=True)
    df_results["Final Capital ($)"] = df_results["Final Capital ($)"].map(
        lambda amount: f"${amount:,.2f}"
    )

    output_path = Path(output_file)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df_results.to_csv(output_path, index=False)

    if enable_layer2:
        print(
            f"Layer 2 baseline eligibility filter: kept {len(valid_records)}/{len(symbol_tasks)} symbols "
            f"(excluded {len(symbol_tasks) - len(valid_records)})."
        )
    print(f"Saved {len(valid_records)} ensemble symbol records to {output_file}")
    print(df_results.head(20).to_string())

    if notify_today:
        notify_active_signals(
            symbol_tasks=symbol_tasks,
            output_file=output_file,
            precomputed_signals=today_signals,
        )


def parse_args():
    parser = argparse.ArgumentParser(
        description="Simulate Alpaca Ensemble Signal Trading by picking the best signal at time t across generator/filter combinations."
    )
    parser.add_argument(
        "input_dir",
        metavar="input-dir",
        help="Input directory containing <generator>/<filter>/<symbol>.csv files."
    )
    parser.add_argument(
        "output_file",
        metavar="output-file",
        help="Destination path for the resulting ensemble trading summary CSV."
    )
    parser.add_argument(
        "--notify-today",
        "--notify-tody",
        dest="notify_today",
        action="store_true",
        help="Inspect the latest session row across symbols and print active trade signals for tickers with positive Hist Ret (%%) to stdout."
    )
    parser.add_argument(
        "--transform-mode",
        choices=("continuous", "binary", "binary-strict"),
        default="continuous",
        help=(
            "Integral transform consumption mode: 'continuous' (full continuous transform state across "
            "all 10 transform filters, default), 'binary-strict' (strict R^2 > 0.95 & tail-p transform signals only), "
            "or 'binary' (legacy mode including raw baseline)."
        ),
    )
    parser.add_argument(
        "--no-drift-barriers",
        action="store_true",
        help="Disable GBM expected-return drift shift exp(clip(mu * W, -0.20, +0.20)) on TP/SL barriers.",
    )
    parser.add_argument(
        "--min-price",
        type=float,
        default=DEFAULT_MIN_ENTRY_PRICE,
        help="Minimum causal decision close price in USD to enter a trade (default: 10.0; pass 0 to disable).",
    )
    parser.add_argument(
        "--no-layer2",
        action="store_true",
        help="Disable Layer 2 baseline eligibility pre-screen and causal walk-forward gating.",
    )
    parser.add_argument(
        "--barrier-mode",
        choices=("m7", "legacy"),
        default=DEFAULT_BARRIER_MODE,
        help="Barrier model: 'm7' (default, B4 parametric S*sigma*sqrt(W) + regime expected return + exp(mu*W)) or 'legacy'.",
    )
    parser.add_argument(
        "--vol-blend-alpha",
        type=float,
        default=DEFAULT_VOL_BLEND_ALPHA,
        help="M7 volatility blend weight on S*sigma*sqrt(W) vs swing distance (default: 1.0 = B4; 0.5 = B1).",
    )
    parser.add_argument(
        "--m7-k-tp",
        type=float,
        default=DEFAULT_M7_K_TP,
        help="M7 volatility excursion multiple added to expected move for TP (default: 1.0).",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    process_ensemble_trades(
        input_dir=args.input_dir,
        output_file=args.output_file,
        notify_today=args.notify_today,
        transform_mode=args.transform_mode,
        drift_barriers=not args.no_drift_barriers,
        min_price=args.min_price,
        enable_layer2=not args.no_layer2,
        barrier_mode=args.barrier_mode,
        vol_blend_alpha=args.vol_blend_alpha,
        m7_k_tp=args.m7_k_tp,
    )
