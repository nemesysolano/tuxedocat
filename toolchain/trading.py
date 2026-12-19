import argparse
from bisect import bisect_right
import datetime
import math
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
# FIXED TRADING & BROKERAGE FEE CONSTANTS (from alpaca-trade.py & trading-guide.md)
# ==============================================================================

INITIAL_CAPITAL = 15000.0
RISK_PCT = 0.01                       # Base 1.0% account risk per trade at sl_cushioned
MAX_POSITION_PCT = 0.25               # Maximum 25% portfolio buying power per position
MAX_LEVERAGE = 4.0                    # Max margin leverage cap
MIN_RECORDS = 500                     # Minimum history length in CSV
SLIPPAGE_BPS = 5.0                    # 5.0 bps (0.05%) execution slippage per leg
SEC_FEE_RATE = 0.0000206              # SEC fee on sell side
FINRA_TAF_RATE = 0.0                  # FINRA TAF rate (equities capped at $8.30)
FINRA_CAT_RATE = 0.000003             # FINRA CAT rate per executed share
ALPACA_MIN_MARGINABLE_PRICE = 5.0     # Under $5.00 leverage capped at 1x
DEFAULT_MIN_ENTRY_PRICE = 10.0        # Causal minimum decision close price ($) to filter penny/micro-cap drag
SPLIT_DISCONTINUITY_MAX_RATIO = 4.0   # > 300% jump/drop split filter (single-bar trade-path guard)
SPLIT_WINDOW_MAX_RATIO = 1.85         # >= 1.85x bar-to-bar jump/drop in trailing 60-bar window (catches >=2:1 splits & spin-offs; matches C++ Generator)
MIN_RR_RATIO = 0.65                   # Sec 3 Rule 3: Minimum effective reward-to-risk ratio
MIN_TP_PCT = 0.04                     # Sec 3 Rule 3: >= 4.0% TP target floor at signal bar
MIN_OPEN_TP_PCT = 0.03                # Sec 3 Rule 3: Minimum remaining TP% after overnight open gap
OPEN_RISK_WIDEN_TOLERANCE = 1.25      # Sec 3 Rule 4: Recalculate share cap if large gap widens SL distance > 25%

# ==============================================================================
# TRADING-GUIDE.MD KINEMATIC, REVERSAL & WALK-FORWARD ADAPTATION CONSTANTS
# ==============================================================================

KINEMATIC_FILTER_BARS = 60                  # Trailing window matching C++ stats::weighted_kinematics
REVERSAL_MAX_TURNAROUND_RATIO = 0.85        # Sec 5 Stage 1: Inflection Gate (tau_bars / window_size <= 0.85)
REVERSAL_MAX_OVERSHOOT_SL_RATIO = 0.50      # Sec 5 Stage 2: Overshoot cap C = min(v^2/(2|a|), 0.50 * base_sl_dist)
REVERSAL_SL_CUSHION_FRAC = 0.50             # Sec 5 Stage 2: Default sl_cushioned = sl_raw - d * (0.50 * C)
REVERSAL_PULLBACK_TRANCHE_WEIGHT = 0.15     # Sec 5 Stage 3: Default 85% Market-on-Open + 15% Limit @ pullback_limit
REVERSAL_PULLBACK_LIMIT_FRAC = 0.35         # Sec 5 Stage 3: pullback_limit = close - d * (0.35 * C)
REVERSAL_PULLBACK_MAX_TTL = 2               # Sec 5 Stage 3: Limit order TTL = min(ceil(tau_bars), 2) bars

# Sec 5 Probe Profile Thresholds (Causal Walk-Forward whipsaw_pct & win_mae_pct)
PROFILE_MIN_SAMPLES = 5                     # Minimum resolved SL or winning trades before adapting profile
STOP_HUNTER_WHIPSAW_PCT = 25.0              # Chronic stop-hunter threshold (whipsaw_pct >= 25%)
DEEP_PROBER_WIN_MAE_PCT = 75.0              # Extreme deep-probing winner threshold (75th-pct win_mae >= 75%)
CLEAN_INFLECTOR_WHIPSAW_PCT = 15.0          # Clean inflector upper whipsaw bound (< 15%)
CLEAN_INFLECTOR_WIN_MAE_PCT = 40.0          # Clean inflector upper winner MAE bound (< 40%)
STOP_HUNTER_SL_CUSHION_FRAC = 0.55          # Expanded stop cushion for chronic stop-hunters / deep probers
STOP_HUNTER_PULLBACK_WEIGHT = 0.18          # 82% Market-on-Open + 18% Limit @ pullback_limit on stop-hunters

# Sec 5 Mid-Probe Delayed Entry Constants (1-2 bars post-signal inside probe zone)
MID_PROBE_MIN_RR_RATIO = 1.25               # Require superior R/R (>= 1.25) when entering mid-probe

# Sec 2 Walk-Forward Conviction Scoring & Sizing Constants (Evaluations & Profit Factor)
STREAM_CONVICTION_MIN_TRADES = 3            # Minimum resolved trades per (generator, filter) stream
HIGH_CONVICTION_MIN_EVALS = 12              # Sec 2: Evaluations >= 12 for high-conviction sizing
PROVEN_CONVICTION_MIN_EVALS = 8             # Minimum resolved trades for moderate conviction boost
HIGH_CONVICTION_PF = 1.50                   # Sec 2: Profit Factor >= 1.50 high-conviction threshold
PROVEN_CONVICTION_PF = 1.25                 # Sec 2: Profit Factor >= 1.25 proven-edge threshold
HIGH_CONVICTION_RISK_MULT = 1.20            # Risk multiplier on high-conviction symbols (PF >= 1.50, N >= 12)
PROVEN_CONVICTION_RISK_MULT = 1.10          # Risk multiplier on proven-edge symbols (PF >= 1.25, N >= 8)

# Continuous Integral-Transform State & Expected-Return Barrier Constants
CONTINUOUS_MIN_R2 = 0.50                    # Minimum QR coherence R^2 to accept a continuous transform candidate
CONTINUOUS_MAX_COEFF_DRIFT = 6.0            # Abort candidate during extreme structural break (||d_alpha|| / ||alpha||)
CONTINUOUS_MIN_PRED_Z = -0.50               # Veto trade when forward Fourier synthesis strongly opposes direction (< -0.5 sigma)
CONTINUOUS_TAIL_RISK_SL_SCALE = 0.25        # Extra SL cushion fraction scaled by Gaussian-vs-Hyperbolic tail contrast
CONTINUOUS_HIGH_FREQ_NU = 1.60              # Spectral centroid threshold for high-frequency choppy microstructure
CONTINUOUS_LOW_FREQ_NU = 1.00               # Spectral centroid threshold for smooth macro trend regime
DRIFT_BARRIER_MAX_LOG = 0.20                # Max +/-20% GBM expected-return log-shift exp(clip(mu * W, -0.20, 0.20))
DEFAULT_BARRIER_MODE = "m7"                 # Barrier model: 'm7' (B4 parametric M7 + exp(mu*W)) or 'legacy'
DEFAULT_VOL_BLEND_ALPHA = 1.0               # Blend weight on S*sigma*sqrt(W) vs swing distance (1.0=B4, 0.5=B1)
DEFAULT_M7_K_TP = 1.0                       # Volatility excursion multiple added to expected move in M7
DEFAULT_M7_MIN_RR = 1.5                     # Minimum pre-drift TP/SL floor in M7

