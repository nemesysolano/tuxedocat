import argparse
import os
import shutil
from multiprocessing import Pool, cpu_count
from pathlib import Path

import numpy as np
import pandas as pd

PLAY_NORMALIZED_Z_GENERATOR = "normalized-z"
PLAY_ESTIMATED_STDEV_GENERATOR = "estimated-stdev"
PLAY_LOG_VARIANCE_GENERATOR = "log-variance"
PLAY_AR_LOG_VOL_GENERATOR = "ar-log-vol"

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
PLAY_BASELINE_FILTER = "baseline"

INITIAL_CAPITAL = 15000.0

# Kinematic & 3-Stage REVERSAL Probe Constants (aligned with toolchain/trading.py)
KINEMATIC_FILTER_BARS = 60
REVERSAL_MAX_OVERSHOOT_SL_RATIO = 0.50
REVERSAL_SL_CUSHION_FRAC = 0.50
REVERSAL_PULLBACK_LIMIT_FRAC = 0.35

# Continuous Integral-Transform Gate & Drift Barrier Constants (aligned with toolchain/trading.py)
CONTINUOUS_STRICT_R2 = 0.95
CONTINUOUS_MAX_COEFF_DRIFT = 6.0
CONTINUOUS_MIN_PRED_Z = -0.50
DRIFT_BARRIER_MAX_LOG = 0.20
MIN_RR_RATIO = 0.65
MIN_TP_PCT = 0.04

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