# Layer 2 — Causal Walk-Forward Eligibility Constants (PortfolioContruction.md Sec 3)
LAYER2_DECAY_GAMMA = 0.90                   # Exponential recency decay per resolved trade (half-life ~6.6 trades)
LAYER2_BAYES_PRIOR_N0 = 5.0                 # Empirical Bayes shrinkage prior pseudo-count N_0
LAYER2_BAYES_PRIOR_MU0 = 0.0                # Conservative prior mean expectancy (0.0 R)
LAYER2_MIN_RESOLVED = 4                     # Minimum resolved trades for Active Eligible tier
LAYER2_MIN_PF = 1.10                        # Minimum exponentially decayed Profit Factor
LAYER2_HIGH_CONV_PF = 1.50                  # Decayed Profit Factor threshold for High-Conviction 1.25x sizing
LAYER2_MAX_WHIPSAW_PCT = 25.0               # Maximum allowed SL whipsaw rate (< 25% excludes STOP-HUNTERs)
LAYER2_COLD_START_RISK = 0.50               # Cold-Start (N < 4) risk multiplier (requires Formulation C PDE confirm)
LAYER2_HIGH_CONV_RISK = 1.25                # High-Conviction risk multiplier (PF >= 1.50, N >= 4)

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
    """Strictly causal trailing daily log-return std dev (exact counterpart of C++ log_return_moments->sigma)."""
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
    max_ratio: float = SPLIT_DISCONTINUITY_MAX_RATIO,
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
    """Vectorized O(n) exact counterpart of C++ Generator::has_window_split_discontinuity."""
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
    max_leverage: float = MAX_LEVERAGE,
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
    round_to_cent: bool = True,
) -> dict:
    qty = abs(float(shares))
    if qty <= 0.0 or entry_price <= 0.0 or exit_price <= 0.0:
        return {
            "commission": 0.0, "sec_fee": 0.0, "taf_fee": 0.0, "cat_fee": 0.0,
            "slippage_cost": 0.0, "total_cost": 0.0, "per_share_cost": 0.0,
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
        "slippage_cost": slippage_cost, "total_cost": total_cost, "per_share_cost": total_cost / qty,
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
      - 'legacy': Long TP = x_max, raw SL = x_min; Short TP = x_min, raw SL = x_max.
      - 'm7':     Regime-aware expected return + blended volatility scale
                  V_alpha = (1 - alpha) * swing_dist + alpha * (last_close * sigma * sqrt(W)),
                  SL = last_close - d * V_alpha, TP anchored to expected move + m7_k_tp * V_alpha.
    When apply_drift_shift is True and window_size > 0, shifts both barriers by the
    bounded GBM expected-return factor exp(clip(mu * W, -0.20, +0.20)).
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
    stream_conviction_mult: float = 1.0,
    transform_state_mult: float = 1.0,
) -> float:
    """
    Score a candidate signal at time t across all (generator, filter) models, incorporating
    walk-forward (generator, filter) Profit Factor conviction and continuous transform state.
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
    if 0.0 < r_sq_clean <= 1.0:
        r2_term = 0.5 + r_sq_clean
    elif np.isfinite(sigma) and sigma > 0.0:
        denom = sigma * sigma + r_sq_clean
        r2_term = 1.0 + (r_sq_clean / denom) if denom > 0.0 else 1.0
    else:
        r2_term = 1.0

    selectivity_term = 1.0 + 0.05 * max(0.0, min(1.0, float(selectivity)))

    return float(
        (0.5 + 0.5 * consensus_ratio)
        * (0.5 + 0.5 * filter_agreement_ratio)
        * rr_ratio
        * drift_term
        * vol_ratio
        * r2_term
        * selectivity_term
        * stream_conviction_mult
        * transform_state_mult
    )


def resolve_probe_profile(
    hist_sl_total: int,
    hist_sl_whipsaw: int,
    hist_win_maes: list,
    enable_adaptive_profiles: bool = True,
) -> dict:
    """
    Determine the causal ticker probe profile at bar t from strictly resolved past trades
    (trading-guide.md Section 5: 'Reading Ticker Probe Profiles (whipsaw_pct & win_mae_pct)'):
      - Chronic stop-hunter / Deep prober (whipsaw_pct >= 25% or win_mae_pct >= 60%):
          expand SL cushion to 0.55*C and stage 20% in the resting pullback limit order.
      - Clean inflector (whipsaw_pct < 15% and win_mae_pct < 35%):
          keep full 0.50*C SL cushion, enter 100% Market-on-Open (avoid adverse limit selection).
      - Standard baseline otherwise:
          0.50*C SL cushion and 85% Market-on-Open + 15% Pullback Limit.
    """
    whipsaw_pct = (hist_sl_whipsaw / hist_sl_total * 100.0) if hist_sl_total > 0 else np.nan
    win_mae_pct = float(np.percentile(hist_win_maes, 75)) * 100.0 if hist_win_maes else np.nan

    profile_name = "STANDARD"
    beta_sl = REVERSAL_SL_CUSHION_FRAC
    w_pb = REVERSAL_PULLBACK_TRANCHE_WEIGHT

    if enable_adaptive_profiles and (hist_sl_total >= PROFILE_MIN_SAMPLES or len(hist_win_maes) >= PROFILE_MIN_SAMPLES):
        eff_whip = whipsaw_pct if hist_sl_total >= PROFILE_MIN_SAMPLES else 20.0
        eff_mae = win_mae_pct if len(hist_win_maes) >= PROFILE_MIN_SAMPLES else 45.0

        if eff_whip >= STOP_HUNTER_WHIPSAW_PCT or eff_mae >= DEEP_PROBER_WIN_MAE_PCT:
            profile_name = "STOP-HUNTER"
            beta_sl = STOP_HUNTER_SL_CUSHION_FRAC
            w_pb = STOP_HUNTER_PULLBACK_WEIGHT
        elif eff_whip < CLEAN_INFLECTOR_WHIPSAW_PCT and eff_mae < CLEAN_INFLECTOR_WIN_MAE_PCT:
            profile_name = "CLEAN-INFLECT"
            beta_sl = REVERSAL_SL_CUSHION_FRAC
            w_pb = 0.0

    return {
        "profile": profile_name,
        "beta_sl": beta_sl,
        "kappa_max": REVERSAL_MAX_OVERSHOOT_SL_RATIO,
        "w_pb": w_pb,
        "eta_lim": REVERSAL_PULLBACK_LIMIT_FRAC,
        "whipsaw_pct": round(whipsaw_pct, 1) if np.isfinite(whipsaw_pct) else 0.0,
        "win_mae_pct": round(win_mae_pct, 1) if np.isfinite(win_mae_pct) else 0.0,
    }


def compute_conviction_risk_multiplier(
    hist_evals: int,
    hist_gp: float,
    hist_gl: float,
    enable_conviction_sizing: bool = True,
) -> float:
    """
    Causal walk-forward position sizing multiplier based on resolved Evaluations and Profit Factor
    (trading-guide.md Section 2: Evaluations >= 12 & Profit Factor >= 1.25 / >= 1.50).
    """
    if not enable_conviction_sizing or hist_evals < PROVEN_CONVICTION_MIN_EVALS:
        return 1.0
    net_hist = hist_gp - hist_gl
    if net_hist <= 0.0:
        return 1.0
    shrunk_pf = (hist_gp + 25.0) / (hist_gl + 25.0)
    if hist_evals >= HIGH_CONVICTION_MIN_EVALS and shrunk_pf >= HIGH_CONVICTION_PF:
        return HIGH_CONVICTION_RISK_MULT
    if shrunk_pf >= PROVEN_CONVICTION_PF:
        return PROVEN_CONVICTION_RISK_MULT
    return 1.0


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

    transform_mode:
      - 'continuous': takes raw generator candidates from 'baseline' and enriches each with
                      the full continuous transform state (p, r_squared, predicted_return,
                      weyl_bias, spectral_centroid, coeff_drift, plus Gaussian-vs-Hyperbolic
                      tail-risk contrast) from all 10 integral-transform filters.
      - 'binary':     legacy multi-stream binary mode (all filters including baseline where signal in {1, -1}).
      - 'binary-strict': strict transform-only binary mask (excludes baseline; only transform filters
                         whose R^2 > 0.95 & tail-p gate passed).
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

        # 1. Load base OHLC and raw generator signals from each generator's baseline CSV
        gen_base_cands = {}  # (gen_name, t_idx) -> base candidate dict
        for gen_name, fil_map in by_gen.items():
            base_csv = fil_map.get(PLAY_BASELINE_FILTER)
            if base_csv is None:
                continue
            try:
                df = pd.read_csv(base_csv)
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
                        continue  # still in warmup or unsolvable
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
        weyl_running = {}  # (gen_name, fil_name) -> [sum, count]
        for (gen_name, t_idx) in sorted(gen_base_cands.keys(), key=lambda k: (k[1], k[0])):
            base_cand = gen_base_cands[(gen_name, t_idx)]
            f_map = transform_states.get((gen_name, t_idx))
            if not f_map:
                continue

            # Gaussian vs. Hyperbolic tail-risk contrast across matched pairs
            r2_diffs = []
            p_diffs = []
            for g_fil, h_fil in TRANSFORM_FAMILY_PAIRS:
                if g_fil in f_map and h_fil in f_map:
                    r2_diffs.append(f_map[h_fil]["r2_pos"] - f_map[g_fil]["r2_pos"])
                    p_diffs.append(abs(f_map[h_fil]["p"] - f_map[g_fil]["p"]))
            delta_r2_tail = float(np.mean(r2_diffs)) if r2_diffs else 0.0
            delta_p_tail = float(np.mean(p_diffs)) if p_diffs else 0.0
            tail_risk_index = max(0.0, delta_r2_tail) + 0.5 * delta_p_tail

            # Coherence-weighted cross-filter predicted return consensus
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

    # Binary modes ('binary' or 'binary-strict')
    for gen_name, fil_name, csv_path in symbol_entries:
        if (transform_mode == "binary-strict" or exclude_baseline_signals) and fil_name == PLAY_BASELINE_FILTER:
            # Still load base_df if not initialized yet, then skip adding baseline signals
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
            base_df = (
                df[["timestamp", "open", "high", "low", "close"]].copy()
                if "open" in df.columns
                else df[["timestamp", "close"]].copy()
            )
            ts_list = base_df["timestamp"].astype(str).tolist()
            ts_to_idx = {ts: idx for idx, ts in enumerate(ts_list)}
            vel_arr = compute_weighted_velocity_series(base_df["close"].astype(float).values)

        sig_mask = df["signal"].isin([1, -1, 1.0, -1.0])
        if not sig_mask.any():
            continue

        active_rows = df[sig_mask]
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
    probe_profile: dict = None,
    stream_stats: dict = None,
    risk_mult: float = 1.0,
    enable_drift_barriers: bool = True,
    barrier_mode: str = "legacy",
    vol_blend_alpha: float = DEFAULT_VOL_BLEND_ALPHA,
    m7_k_tp: float = DEFAULT_M7_K_TP,
):
    """
    Evaluate all candidate signals at bar t under the trading-guide.md playbook:
      - CONTINUATION: 100% Market-on-Open, raw x_min/x_max barriers.
      - REVERSAL: Stage 1 Inflection Gate (tau* / W <= 0.85), Stage 2 Cushioned SL,
        Stage 3 Two-Tranche Staged Entry modulated by causal ticker probe profile.
      - Stream Conviction: weight score by causal (generator, filter) shrunk Profit Factor.
    Returns: (best_candidate_dict, skipped_invalid_count, best_unentered_reversal_dict)
    """
    if not candidates:
        return None, 0, None

    if probe_profile is None:
        probe_profile = resolve_probe_profile(0, 0, [], False)

    beta_sl = probe_profile["beta_sl"]
    kappa_max = probe_profile["kappa_max"]
    w_pb_cfg = probe_profile["w_pb"]
    eta_lim = probe_profile["eta_lim"]

    dir_counts = Counter(c["direction"] for c in candidates)
    total_cands = len(candidates)
    gen_filter_counts = Counter(c["generator"] for c in candidates)
    max_filters = max(len(FILTER_NAMES), 1)
    max_models = max(len(GENERATOR_NAMES) * len(FILTER_NAMES), total_cands, 1)

    best_cand = None
    best_score = -1.0
    best_unentered_rev = None
    best_unentered_rr = -1.0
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
            overshoot_c = min(raw_overshoot, kappa_max * base_sl_dist)

        # Continuous integral-transform state gating & regime adaptation
        has_tstate = bool(cand.get("has_transform_state", False))
        beta_sl_eff = beta_sl
        w_pb_eff = w_pb_cfg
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

            # Build continuous transform-state refinement on top of strict coherence + tail confirmation
            if not binary_passed:
                skipped += 1
                continue
            if r_sq < CONTINUOUS_MIN_R2 or coeff_drift > CONTINUOUS_MAX_COEFF_DRIFT:
                skipped += 1
                continue

            # Veto trades where the coherent forward Fourier synthesis strongly opposes trade direction
            eff_pred_ret = 0.5 * pred_ret + 0.5 * ens_pred_ret
            z_pred = (direction * eff_pred_ret) / max(phys_sigma, 1e-4) if np.isfinite(phys_sigma) else 0.0
            if z_pred < CONTINUOUS_MIN_PRED_Z:
                skipped += 1
                continue

            # Expand REVERSAL stop cushion under fat-tail dominance (Hyperbolic > Gaussian) or choppy high-freq spectrum
            if reason == "REVERSAL":
                beta_sl_eff = beta_sl + min(0.15, CONTINUOUS_TAIL_RISK_SL_SCALE * tail_risk_idx)
                if spec_centroid > CONTINUOUS_HIGH_FREQ_NU:
                    beta_sl_eff = min(0.75, beta_sl_eff + 0.05)

            # Structural stability & gentle tail-risk leverage/risk throttling
            stability_mult = 1.0 / (1.0 + 0.15 * min(coeff_drift, 10.0))
            tail_throttle = max(0.85, 1.0 - 0.20 * tail_risk_idx)

            # Full continuous transform-state scoring multiplier (centered Weyl, forward return, tail p, consensus)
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
        pb_limit_price = last_close - direction * (eta_lim * overshoot_c)
        use_staged_pb = (
            reason == "REVERSAL"
            and w_pb_eff > 0.0
            and eta_lim > 0.0
            and overshoot_c > 0.0
            and tau_star >= 1.0
        )
        if use_staged_pb and (
            not np.isfinite(pb_limit_price)
            or pb_limit_price <= 0.0
            or (direction == 1 and pb_limit_price <= sl_price)
            or (direction == -1 and pb_limit_price >= sl_price)
        ):
            use_staged_pb = False

        # Track multi-bar REVERSAL setup in case it only becomes actionable after a 1-2 bar pullback probe
        if (
            reason == "REVERSAL"
            and overshoot_c > 0.0
            and tau_star >= 1.0
            and np.isfinite(pb_limit_price)
            and pb_limit_price > 0.0
            and ((direction == 1 and pb_limit_price > sl_price) or (direction == -1 and pb_limit_price < sl_price))
        ):
            pb_rr = abs(tp_price - pb_limit_price) / max(abs(pb_limit_price - sl_price), 1e-9)
            if pb_rr > best_unentered_rr:
                best_unentered_rr = pb_rr
                best_unentered_rev = {
                    **cand,
                    "tp_price": tp_price,
                    "sl_price": sl_price,
                    "sl_raw": sl_raw,
                    "pb_limit_price": pb_limit_price,
                    "tau_star": tau_star,
                    "pb_ttl": min(int(math.ceil(tau_star)), REVERSAL_PULLBACK_MAX_TTL),
                }

        eff_entry_ref = (
            (1.0 - w_pb_eff) * last_close + w_pb_eff * pb_limit_price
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

        eff_risk_mult = risk_mult * (tail_throttle if has_tstate else 1.0)
        risk_budget = capital * (RISK_PCT * eff_risk_mult) * leverage
        desired_shares = risk_budget / sl_distance
        max_shares_by_capital = (capital * MAX_POSITION_PCT * leverage) / eff_entry_ref
        shares = float(math.floor(min(desired_shares, max_shares_by_capital)))
        if shares < 1.0:
            skipped += 1
            continue

        unit_fee_info = compute_alpaca_fees_and_costs(
            shares=1.0, entry_price=eff_entry_ref, exit_price=tp_price, direction=direction
        )
        pos_fee_info = compute_alpaca_fees_and_costs(
            shares=shares, entry_price=eff_entry_ref, exit_price=tp_price, direction=direction
        )
        required_min_delta = max(unit_fee_info["per_share_cost"], pos_fee_info["per_share_cost"])
        if delta < required_min_delta:
            skipped += 1
            continue

        consensus_ratio = dir_counts[direction] / max_models
        filter_agreement_ratio = gen_filter_counts[cand["generator"]] / max_filters

        stream_mult = 1.0
        if stream_stats is not None:
            st = stream_stats.get((cand["generator"], cand["filter"]))
            if st is not None and st[0] >= STREAM_CONVICTION_MIN_TRADES:
                shrunk_stream_pf = (st[1] + 50.0) / (st[2] + 50.0)
                stream_mult = max(0.75, min(1.35, math.sqrt(shrunk_stream_pf)))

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
            stream_conviction_mult=stream_mult,
            transform_state_mult=transform_state_mult,
        )

        if score > best_score:
            best_score = score
            pb_ttl = min(int(math.ceil(tau_star)), REVERSAL_PULLBACK_MAX_TTL) if use_staged_pb else 0
            best_cand = {
                **cand,
                "tp_price": tp_price,
                "sl_price": sl_price,
                "sl_raw": sl_raw,
                "eff_entry_ref": eff_entry_ref,
                "leverage": leverage,
                "shares": shares,
                "score": score,
                "tau_star": tau_star,
                "use_staged_pb": use_staged_pb,
                "pb_limit_price": pb_limit_price if use_staged_pb else last_close,
                "pb_ttl": pb_ttl,
                "w_pb": w_pb_eff if use_staged_pb else 0.0,
                "profile": probe_profile["profile"],
            }

    return best_cand, skipped, best_unentered_rev


def evaluate_mid_probe_candidate(
    pending_probes: list,
    bar_idx: int,
    decision_price: float,
    capital: float,
    risk_mult: float = 1.0,
):
    """
    trading-guide.md Section 5 Table Row 4 ('Signal fired 1-2 bars ago & close is already near pullback_limit'):
    If an unentered REVERSAL setup from 1-2 bars ago has pulled back into (sl_cushioned, pullback_limit] (LONG)
    or [pullback_limit, sl_cushioned) (SHORT) with superior R/R >= 1.25 and TP >= 4.0%, enter 100% at next open.
    """
    active_probes = [p for p in pending_probes if p["sig_bar"] < bar_idx <= p["max_probe_bar"]]
    for probe in active_probes:
        direction = probe["direction"]
        sl_price = probe["sl_price"]
        tp_price = probe["tp_price"]
        pb_limit = probe["pb_limit_price"]

        in_probe_zone = (
            (sl_price < decision_price <= pb_limit)
            if direction == 1
            else (pb_limit <= decision_price < sl_price)
        )
        if not in_probe_zone:
            continue

        tp_dist = direction * (tp_price - decision_price)
        sl_dist = direction * (decision_price - sl_price)
        rem_window = max(1, int(probe["window_size"]) - (bar_idx - int(probe["sig_bar"])))
        if (
            sl_dist <= 0.0
            or tp_dist <= 0.0
            or (tp_dist / sl_dist) < MID_PROBE_MIN_RR_RATIO
            or (tp_dist / decision_price) < MIN_TP_PCT
        ):
            continue

        x_min_eff = min(probe["x_min"], sl_price) if direction == 1 else probe["x_min"]
        x_max_eff = max(probe["x_max"], sl_price) if direction == -1 else probe["x_max"]
        leverage = compute_optimal_leverage(
            direction=direction,
            entry_price=decision_price,
            sl_price=sl_price,
            tp_price=tp_price,
            x_min=x_min_eff,
            x_max=x_max_eff,
            delta=probe["delta"],
            mu=probe["mu"],
            sigma=probe["sigma"],
            r_sq=probe["r_sq"],
            max_leverage=MAX_LEVERAGE,
        )

        risk_budget = capital * (RISK_PCT * risk_mult) * leverage
        shares = float(math.floor(min(risk_budget / sl_dist, (capital * MAX_POSITION_PCT * leverage) / decision_price)))
        if shares < 1.0:
            continue

        unit_fee = compute_alpaca_fees_and_costs(1.0, decision_price, tp_price, direction)
        pos_fee = compute_alpaca_fees_and_costs(shares, decision_price, tp_price, direction)
        if probe["delta"] < max(unit_fee["per_share_cost"], pos_fee["per_share_cost"]):
            continue

        cand = {
            **probe,
            "window_size": rem_window,
            "eff_entry_ref": decision_price,
            "leverage": leverage,
            "shares": shares,
            "use_staged_pb": False,
            "pb_limit_price": decision_price,
            "pb_ttl": 0,
            "w_pb": 0.0,
            "is_mid_probe": True,
        }
        return cand, []

    return None, active_probes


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

        best_cand, _, _ = select_best_candidate_at_bar(
            signals_by_bar[t],
            decision_price,
            capital,
            enable_drift_barriers=enable_drift_barriers,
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

        # Open-Inside-Channel & Gap-Past-Stop guard (Sec 3 Rules 1-2)
        if direction * (tp_price - entry_price) <= 0.0 or direction * (entry_price - sl_price) <= 0.0:
            continue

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


def format_today_signal_record(
    symbol: str,
    timestamp: str,
    last_close: float,
    best_cand: dict,
    probe_profile: dict,
) -> dict:
    direction = best_cand["direction"]
    reason = best_cand.get("reason", "CONTINUATION")
    tp_price = best_cand["tp_price"]
    sl_price = best_cand["sl_price"]
    use_pb = bool(best_cand.get("use_staged_pb", False))
    w_pb = float(best_cand.get("w_pb", 0.0))
    pb_lim = float(best_cand.get("pb_limit_price", last_close))
    eff_ref = float(best_cand.get("eff_entry_ref", last_close))
    sl_dist = abs(eff_ref - sl_price)
    tp_dist = abs(tp_price - eff_ref)
    rr_ratio = round(tp_dist / sl_dist, 2) if sl_dist > 0.0 else 0.0

    if best_cand.get("is_mid_probe", False):
        entry_plan = "100% MKT (MID-PROBE)"
    elif use_pb and w_pb > 0.0:
        core_pct = int(round((1.0 - w_pb) * 100))
        pb_pct = int(round(w_pb * 100))
        entry_plan = f"{core_pct}% MKT + {pb_pct}% LMT@{pb_lim:.2f} (TTL={best_cand.get('pb_ttl', 1)}d)"
    else:
        entry_plan = "100% MKT"

    rec = {
        "Symbol": symbol,
        "Timestamp": timestamp,
        "Generator": best_cand["generator"],
        "Filter": best_cand["filter"],
        "Signal": "BUY (LONG)" if direction == 1 else "SELL (SHORT)",
        "Reason": reason,
        "Profile": probe_profile["profile"],
        "Entry Plan": entry_plan,
        "Close ($)": round(last_close, 4),
        "Pullback ($)": round(pb_lim, 4),
        "TP ($)": round(tp_price, 4),
        "SL ($)": round(sl_price, 4),
        "R/R": rr_ratio,
        "Leverage": f"{best_cand['leverage']}x",
        "Tau (Bars)": round(float(best_cand.get("tau_star", 0.0)), 2),
        "Horizon (Bars)": best_cand["window_size"],
        "Whipsaw (%)": probe_profile["whipsaw_pct"],
        "Win MAE (%)": probe_profile["win_mae_pct"],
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


def extract_today_signal_from_loaded(
    symbol: str,
    base_df: pd.DataFrame,
    signals_by_bar: dict,
    probe_profile: dict = None,
    stream_stats: dict = None,
    risk_mult: float = 1.0,
    pending_mid_probes: list = None,
    enable_mid_probe: bool = True,
    enable_drift_barriers: bool = True,
    min_price: float = DEFAULT_MIN_ENTRY_PRICE,
    layer2_events: list = None,
    barrier_mode: str = DEFAULT_BARRIER_MODE,
    vol_blend_alpha: float = DEFAULT_VOL_BLEND_ALPHA,
    m7_k_tp: float = DEFAULT_M7_K_TP,
):
    if base_df is None or base_df.empty or not signals_by_bar:
        return None

    if probe_profile is None:
        probe_profile = resolve_probe_profile(0, 0, [], False)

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

    matching_rows = list(base_df.index[is_today])
    if not matching_rows:
        return None

    t = matching_rows[-1]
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

    eff_risk_mult = risk_mult
    require_pde = False
    if layer2_events is not None:
        l2_state = compute_layer2_state(layer2_events, up_to_bar=t)
        if not l2_state["eligible"]:
            return None
        require_pde = l2_state["require_pde"]
        l2_rm = l2_state["risk_mult"]
        eff_risk_mult = (risk_mult * l2_rm) if l2_rm < 1.0 else max(risk_mult, l2_rm)

    best_cand = None
    if t in signals_by_bar:
        cands_t = signals_by_bar[t]
        if require_pde:
            cands_t = [c for c in cands_t if c["filter"] in PDE_CONFIRM_FILTERS]
        if cands_t:
            best_cand, _, _ = select_best_candidate_at_bar(
                cands_t,
                last_close,
                INITIAL_CAPITAL,
                probe_profile=probe_profile,
                stream_stats=stream_stats,
                risk_mult=eff_risk_mult,
                enable_drift_barriers=enable_drift_barriers,
                barrier_mode=barrier_mode,
                vol_blend_alpha=vol_blend_alpha,
                m7_k_tp=m7_k_tp,
            )
    elif enable_mid_probe and pending_mid_probes:
        probes_t = (
            [p for p in pending_mid_probes if p.get("filter") in PDE_CONFIRM_FILTERS]
            if require_pde
            else pending_mid_probes
        )
        if probes_t:
            best_cand, _ = evaluate_mid_probe_candidate(
                probes_t, t, last_close, INITIAL_CAPITAL, risk_mult=eff_risk_mult
            )

    if best_cand is None:
        return None

    return format_today_signal_record(symbol, timestamp, last_close, best_cand, probe_profile)


def evaluate_symbol_task(task_tuple):
    if len(task_tuple) == 3:
        symbol, symbol_entries, sim_opts = task_tuple
    else:
        symbol, symbol_entries = task_tuple
        sim_opts = {}

    enable_adaptive_profiles = sim_opts.get("adaptive_profiles", True)
    enable_conviction_sizing = sim_opts.get("conviction_sizing", True)
    enable_mid_probe = sim_opts.get("mid_probe", True)
    enable_open_rr_guard = sim_opts.get("open_rr_guard", False)
    enable_drift_barriers = sim_opts.get("drift_barriers", True)
    min_entry_price = float(sim_opts.get("min_price", DEFAULT_MIN_ENTRY_PRICE))
    transform_mode = sim_opts.get("transform_mode", "continuous")
    enable_layer2 = sim_opts.get("enable_layer2", True)
    barrier_mode = sim_opts.get("barrier_mode", DEFAULT_BARRIER_MODE)
    vol_blend_alpha = float(sim_opts.get("vol_blend_alpha", DEFAULT_VOL_BLEND_ALPHA))
    m7_k_tp = float(sim_opts.get("m7_k_tp", DEFAULT_M7_K_TP))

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
    gap_aborts = 0
    tp_hits = 0
    sl_hits = 0
    timeout_exits = 0
    winning_trades = 0
    long_wins = 0
    short_wins = 0
    cont_trades = 0
    rev_trades = 0
    pb_fills = 0
    mid_probe_entries = 0

    gross_profit = 0.0
    gross_loss = 0.0
    total_fees_paid = 0.0
    holding_bars_list = []
    leverages_used = []
    generator_selections = Counter()
    filter_selections = Counter()

    # Strictly causal walk-forward state (only resolved events with resolve_idx <= t are visible at bar t)
    resolved_events = []
    ptr_ev = 0
    hist_evals = 0
    hist_gp = 0.0
    hist_gl = 0.0
    hist_sl_total = 0
    hist_sl_whipsaw = 0
    hist_win_maes = []
    stream_stats = {}
    pending_mid_probes = []

    active_until_idx = -1
    all_signal_bars = set(signals_by_bar.keys())

    t = 0
    while t < n - 1:
        if capital <= 0.0:
            break

        # Advance causal history strictly completed at or before bar t
        if resolved_events:
            resolved_events.sort(key=lambda item: item[0])
            while ptr_ev < len(resolved_events) and resolved_events[ptr_ev][0] <= t:
                _, ev_kind, ev_val, g_nm, f_nm, npnl = resolved_events[ptr_ev]
                if ev_kind == "TRADE":
                    hist_evals += 1
                    if npnl > 0.0:
                        hist_gp += npnl
                    else:
                        hist_gl += abs(npnl)
                    st = stream_stats.setdefault((g_nm, f_nm), [0, 0.0, 0.0])
                    st[0] += 1
                    if npnl > 0.0:
                        st[1] += npnl
                    else:
                        st[2] += abs(npnl)
                elif ev_kind == "WIN_MAE":
                    hist_win_maes.append(ev_val)
                elif ev_kind == "SL":
                    hist_sl_total += 1
                    if ev_val > 0.5:
                        hist_sl_whipsaw += 1
                ptr_ev += 1

        if t <= active_until_idx:
            # If a multi-bar REVERSAL fires right as an active trade is closing (within 2 bars),
            # record it so evaluate_mid_probe_candidate can enter if price probes pullback_limit once flat.
            if enable_mid_probe and t in all_signal_bars and (active_until_idx - t) < REVERSAL_PULLBACK_MAX_TTL:
                dp_busy = float(closes[t])
                if np.isfinite(dp_busy) and dp_busy > 0.0 and dp_busy >= min_entry_price:
                    busy_cands = signals_by_bar[t]
                    busy_allowed = True
                    if layer2_events is not None:
                        l2_busy = compute_layer2_state(layer2_events, up_to_bar=t)
                        if not l2_busy["eligible"]:
                            busy_allowed = False
                        elif l2_busy["require_pde"]:
                            busy_cands = [c for c in busy_cands if c["filter"] in PDE_CONFIRM_FILTERS]
                            if not busy_cands:
                                busy_allowed = False
                    if busy_allowed:
                        prof_busy = resolve_probe_profile(
                            hist_sl_total, hist_sl_whipsaw, hist_win_maes, enable_adaptive_profiles
                        )
                        _, _, rev_busy = select_best_candidate_at_bar(
                            busy_cands,
                            dp_busy,
                            capital,
                            probe_profile=prof_busy,
                            stream_stats=stream_stats,
                            enable_drift_barriers=enable_drift_barriers,
                            barrier_mode=barrier_mode,
                            vol_blend_alpha=vol_blend_alpha,
                            m7_k_tp=m7_k_tp,
                        )
                        if rev_busy is not None and (t + rev_busy["pb_ttl"]) > active_until_idx:
                            pending_mid_probes.append({
                                **rev_busy,
                                "sig_bar": t,
                                "max_probe_bar": t + rev_busy["pb_ttl"],
                                "profile": prof_busy["profile"],
                            })
            t += 1
            continue

        decision_price = float(closes[t])
        if not np.isfinite(decision_price) or decision_price <= 0.0 or decision_price < min_entry_price:
            t += 1
            continue
        if split_mask[t]:
            t += 1
            continue

        probe_profile = resolve_probe_profile(
            hist_sl_total, hist_sl_whipsaw, hist_win_maes, enable_adaptive_profiles
        )
        conv_risk_mult = compute_conviction_risk_multiplier(
            hist_evals, hist_gp, hist_gl, enable_conviction_sizing
        )

        require_pde = False
        risk_mult = conv_risk_mult
        if layer2_events is not None:
            l2_state = compute_layer2_state(layer2_events, up_to_bar=t)
            if not l2_state["eligible"]:
                t += 1
                continue
            require_pde = l2_state["require_pde"]
            l2_rm = l2_state["risk_mult"]
            risk_mult = (conv_risk_mult * l2_rm) if l2_rm < 1.0 else max(conv_risk_mult, l2_rm)

        best_cand = None
        if t in all_signal_bars:
            cands_t = signals_by_bar[t]
            if require_pde:
                cands_t = [c for c in cands_t if c["filter"] in PDE_CONFIRM_FILTERS]
            if cands_t:
                best_cand, skipped_count, unentered_rev = select_best_candidate_at_bar(
                    cands_t,
                    decision_price,
                    capital,
                    probe_profile=probe_profile,
                    stream_stats=stream_stats,
                    risk_mult=risk_mult,
                    enable_drift_barriers=enable_drift_barriers,
                    barrier_mode=barrier_mode,
                    vol_blend_alpha=vol_blend_alpha,
                    m7_k_tp=m7_k_tp,
                )
                if best_cand is None:
                    if skipped_count > 0:
                        skipped_low_delta += 1
                    if enable_mid_probe and unentered_rev is not None:
                        pending_mid_probes.append({
                            **unentered_rev,
                            "sig_bar": t,
                            "max_probe_bar": t + unentered_rev["pb_ttl"],
                            "profile": probe_profile["profile"],
                        })
        elif enable_mid_probe and pending_mid_probes:
            if require_pde:
                pde_probes = [p for p in pending_mid_probes if p.get("filter") in PDE_CONFIRM_FILTERS]
                if pde_probes:
                    best_cand, rem_pde = evaluate_mid_probe_candidate(
                        pde_probes, t, decision_price, capital, risk_mult=risk_mult
                    )
                    if best_cand is not None:
                        pending_mid_probes = []
                    else:
                        pending_mid_probes = [
                            p for p in pending_mid_probes
                            if (p.get("filter") not in PDE_CONFIRM_FILTERS and p.get("max_probe_bar", -1) >= t)
                        ] + rem_pde
            else:
                best_cand, pending_mid_probes = evaluate_mid_probe_candidate(
                    pending_mid_probes, t, decision_price, capital, risk_mult=risk_mult
                )

        if best_cand is None:
            t += 1
            continue

        entry_price = float(opens[t + 1])
        if not np.isfinite(entry_price) or entry_price <= 0.0:
            t += 1
            continue

        if is_split_discontinuity(decision_price, entry_price, float(highs[t + 1]), float(lows[t + 1])):
            skipped_low_delta += 1
            t += 1
            continue

        direction = best_cand["direction"]
        reason = best_cand.get("reason", "CONTINUATION")
        tp_price = best_cand["tp_price"]
        sl_price = best_cand["sl_price"]
        sl_raw = best_cand["sl_raw"]
        leverage = best_cand["leverage"]
        total_shares = best_cand["shares"]
        w_pb_use = float(best_cand.get("w_pb", 0.0))

        # Section 3 Rules 1-2: Open-Inside-Channel & Gap-Past-Stop Abort
        # Never enter at open[t + 1] if open has already breached sl_cushioned or already crossed tp_price.
        open_tp_dist = direction * (tp_price - entry_price)
        open_sl_dist = direction * (entry_price - sl_price)
        if open_sl_dist <= 0.0 or open_tp_dist <= 0.0:
            gap_aborts += 1
            t += 1
            continue

        # Optional strict open-gap R/R floor check
        if enable_open_rr_guard:
            if (open_tp_dist / open_sl_dist) < MIN_RR_RATIO or (open_tp_dist / entry_price) < MIN_OPEN_TP_PCT:
                gap_aborts += 1
                if enable_mid_probe and reason == "REVERSAL" and best_cand.get("pb_ttl", 0) >= 1:
                    pending_mid_probes.append({
                        **best_cand,
                        "sig_bar": t,
                        "max_probe_bar": t + int(best_cand.get("pb_ttl", 1)),
                    })
                t += 1
                continue

        # Section 3 Rule 4: Open-Adjusted 1% Equity Risk Cap
        # If an overnight gap widened the distance to sl_cushioned by > 10%, trim shares so dollar risk stays bounded.
        ref_sl_dist = abs(float(best_cand.get("eff_entry_ref", decision_price)) - sl_price)
        if open_sl_dist > OPEN_RISK_WIDEN_TOLERANCE * max(ref_sl_dist, 1e-9):
            risk_budget_open = capital * (RISK_PCT * risk_mult) * leverage
            sh_open_cap = float(math.floor(min(
                risk_budget_open / open_sl_dist,
                (capital * MAX_POSITION_PCT * leverage) / entry_price,
            )))
            if sh_open_cap < 1.0:
                gap_aborts += 1
                t += 1
                continue
            total_shares = min(total_shares, sh_open_cap)

        # Section 5 Stage 3 Execution: Core Market-on-Open tranche + resting Pullback Limit tranche
        use_pb = bool(best_cand.get("use_staged_pb", False)) and w_pb_use > 0.0 and total_shares >= 2.0
        pb_limit_price = float(best_cand.get("pb_limit_price", entry_price))
        pb_ttl = int(best_cand.get("pb_ttl", 0))

        if use_pb:
            # If open[t+1] already opened inside (sl_cushioned, pullback_limit], fill 100% right at open[t+1]
            if (
                (direction == 1 and sl_price < entry_price <= pb_limit_price)
                or (direction == -1 and pb_limit_price <= entry_price < sl_price)
            ):
                sh_core = total_shares
                sh_pb = 0.0
                use_pb = False
            else:
                sh_pb = float(math.floor(total_shares * w_pb_use))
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
        horizon_end_idx = t + int(best_cand["window_size"])

        evaluations += 1
        if reason == "REVERSAL":
            rev_trades += 1
        else:
            cont_trades += 1
        if best_cand.get("is_mid_probe", False):
            mid_probe_entries += 1

        leverages_used.append(leverage)
        generator_selections[best_cand["generator"]] += 1
        filter_selections[best_cand["filter"]] += 1

        exit_price = None
        exit_idx = None
        exit_reason = None
        hit_raw_sl_idx = None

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

            # Track raw barrier touches within W to update causal whipsaw_pct after window resolution
            if hit_raw_sl_idx is None and idx <= horizon_end_idx:
                if (direction == 1 and b_low <= sl_raw) or (direction == -1 and b_high >= sl_raw):
                    hit_raw_sl_idx = idx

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
                    exit_price = b_open; exit_idx = idx; exit_reason = "SL"; break
                if b_open >= tp_price:
                    exit_price = b_open; exit_idx = idx; exit_reason = "TP"; break

                hit_sl = b_low <= sl_price
                hit_tp = b_high >= tp_price
                if hit_sl:
                    exit_price = sl_price; exit_idx = idx; exit_reason = "SL"; break
                if hit_tp:
                    exit_price = tp_price; exit_idx = idx; exit_reason = "TP"; break
            else:
                if b_open >= sl_price:
                    exit_price = b_open; exit_idx = idx; exit_reason = "SL"; break
                if b_open <= tp_price:
                    exit_price = b_open; exit_idx = idx; exit_reason = "TP"; break

                hit_sl = b_high >= sl_price
                hit_tp = b_low <= tp_price
                if hit_sl:
                    exit_price = sl_price; exit_idx = idx; exit_reason = "SL"; break
                if hit_tp:
                    exit_price = tp_price; exit_idx = idx; exit_reason = "TP"; break

            if idx == n - 1:
                exit_price = b_close; exit_idx = idx; exit_reason = "TIMEOUT"; break

        if pb_filled and sh_pb > 0.0:
            pb_fills += 1

        if exit_reason == "TP":
            tp_hits += 1
        elif exit_reason == "SL":
            sl_hits += 1
        else:
            timeout_exits += 1

        core_fees = compute_alpaca_fees_and_costs(
            shares=sh_core, entry_price=entry_price, exit_price=exit_price, direction=direction
        )
        total_fees = core_fees["total_cost"]
        gross_pnl = sh_core * (exit_price - entry_price) * direction

        if pb_filled and sh_pb > 0.0:
            pb_fees = compute_alpaca_fees_and_costs(
                shares=sh_pb, entry_price=pb_fill_price, exit_price=exit_price, direction=direction
            )
            total_fees += pb_fees["total_cost"]
            gross_pnl += sh_pb * (exit_price - pb_fill_price) * direction

        total_fees_paid += total_fees
        net_pnl = gross_pnl - total_fees

        capital += net_pnl
        active_until_idx = exit_idx
        bars_held = (exit_idx - (t + 1)) + 1
        holding_bars_list.append(bars_held)

        # Queue strictly causal diagnostic updates at their exact resolution bar!
        if exit_reason == "TP":
            raw_sl_dist = abs(decision_price - sl_raw)
            if raw_sl_dist > 0.0:
                if direction == 1:
                    adv_exc = max(0.0, decision_price - float(np.min(lows[t + 1 : exit_idx + 1])))
                else:
                    adv_exc = max(0.0, float(np.max(highs[t + 1 : exit_idx + 1])) - decision_price)
                resolved_events.append((exit_idx, "WIN_MAE", min(1.0, adv_exc / raw_sl_dist), "", "", 0.0))

        if hit_raw_sl_idx is not None:
            check_end = min(horizon_end_idx, n - 1)
            whipsawed = 0.0
            for k_w in range(hit_raw_sl_idx + 1, check_end + 1):
                if (direction == 1 and highs[k_w] >= tp_price) or (direction == -1 and lows[k_w] <= tp_price):
                    whipsawed = 1.0
                    break
            resolved_events.append((check_end, "SL", whipsawed, "", "", 0.0))

        resolved_events.append((exit_idx, "TRADE", 0.0, best_cand["generator"], best_cand["filter"], net_pnl))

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

        t += 1

    # Flush all remaining resolved events up to n - 1 for end-of-history today-signal diagnostics
    if resolved_events:
        resolved_events.sort(key=lambda item: item[0])
        while ptr_ev < len(resolved_events):
            _, ev_kind, ev_val, g_nm, f_nm, npnl = resolved_events[ptr_ev]
            if ev_kind == "TRADE":
                hist_evals += 1
                if npnl > 0.0:
                    hist_gp += npnl
                else:
                    hist_gl += abs(npnl)
                st = stream_stats.setdefault((g_nm, f_nm), [0, 0.0, 0.0])
                st[0] += 1
                if npnl > 0.0:
                    st[1] += npnl
                else:
                    st[2] += abs(npnl)
            elif ev_kind == "WIN_MAE":
                hist_win_maes.append(ev_val)
            elif ev_kind == "SL":
                hist_sl_total += 1
                if ev_val > 0.5:
                    hist_sl_whipsaw += 1
            ptr_ev += 1

    final_profile = resolve_probe_profile(
        hist_sl_total, hist_sl_whipsaw, hist_win_maes, enable_adaptive_profiles
    )
    final_risk_mult = compute_conviction_risk_multiplier(
        hist_evals, hist_gp, hist_gl, enable_conviction_sizing
    )
    today_sig = extract_today_signal_from_loaded(
        symbol,
        base_df,
        signals_by_bar,
        probe_profile=final_profile,
        stream_stats=stream_stats,
        risk_mult=final_risk_mult,
        pending_mid_probes=pending_mid_probes,
        enable_mid_probe=enable_mid_probe,
        enable_drift_barriers=enable_drift_barriers,
        min_price=min_entry_price,
        layer2_events=layer2_events,
        barrier_mode=barrier_mode,
        vol_blend_alpha=vol_blend_alpha,
        m7_k_tp=m7_k_tp,
    )

    if evaluations == 0:
        return None

    win_rate = (winning_trades / evaluations) * 100.0
    tp_rate = (tp_hits / evaluations) * 100.0
    sl_rate = (sl_hits / evaluations) * 100.0
    total_return_pct = ((capital - INITIAL_CAPITAL) / INITIAL_CAPITAL) * 100.0
    profit_factor = (gross_profit / gross_loss) if gross_loss > 0.0 else np.inf
    avg_hold_bars = float(np.mean(holding_bars_list)) if holding_bars_list else 0.0
    avg_leverage = int(math.ceil(float(np.mean(leverages_used)))) if leverages_used else 1
    top_gen = generator_selections.most_common(1)[0][0] if generator_selections else "N/A"
    top_fil = filter_selections.most_common(1)[0][0] if filter_selections else "N/A"

    record = {
        "Symbol": symbol,
        "Best Generator": top_gen,
        "Best Filter": top_fil,
        "Evaluations": evaluations,
        "δ < Fees": skipped_low_delta,
        "Gap Aborts": gap_aborts,
        "Wins": winning_trades,
        "Long Wins": long_wins,
        "Short Wins": short_wins,
        "Cont Trades": cont_trades,
        "Rev Trades": rev_trades,
        "PB Fills": pb_fills,
        "Mid-Probe Entries": mid_probe_entries,
        "TP Hits": tp_hits,
        "SL Hits": sl_hits,
        "Timeouts": timeout_exits,
        "Win Rate (%)": round(win_rate, 2),
        "TP Hit Rate (%)": round(tp_rate, 2),
        "SL Hit Rate (%)": round(sl_rate, 2),
        "Whipsaw (%)": final_profile["whipsaw_pct"],
        "Win MAE (%)": final_profile["win_mae_pct"],
        "Probe Profile": final_profile["profile"],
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


def extract_latest_trading_signal_task(task_tuple):
    symbol, symbol_entries = task_tuple[:2]
    sim_opts = task_tuple[2] if len(task_tuple) >= 3 and isinstance(task_tuple[2], dict) else {}
    enable_drift_barriers = sim_opts.get("drift_barriers", True)
    min_entry_price = float(sim_opts.get("min_price", DEFAULT_MIN_ENTRY_PRICE))
    transform_mode = sim_opts.get("transform_mode", "continuous")
    enable_layer2 = sim_opts.get("enable_layer2", True)
    barrier_mode = sim_opts.get("barrier_mode", DEFAULT_BARRIER_MODE)
    vol_blend_alpha = float(sim_opts.get("vol_blend_alpha", DEFAULT_VOL_BLEND_ALPHA))
    m7_k_tp = float(sim_opts.get("m7_k_tp", DEFAULT_M7_K_TP))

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
    print(f"\n{'=' * 140}")
    print(f"  ALPACA TRADING-GUIDE OVERNIGHT ACTIVE SIGNALS MONITOR — System Date: {today_str}")
    print(f"{'=' * 140}")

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
        print(f"{'=' * 140}\n")
        return

    if precomputed_signals is not None:
        raw_signals = [s for s in precomputed_signals if s is not None and s.get("Symbol") in report_map]
    else:
        with Pool(cpu_count()) as pool:
            results = pool.map(extract_latest_trading_signal_task, filtered_tasks)
        raw_signals = [r for r in results if r is not None]

    if not raw_signals:
        print(f"\n[INFO] No active signals found for today ({today_str}) across {len(filtered_tasks)} symbols.\n")
        print(f"{'=' * 140}\n")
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
        print(f"{'=' * 140}\n")
        return

    df_signals = pd.DataFrame(active_signals)
    base_cols = [
        "Symbol", "Timestamp", "Generator", "Filter", "Signal", "Reason", "Profile", "Entry Plan",
        "Close ($)", "Pullback ($)", "TP ($)", "SL ($)",
        "R/R", "Leverage", "Tau (Bars)", "Horizon (Bars)", "Whipsaw (%)", "Win MAE (%)",
    ]
    tstate_cols = [c for c in ("R^2", "PredRet (%)", "Weyl", "Nu", "Drift") if c in df_signals.columns]
    hist_cols = ["Hist Win (%)", "Hist PF", "Hist DD (%)", "Hist Ret (%)"]
    ordered_cols = base_cols + tstate_cols + hist_cols
    df_signals = df_signals[ordered_cols].replace([np.inf, -np.inf], np.nan).dropna()
    df_signals = df_signals[df_signals["Hist Ret (%)"] > 0.0]

    if df_signals.empty:
        print(f"\n[INFO] No valid active signals with positive Hist Ret (%) generated on {today_str}.\n")
        print(f"{'=' * 140}\n")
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
    print(f"\n{'=' * 140}\n")


def process_trading_simulation(
    input_dir,
    output_file,
    notify_today=False,
    workers=None,
    adaptive_profiles=True,
    conviction_sizing=True,
    mid_probe=True,
    open_rr_guard=False,
    drift_barriers=True,
    min_price=DEFAULT_MIN_ENTRY_PRICE,
    transform_mode="continuous",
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

    sim_opts = {
        "adaptive_profiles": adaptive_profiles,
        "conviction_sizing": conviction_sizing,
        "mid_probe": mid_probe,
        "open_rr_guard": open_rr_guard,
        "drift_barriers": drift_barriers,
        "min_price": float(min_price),
        "transform_mode": transform_mode,
        "enable_layer2": bool(enable_layer2),
        "barrier_mode": str(barrier_mode),
        "vol_blend_alpha": float(vol_blend_alpha),
        "m7_k_tp": float(m7_k_tp),
    }

    symbol_tasks = [
        (sym, entries, sim_opts)
        for sym, entries in sorted(symbol_map.items(), key=lambda item: item[0])
    ]
    n_workers = int(workers) if workers and workers > 0 else cpu_count()
    l2_tag = "on (baseline pre-screen + causal gate; baseline txns excluded)" if enable_layer2 else "off"
    print(
        f"Simulating Trading-Guide Playbook (mode={transform_mode}, barriers={barrier_mode}(alpha={vol_blend_alpha:.2f},k={m7_k_tp:.2f}), layer2={l2_tag}) "
        f"across {len(symbol_tasks)} symbols ({len(GENERATOR_NAMES)} generators x {len(TRANSFORM_FILTER_NAMES)} transform filters) using {n_workers} CPU cores..."
    )

    with Pool(n_workers) as pool:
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
        print("No valid trade data processed.")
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
    print(f"Saved {len(valid_records)} trading symbol records to {output_file}")
    print(df_results.head(20).to_string())

    if notify_today:
        notify_active_signals(
            symbol_tasks=symbol_tasks,
            output_file=output_file,
            precomputed_signals=today_signals,
        )


def parse_args():
    parser = argparse.ArgumentParser(
        description=(
            "Simulate Alpaca Signal Trading applying the full documents/trading-guide.md playbook: "
            "open-channel & gap-past-stop guardrails, open-adjusted 1% risk caps, walk-forward stream "
            "& symbol conviction sizing, adaptive ticker probe profiles (whipsaw_pct / win_mae_pct), "
            "2-tranche REVERSAL execution, and mid-probe pullback entries."
        )
    )
    parser.add_argument(
        "input_dir",
        metavar="input-dir",
        help="Input directory containing <generator>/<filter>/<symbol>.csv files (usually results/ensemble).",
    )
    parser.add_argument(
        "output_file",
        metavar="output-file",
        help="Destination path for the resulting trading summary CSV (e.g. results/trading.csv).",
    )
    parser.add_argument(
        "--notify-today",
        "--notify-tody",
        dest="notify_today",
        action="store_true",
        help="Inspect the latest session row across symbols and print active trade signals for tickers with positive Hist Ret (%%) to stdout.",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=None,
        help="Number of parallel worker processes (default: all CPUs).",
    )
    parser.add_argument(
        "--strict-open-rr",
        action="store_true",
        help="Also abort entries at t+1 if overnight gap compresses open R/R < 0.65 or remaining TP < 3.0%%.",
    )
    parser.add_argument(
        "--no-adaptive-profiles",
        action="store_true",
        help="Disable causal walk-forward ticker probe profile adaptation (whipsaw_pct / win_mae_pct).",
    )
    parser.add_argument(
        "--no-conviction-sizing",
        action="store_true",
        help="Disable causal walk-forward high-conviction sizing (Profit Factor >= 1.25 / >= 1.50).",
    )
    parser.add_argument(
        "--no-mid-probe",
        action="store_true",
        help="Disable 1-2 bar mid-probe delayed REVERSAL pullback entries.",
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
        "--transform-mode",
        choices=("continuous", "binary", "binary-strict"),
        default="continuous",
        help=(
            "Integral transform consumption mode: 'continuous' (full continuous transform state across "
            "all 10 transform filters), 'binary' (legacy binary signals including baseline), or 'binary-strict' "
            "(only strict R^2 > 0.95 & tail-p binary-masked transform signals). Default: continuous."
        ),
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
    process_trading_simulation(
        input_dir=args.input_dir,
        output_file=args.output_file,
        notify_today=args.notify_today,
        workers=args.workers,
        adaptive_profiles=not args.no_adaptive_profiles,
        conviction_sizing=not args.no_conviction_sizing,
        mid_probe=not args.no_mid_probe,
        open_rr_guard=args.strict_open_rr,
        drift_barriers=not args.no_drift_barriers,
        min_price=args.min_price,
        transform_mode=args.transform_mode,
        enable_layer2=not args.no_layer2,
        barrier_mode=args.barrier_mode,
        vol_blend_alpha=args.vol_blend_alpha,
        m7_k_tp=args.m7_k_tp,
    )