GENERATOR_NAMES = (
    PLAY_NORMALIZED_Z_GENERATOR,
    PLAY_ESTIMATED_STDEV_GENERATOR,
    PLAY_LOG_VARIANCE_GENERATOR,
    PLAY_AR_LOG_VOL_GENERATOR,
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


def _parse_currency_or_float(value, default=np.nan) -> float:
    if pd.isna(value):
        return default
    try:
        cleaned = str(value).replace("$", "").replace(",", "").replace("%", "").strip()
        return float(cleaned) if cleaned else default
    except (ValueError, TypeError):
        return default


def extract_symbol_metrics_after_fees(row, col_map, initial_capital: float = INITIAL_CAPITAL):
    """
    Extract (is_profitable_after_fees, profit_factor, net_pnl_after_fees) from an ensemble.csv row.
    In ensemble.py, each trade updates capital via:
        net_pnl = gross_pnl - total_fees
        capital += net_pnl
    so Final Capital ($) - INITIAL_CAPITAL already represents Net P/L after Total Fees ($).
    """
    fc_col = col_map.get("final capital ($)") or col_map.get("final capital")
    ret_col = col_map.get("return (%)") or col_map.get("return")
    fees_col = col_map.get("total fees ($)") or col_map.get("total fees")
    pf_col = col_map.get("profit factor")

    total_fees = _parse_currency_or_float(row[fees_col], default=0.0) if fees_col else 0.0
    if not np.isfinite(total_fees) or total_fees < 0.0:
        total_fees = 0.0

    profit_factor = _parse_currency_or_float(row[pf_col], default=np.nan) if pf_col else np.nan

    net_pnl_after_fees = np.nan
    if fc_col is not None:
        final_capital = _parse_currency_or_float(row[fc_col])
        if np.isfinite(final_capital):
            net_pnl_after_fees = final_capital - initial_capital

    if not np.isfinite(net_pnl_after_fees) and ret_col is not None:
        return_pct = _parse_currency_or_float(row[ret_col])
        if np.isfinite(return_pct):
            net_pnl_after_fees = (return_pct / 100.0) * initial_capital

    if np.isfinite(net_pnl_after_fees):
        gross_pnl = net_pnl_after_fees + total_fees
        is_profitable = (gross_pnl - total_fees) > 0.0
        return is_profitable, round(float(profit_factor), 2) if np.isfinite(profit_factor) else np.nan, round(float(net_pnl_after_fees), 2)

    if np.isfinite(profit_factor):
        return profit_factor > 1.0, round(float(profit_factor), 2), np.nan

    return True, np.nan, np.nan


def is_symbol_profitable_after_fees(row, col_map, initial_capital: float = INITIAL_CAPITAL) -> bool:
    is_profitable, _, _ = extract_symbol_metrics_after_fees(row, col_map, initial_capital)
    return is_profitable


def resolve_input_dir(candidate_dir=None, ensemble_output_path=None) -> Path:
    if candidate_dir:
        p = Path(candidate_dir)
        if p.is_dir():
            return p
        raise NotADirectoryError(f"Specified input directory does not exist: {candidate_dir}")

    candidates = [
        Path("results/ensemble"),
        Path.cwd() / "results" / "ensemble",
    ]
    if ensemble_output_path:
        ens_p = Path(ensemble_output_path).resolve()
        candidates.extend([
            ens_p.parent / "results" / "ensemble",
            ens_p.parent.parent / "results" / "ensemble",
            ens_p.parent / "ensemble",
            ens_p.parent,
        ])

    for p in candidates:
        if p.is_dir():
            if any((p / g).is_dir() for g in GENERATOR_NAMES):
                return p

    return Path("results/ensemble")


def _evaluate_hit_window(sig, target_low, target_high, open_arr, high_arr, low_arr, t, end_idx):
    """
    Return (hit, stopped, resolve_idx) over [t + 1, end_idx):
    hit target bound strictly before opposite bound.
    """
    sign = 1.0 if sig == 1 else -1.0
    fav_bound = sign * (target_high if sig == 1 else target_low)
    adv_bound = sign * (target_low if sig == 1 else target_high)
    fav_arr = high_arr if sig == 1 else low_arr
    adv_arr = low_arr if sig == 1 else high_arr

    for k in range(t + 1, end_idx):
        ok = open_arr[k]
        if pd.isna(ok):
            return False, True, k
        if sign * ok <= adv_bound:
            return False, True, k
        if sign * ok >= fav_bound:
            return True, False, k
        ak = adv_arr[k]
        if pd.notna(ak) and sign * ak <= adv_bound:
            return False, True, k
        fk = fav_arr[k]
        if pd.notna(fk) and sign * fk >= fav_bound:
            return True, False, k
    return False, False, end_idx - 1


def evaluate_symbol_task(task_args):
    """
    Evaluates signal summary for a single symbol using its Best (Generator, Filter) CSV file,
    and optionally writes the selected signal CSV file to output_dir.
    task_args: (symbol, best_gen, best_fil, csv_path[, output_dir_path[, profit_factor, net_pnl]])
    """
    profit_factor = np.nan
    net_pnl = np.nan
    if len(task_args) == 7:
        symbol, best_gen, best_fil, csv_path, output_dir_path, profit_factor, net_pnl = task_args
    elif len(task_args) == 5:
        symbol, best_gen, best_fil, csv_path, output_dir_path = task_args
    else:
        symbol, best_gen, best_fil, csv_path = task_args
        output_dir_path = None

    if not csv_path.exists():
        return {"error": f"Skipping {symbol}: CSV file not found at {csv_path}"}

    try:
        df = pd.read_csv(csv_path)
    except pd.errors.EmptyDataError:
        return None
    except Exception as e:
        return {"error": f"Failed to read {csv_path}: {str(e)}"}

    if df.empty:
        return None

    # Standardize column casing and mapping
    df.columns = [str(c).strip().lower() for c in df.columns]

    required_cols = {'timestamp', 'close', 'signal', 'window_size', 'x_min', 'x_max'}
    if not required_cols.issubset(df.columns):
        missing = required_cols - set(df.columns)
        return {"error": f"Skipping {symbol} ({csv_path}): Missing required columns {missing}"}

    if output_dir_path is not None:
        dest_csv_path = Path(output_dir_path) / f"{symbol}.csv"
        try:
            if csv_path.resolve() != dest_csv_path.resolve():
                shutil.copy2(csv_path, dest_csv_path)
        except Exception as e:
            return {"error": f"Failed to write selected signal CSV for {symbol} to {dest_csv_path}: {str(e)}"}

    df = df.sort_values('timestamp').reset_index(drop=True)

    # Align transform-filtered signals with trading.py's exact continuous-state gates:
    #   1. Strict coherence + directional tail confirmation (already enforced in C++ signal != 0: R^2 > 0.95 & tail p)
    #   2. Structural-break guardrail (coeff_drift <= 6.0)
    #   3. Forward Fourier counter-move veto ((direction * predicted_return) / sigma >= -0.50)
    if best_fil != PLAY_BASELINE_FILTER and 'r_squared' in df.columns:
        sig_s = pd.to_numeric(df['signal'], errors='coerce').fillna(0.0)
        p_s = pd.to_numeric(df.get('p', 0.5), errors='coerce').fillna(0.5)
        r2_s = pd.to_numeric(df['r_squared'], errors='coerce').fillna(0.0)
        pred_s = pd.to_numeric(df.get('predicted_return', 0.0), errors='coerce').fillna(0.0)
        spec_s = pd.to_numeric(df.get('spectral_centroid', 0.0), errors='coerce').fillna(0.0)
        drift_s = pd.to_numeric(df.get('coeff_drift', 0.0), errors='coerce').fillna(0.0)
        sigma_s = pd.to_numeric(df.get('σ', 0.01), errors='coerce').fillna(0.01).clip(lower=1e-4)

        tail_ok = ((sig_s > 0) & (p_s > 0.95)) | ((sig_s < 0) & (p_s < 0.05))
        z_pred_s = (sig_s * pred_s) / sigma_s
        keep_mask = (
            (sig_s != 0)
            & (spec_s > 0.0)
            & (r2_s > CONTINUOUS_STRICT_R2)
            & tail_ok
            & (drift_s <= CONTINUOUS_MAX_COEFF_DRIFT)
            & (z_pred_s >= CONTINUOUS_MIN_PRED_Z)
        )
        df.loc[~keep_mask, 'signal'] = 0

    n_bars = len(df)

    open_arr = df['open'].values if 'open' in df.columns else df['close'].values
    high_arr = df['high'].values if 'high' in df.columns else df['close'].values
    low_arr = df['low'].values if 'low' in df.columns else df['close'].values
    close_arr = df['close'].astype(float).values
    vel_arr = compute_weighted_velocity_series(close_arr)
    acc_arr = df['acceleration'].astype(float).values if 'acceleration' in df.columns else np.zeros(n_bars, dtype=float)
    signals = df['signal'].values
    reasons = df['reason'].values if 'reason' in df.columns else None
    windows = df['window_size'].values
    x_mins = df['x_min'].values
    x_maxs = df['x_max'].values

    evaluations = 0
    sl_count = 0
    sl_whipsaw_to_tp = 0
    win_mae_ratios = []

    latest_sig_idx = None
    latest_w = 0
    latest_timestamp = None
    latest_direction = None
    latest_reason = "NONE"
    latest_x_min = np.nan
    latest_x_max = np.nan
    latest_tau_bars = 0.0
    latest_pullback_limit = np.nan
    latest_sl_cushioned = np.nan
    latest_p = np.nan
    latest_r_squared = np.nan
    latest_pred_return = np.nan
    latest_weyl_bias = np.nan
    latest_spec_centroid = np.nan
    latest_coeff_drift = np.nan

    p_arr = pd.to_numeric(df['p'], errors='coerce').values if 'p' in df.columns else None
    r2_arr = pd.to_numeric(df['r_squared'], errors='coerce').values if 'r_squared' in df.columns else None
    pred_arr = pd.to_numeric(df['predicted_return'], errors='coerce').values if 'predicted_return' in df.columns else None
    weyl_arr = pd.to_numeric(df['weyl_bias'], errors='coerce').values if 'weyl_bias' in df.columns else None
    spec_arr = pd.to_numeric(df['spectral_centroid'], errors='coerce').values if 'spectral_centroid' in df.columns else None
    drift_arr = pd.to_numeric(df['coeff_drift'], errors='coerce').values if 'coeff_drift' in df.columns else None
    mu_arr = pd.to_numeric(df['μ'], errors='coerce').values if 'μ' in df.columns else None

    for t in range(n_bars):
        sig = signals[t]
        if pd.isna(sig) or sig not in (1, -1, 1.0, -1.0):
            continue

        sig_dir = int(sig)
        w_t = int(windows[t]) if pd.notna(windows[t]) and windows[t] > 0 else 0
        raw_xmin_t = float(x_mins[t]) if pd.notna(x_mins[t]) else np.nan
        raw_xmax_t = float(x_maxs[t]) if pd.notna(x_maxs[t]) else np.nan
        sig_close = float(close_arr[t]) if np.isfinite(close_arr[t]) else np.nan

        # Apply GBM expected-return drift shift exp(clip(mu * W, -0.20, +0.20)) matching trading.py
        mu_t = float(mu_arr[t]) if (mu_arr is not None and np.isfinite(mu_arr[t])) else 0.0
        if w_t > 0 and np.isfinite(mu_t) and np.isfinite(raw_xmin_t) and np.isfinite(raw_xmax_t):
            drift_shift = float(np.exp(np.clip(mu_t * w_t, -DRIFT_BARRIER_MAX_LOG, DRIFT_BARRIER_MAX_LOG)))
            raw_xmin_t *= drift_shift
            raw_xmax_t *= drift_shift

        # Enforce same post-shift barrier validity (channel brackets close, R/R >= 0.65, TP >= 4%)
        if np.isfinite(sig_close) and sig_close > 0.0 and np.isfinite(raw_xmin_t) and np.isfinite(raw_xmax_t):
            tp_t = raw_xmax_t if sig_dir == 1 else raw_xmin_t
            sl_t = raw_xmin_t if sig_dir == 1 else raw_xmax_t
            tp_d = sig_dir * (tp_t - sig_close)
            sl_d = sig_dir * (sig_close - sl_t)
            if tp_d <= 0.0 or sl_d <= 0.0 or (tp_d / sl_d) < MIN_RR_RATIO or (tp_d / sig_close) < MIN_TP_PCT:
                continue

        latest_sig_idx = t
        latest_w = w_t
        latest_timestamp = str(df.at[t, 'timestamp'])
        latest_direction = sig_dir

        v_t = float(vel_arr[t]) if np.isfinite(vel_arr[t]) else 0.0
        a_t = float(acc_arr[t]) if np.isfinite(acc_arr[t]) else 0.0
        if reasons is not None and pd.notna(reasons[t]) and str(reasons[t]).strip() != "":
            raw_reason = str(reasons[t]).strip().upper()
            latest_reason = raw_reason if raw_reason != "NONE" else (
                "REVERSAL" if (sig_dir * v_t < 0.0 and sig_dir * a_t > 0.0) else "CONTINUATION"
            )
        else:
            latest_reason = "REVERSAL" if (sig_dir * v_t < 0.0 and sig_dir * a_t > 0.0) else "CONTINUATION"

        latest_x_min = round(raw_xmin_t, 4) if np.isfinite(raw_xmin_t) else np.nan
        latest_x_max = round(raw_xmax_t, 4) if np.isfinite(raw_xmax_t) else np.nan
        latest_p = round(float(p_arr[t]), 4) if (p_arr is not None and np.isfinite(p_arr[t])) else np.nan
        latest_r_squared = round(float(r2_arr[t]), 4) if (r2_arr is not None and np.isfinite(r2_arr[t])) else np.nan
        latest_pred_return = round(float(pred_arr[t]) * 100.0, 3) if (pred_arr is not None and np.isfinite(pred_arr[t])) else np.nan
        latest_weyl_bias = round(float(weyl_arr[t]), 4) if (weyl_arr is not None and np.isfinite(weyl_arr[t])) else np.nan
        latest_spec_centroid = round(float(spec_arr[t]), 4) if (spec_arr is not None and np.isfinite(spec_arr[t])) else np.nan
        latest_coeff_drift = round(float(drift_arr[t]), 4) if (drift_arr is not None and np.isfinite(drift_arr[t])) else np.nan

        raw_sl_t = raw_xmin_t if sig_dir == 1 else raw_xmax_t
        tau_star = 0.0
        overshoot_c = 0.0
        if (
            latest_reason == "REVERSAL"
            and np.isfinite(sig_close)
            and np.isfinite(raw_sl_t)
            and (sig_dir * v_t < 0.0)
            and (sig_dir * a_t > 0.0)
            and abs(a_t) > 1e-12
        ):
            base_sl_dist = abs(sig_close - raw_sl_t)
            tau_star = abs(v_t) / abs(a_t)
            raw_overshoot = (v_t * v_t) / (2.0 * abs(a_t))
            overshoot_c = min(raw_overshoot, REVERSAL_MAX_OVERSHOOT_SL_RATIO * base_sl_dist)

        latest_tau_bars = round(float(tau_star), 2)
        if np.isfinite(raw_sl_t):
            sl_cush = raw_sl_t - sig_dir * (REVERSAL_SL_CUSHION_FRAC * overshoot_c)
            latest_sl_cushioned = round(float(sl_cush), 4)
        else:
            latest_sl_cushioned = np.nan

        if np.isfinite(sig_close):
            pb_lim = sig_close - sig_dir * (REVERSAL_PULLBACK_LIMIT_FRAC * overshoot_c)
            if np.isfinite(latest_sl_cushioned):
                if (sig_dir == 1 and pb_lim <= latest_sl_cushioned) or (sig_dir == -1 and pb_lim >= latest_sl_cushioned):
                    pb_lim = sig_close
            latest_pullback_limit = round(float(pb_lim), 4)
        else:
            latest_pullback_limit = np.nan

        if t + 1 >= n_bars:
            continue

        w = windows[t]
        if pd.isna(w) or w <= 0:
            continue

        target_high = raw_xmax_t
        target_low = raw_xmin_t
        if pd.isna(target_high) or pd.isna(target_low):
            continue

        trade_horizon = int(w)
        full_end_idx = t + 1 + trade_horizon
        end_idx = min(full_end_idx, n_bars)
        if end_idx <= t + 1:
            continue

        win, stopped, resolve_idx = _evaluate_hit_window(
            sig_dir, target_low, target_high, open_arr, high_arr, low_arr, t, end_idx
        )

        # Skip incomplete horizon windows at the end of the series that have not resolved yet
        if full_end_idx > n_bars and not (win or stopped):
            continue

        evaluations += 1

        if win and np.isfinite(sig_close):
            sl_dist_hist = (sig_close - float(target_low)) if sig_dir == 1 else (float(target_high) - sig_close)
            if sl_dist_hist > 0.0:
                if sig_dir == 1:
                    min_low = float(np.nanmin(low_arr[t + 1 : resolve_idx + 1]))
                    adv_exc = max(0.0, sig_close - min_low) if np.isfinite(min_low) else 0.0
                else:
                    max_high = float(np.nanmax(high_arr[t + 1 : resolve_idx + 1]))
                    adv_exc = max(0.0, max_high - sig_close) if np.isfinite(max_high) else 0.0
                win_mae_ratios.append(min(1.0, adv_exc / sl_dist_hist))
        elif stopped:
            sl_count += 1
            for k in range(resolve_idx + 1, end_idx):
                if sig_dir == 1 and pd.notna(high_arr[k]) and float(high_arr[k]) >= float(target_high):
                    sl_whipsaw_to_tp += 1
                    break
                if sig_dir == -1 and pd.notna(low_arr[k]) and float(low_arr[k]) <= float(target_low):
                    sl_whipsaw_to_tp += 1
                    break

    # Determine if the latest signal is still unexpired AND current close lies strictly inside active bounds
    is_tradable = False
    latest_close_val = round(float(close_arr[-1]), 4) if n_bars > 0 and np.isfinite(close_arr[-1]) else np.nan
    if (
        latest_sig_idx is not None
        and latest_w > 0
        and pd.notna(latest_direction)
        and pd.notna(latest_x_min)
        and pd.notna(latest_x_max)
        and (latest_sig_idx + latest_w >= n_bars - 1)
    ):
        cur_close = float(close_arr[-1])
        if np.isfinite(cur_close):
            low_bound = min(latest_x_min, latest_sl_cushioned) if np.isfinite(latest_sl_cushioned) else latest_x_min
            high_bound = max(latest_x_max, latest_sl_cushioned) if np.isfinite(latest_sl_cushioned) else latest_x_max
            is_tradable = (low_bound < cur_close < high_bound)

    symbol_display = f"{symbol} ✅" if is_tradable else f"{symbol} 💀"
    whipsaw_pct = round((sl_whipsaw_to_tp / sl_count) * 100.0, 2) if sl_count > 0 else 0.0
    win_mae_pct = round(float(np.percentile(win_mae_ratios, 75)) * 100.0, 2) if win_mae_ratios else 0.0

    return {
        'Symbol': symbol_display,
        'Best Generator': best_gen,
        'Best Filter': best_fil,
        'Evaluations': evaluations,
        'Profit Factor': round(float(profit_factor), 2) if pd.notna(profit_factor) else np.nan,
        'Net P/L': round(float(net_pnl), 2) if pd.notna(net_pnl) else np.nan,
        'timestamp': latest_timestamp,
        'direction': latest_direction,
        'reason': latest_reason,
        'window_size': latest_w,
        'tau_bars': latest_tau_bars,
        'close': latest_close_val,
        'pullback_limit': latest_pullback_limit,
        'sl_cushioned': latest_sl_cushioned,
        'x_min': latest_x_min,
        'x_max': latest_x_max,
        'p': latest_p,
        'r_squared': latest_r_squared,
        'pred_ret_pct': latest_pred_return,
        'weyl_bias': latest_weyl_bias,
        'spectral_centroid': latest_spec_centroid,
        'coeff_drift': latest_coeff_drift,
        'whipsaw_pct': whipsaw_pct,
        'win_mae_pct': win_mae_pct,
    }


def process_signal_accuracy(
    ensemble_output,
    output_file,
    input_dir=None,
    output_dir=None,
    workers=None,
    sort="net-pl",
    sort_order="desc",
):
    ensemble_output_path = Path(ensemble_output)
    if not ensemble_output_path.is_file():
        raise FileNotFoundError(f"Ensemble output file not found: {ensemble_output}")

    df_ensemble = pd.read_csv(ensemble_output_path)
    if df_ensemble.empty:
        raise ValueError(f"Ensemble output file {ensemble_output} is empty.")

    col_map = {str(c).strip().lower().replace("_", " "): c for c in df_ensemble.columns}
    if "symbol" not in col_map or "best generator" not in col_map or "best filter" not in col_map:
        missing = {"symbol", "best generator", "best filter"} - set(col_map.keys())
        raise ValueError(f"Ensemble output file missing required columns: {missing}")

    sym_col = col_map["symbol"]
    gen_col = col_map["best generator"]
    fil_col = col_map["best filter"]

    resolved_input_dir = resolve_input_dir(input_dir, ensemble_output_path)
    print(f"Loading best model signals from input directory: {resolved_input_dir}")

    output_path = Path(output_file)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    output_dir_path = Path(output_dir) if output_dir else None
    if output_dir_path is not None:
        output_dir_path.mkdir(parents=True, exist_ok=True)

    tasks = []
    excluded_unprofitable = 0
    for _, row in df_ensemble.iterrows():
        sym = str(row[sym_col]).strip()
        gen = str(row[gen_col]).strip()
        fil = str(row[fil_col]).strip()
        if not sym or gen.lower() in ("n/a", "nan", "") or fil.lower() in ("n/a", "nan", ""):
            continue
        is_profitable, profit_factor, net_pnl = extract_symbol_metrics_after_fees(row, col_map)
        if not is_profitable:
            excluded_unprofitable += 1
            if output_dir_path is not None:
                stale_csv = output_dir_path / f"{sym}.csv"
                if stale_csv.is_file():
                    try:
                        stale_csv.unlink()
                    except OSError:
                        pass
            continue
        csv_path = resolved_input_dir / gen / fil / f"{sym}.csv"
        tasks.append((sym, gen, fil, csv_path, output_dir_path, profit_factor, net_pnl))

    n_workers = int(workers) if workers and workers > 0 else cpu_count()
    if excluded_unprofitable > 0:
        print(
            f"Excluded {excluded_unprofitable} unprofitable symbol(s) after fees "
            f"(kept {len(tasks)}/{len(tasks) + excluded_unprofitable} profitable symbols)."
        )
    print(
        f"Evaluating signal accuracy for {len(tasks)} profitable symbols from '{ensemble_output}' "
        f"using {n_workers} CPU cores..."
    )

    with Pool(n_workers) as pool:
        summaries = pool.map(evaluate_symbol_task, tasks)

    valid_records = []
    error_count = 0
    for res in summaries:
        if res is None:
            continue
        if "error" in res:
            error_count += 1
            if error_count <= 5:
                print(res["error"])
        else:
            valid_records.append(res)

    if error_count > 5:
        print(f"... and {error_count - 5} more files with errors/missing.")

    if not valid_records:
        print("No valid data processed.")
        return

    df_results = pd.DataFrame(valid_records)

    # Sort results according to --sort and --sort-order
    sort_col_map = {
        "net-pl": "Net P/L",
        "pl": "Net P/L",
        "profit-factor": "Profit Factor",
        "timestamp": "timestamp",
    }
    sort_col = sort_col_map.get(sort, "Net P/L")
    is_ascending = (str(sort_order).strip().lower() == "asc")
    if sort_col == "timestamp":
        df_results["_ts_sort"] = pd.to_datetime(df_results["timestamp"], errors="coerce")
        df_results = df_results.sort_values(
            by=["_ts_sort", "Net P/L"],
            ascending=[is_ascending, False],
            na_position="last",
        ).drop(columns=["_ts_sort"]).reset_index(drop=True)
    else:
        df_results = df_results.sort_values(
            by=[sort_col],
            ascending=[is_ascending],
            na_position="last",
        ).reset_index(drop=True)

    df_results.to_csv(output_path, index=False)

    print(f"Saved {len(valid_records)} records to {output_file}")
    if output_dir_path is not None:
        print(f"Saved {len(valid_records)} individual ticker signal CSV files to {output_dir_path}")
    df_preview = df_results.head(20).copy()
    if "timestamp" in df_preview.columns and not df_preview.empty:
        max_ts_len = max(int(df_preview["timestamp"].astype(str).map(len).max()), len("timestamp"))
        df_preview = df_preview.rename(columns={"timestamp": "timestamp".ljust(max_ts_len)})
    print(df_preview.to_string(index=False))


def parse_args():
    parser = argparse.ArgumentParser(
        description="Evaluate Signal Accuracy for the Best (Generator, Filter) model of each symbol from an ensemble output."
    )
    parser.add_argument(
        "ensemble_output",
        metavar="ensemble-output",
        help="Path to ensemble output CSV file containing Symbol, Best Generator, and Best Filter (usually results/ensemble.csv)."
    )
    parser.add_argument(
        "input_dir",
        metavar="input-dir",        
        help="Input directory containing <generator>/<filter>/<symbol>.csv files (usually results/ensemble)."
    )
    parser.add_argument(
        "output_file",
        metavar="output-file",
        help="Destination path for the signal accuracy results CSV (usually results/signal-accuracy.csv)."
    )        
    parser.add_argument(
        "output_dir",
        metavar="output-dir",
        help="Destination path for for signal files --one per ticker-- (usually results/signals)."
    )    
    parser.add_argument(
        "--workers",
        type=int,
        default=None,
        help="Number of parallel worker processes (default: all CPUs)."
    )
    parser.add_argument(
        "--sort",
        choices=["net-pl", "pl", "profit-factor", "timestamp"],
        default="net-pl",
        help="Field to sort results by ('net-pl'/'pl', 'profit-factor', or 'timestamp', default: net-pl).",
    )
    parser.add_argument(
        "--sort-order",
        choices=["asc", "desc"],
        default="desc",
        help="Sort order for the field specified by --sort ('asc' or 'desc', default: desc).",
    )
    return parser.parse_args()


if __name__ == '__main__': # python3 toolchain/signal-accuracy.py results/ensemble.csv results/ensemble results/signal-accuracy.csv results/signals --sort net-pl --sort-order desc
    args = parse_args()
    process_signal_accuracy(
        ensemble_output=args.ensemble_output,
        output_file=args.output_file,
        input_dir=args.input_dir,
        output_dir=args.output_dir,
        workers=args.workers,
        sort=args.sort,
        sort_order=args.sort_order,
    )

# μ: average of log return at time $t-1$
# σ: standard deviation of log return at time $t-1$
# signal: signal generated after last bar at time $t$ (after session ends) was closed but before session $t+1$ opens.
# r: log return at time $t$
# x_min: Nearest lower low counting backwars from $t-1$ inclusive
# x_max: Nearest higher high countind backwards from $t-1$ inclusive
# window_size: Expiration timeout counting from $t+1$.
# signal: Predicted direction for `close` staring from $t+1$ inclusive.

# https://dtrader.deriv.com/?chart_type=area&interval=1t&symbol=1HZ100V&trade_type=rise_fall
