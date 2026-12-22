
import argparse
import csv
import datetime
import importlib.util
import math
import os
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_DOWN
from multiprocessing import Pool, cpu_count
from pathlib import Path

from alpaca.data.historical import OptionHistoricalDataClient
from alpaca.data.requests import OptionLatestQuoteRequest
from alpaca.trading.client import TradingClient
from alpaca.trading.enums import (
    AssetStatus,
    ContractType,
    OrderClass,
    OrderSide,
    OrderType,
    QueryOrderStatus,
    TimeInForce,
)
from alpaca.trading.requests import (
    GetOptionContractsRequest,
    GetOrdersRequest,
    LimitOrderRequest,
    MarketOrderRequest,
    StopLossRequest,
    TakeProfitRequest,
)


SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent

DEFAULT_ENSEMBLE_DIR = str(REPO_ROOT / "results" / "ensemble")
DEFAULT_REPORT_CSV = str(REPO_ROOT / "results" / "trading.csv")
DEFAULT_RISK_PCT = 0.01            # 1.0% equity risk per trade at SL
DEFAULT_MAX_BATCH_RISK_PCT = 0.03  # 3.0% max cumulative equity risk per batch at SL
DEFAULT_MAX_PER_SECTOR = 1         # Max orders per GICS sector per diversified batch
DEFAULT_MAX_POSITION_PCT = 0.05    # 5.0% max notional cap per position (portfolio-backtest sizing)
DEFAULT_MAX_CONCURRENT = 20        # Maximum concurrent open positions
DEFAULT_MAX_LEVERAGE = 4           # Maximum margin leverage cap
ALPACA_MIN_MARGINABLE_PRICE = 5.0  # Under $5.00 leverage capped at 1x

KNOWN_NOTIFY_HEADERS = (
    "Symbol",
    "Timestamp",
    "Generator",
    "Filter",
    "Signal",
    "Reason",
    "Profile",
    "Entry Plan",
    "Close ($)",
    "Pullback ($)",
    "TP ($)",
    "SL ($)",
    "R/R",
    "Leverage",
    "Tau (Bars)",
    "Horizon (Bars)",
    "Whipsaw (%)",
    "Win MAE (%)",
    "μ (%)",
    "σ (%)",
    "δ ($)",
    "R^2",
    "PredRet (%)",
    "Weyl",
    "Nu",
    "Drift",
    "Hist Win (%)",
    "Hist PF",
    "Hist DD (%)",
    "Hist Ret (%)",
)

_ENTRY_PLAN_STAGED_RE = re.compile(
    r"(?P<core>\d+)\s*%\s*MKT\s*\+\s*(?P<pb>\d+)\s*%\s*LMT@(?P<price>[0-9]+(?:\.[0-9]+)?)"
    r"(?:\s*\(TTL=(?P<ttl>\d+)d\))?",
    re.IGNORECASE,
)


def str_to_bool(value):
    if isinstance(value, bool):
        return value
    lowered = str(value).strip().lower()
    if lowered in ("true", "1", "yes", "y", "on"):
        return True
    if lowered in ("false", "0", "no", "n", "off"):
        return False
    raise argparse.ArgumentTypeError("must be a boolean (true/false)")


def positive_price(value):
    try:
        price = Decimal(value)
    except InvalidOperation as exc:
        raise argparse.ArgumentTypeError("must be a number") from exc
    if not price.is_finite() or price <= 0:
        raise argparse.ArgumentTypeError("must be a finite number greater than zero")
    return price


def truncate_to_cent(price):
    return price.quantize(Decimal("0.01"), rounding=ROUND_DOWN)


def verify_equity_liquidity_and_borrow(
    client: TradingClient,
    symbol: str,
    direction: str,
    allow_htb: bool = False,
):
    """
    Safeguard 1: Verify the equity asset is active/tradable and, for SELL (short) orders,
    confirm it is shortable and Easy-to-Borrow (ETB) before submitting.
    """
    asset = client.get_asset(symbol.upper())
    if not getattr(asset, "tradable", False):
        raise RuntimeError(f"Asset {symbol.upper()} is not tradable on Alpaca.")

    if direction == "SELL":
        if not getattr(asset, "shortable", False):
            raise RuntimeError(
                f"Liquidity/Borrow check failed: {symbol.upper()} is not shortable on Alpaca."
            )
        if not getattr(asset, "easy_to_borrow", False) and not allow_htb:
            raise RuntimeError(
                f"Liquidity/Borrow check failed: {symbol.upper()} is Hard-to-Borrow (not easy_to_borrow). "
                f"Pass --allow-htb to override."
            )


def find_protective_option_contract(
    client: TradingClient,
    symbol: str,
    direction: str,
    take_profit: float,
    stop_loss: float,
    option_qty: int = 1,
    target_dte: int = 21,
    min_open_interest: int = 10,
):
    """
    Safeguard 2: Find the best active, tradable protective option contract while filtering
    and ranking by open_interest so thinly traded contracts are avoided:
    - BUY (long stock)   -> Protective PUT with strike <= stop_loss
    - SELL (short stock) -> Protective CALL with strike >= stop_loss
    """
    option_type = ContractType.PUT if direction == "BUY" else ContractType.CALL
    today = datetime.date.today()
    required_oi = max(min_open_interest, option_qty * 2)

    primary_min_dte = max(1, target_dte - 14)
    primary_max_dte = max(45, target_dte + 25)
    windows = [
        (
            today + datetime.timedelta(days=primary_min_dte),
            today + datetime.timedelta(days=primary_max_dte),
        ),
        (
            today + datetime.timedelta(days=1),
            today + datetime.timedelta(days=max(90, target_dte + 30)),
        ),
    ]

    contracts = []
    for exp_gte, exp_lte in windows:
        req = GetOptionContractsRequest(
            underlying_symbols=[symbol.upper()],
            status=AssetStatus.ACTIVE,
            type=option_type,
            expiration_date_gte=exp_gte,
            expiration_date_lte=exp_lte,
            limit=1000,
        )
        resp = client.get_option_contracts(req)
        raw_list = (
            resp.option_contracts
            if hasattr(resp, "option_contracts") and resp.option_contracts
            else (resp.get("option_contracts", []) if isinstance(resp, dict) else [])
        )
        contracts = [c for c in raw_list if getattr(c, "tradable", True)]
        if contracts:
            break

    if not contracts:
        return None

    def score_contract(contract):
        strike = float(contract.strike_price)
        exp_date = contract.expiration_date
        if isinstance(exp_date, str):
            exp_date = datetime.date.fromisoformat(exp_date[:10])
        dte = (exp_date - today).days
        raw_oi = getattr(contract, "open_interest", None)
        oi = int(float(raw_oi)) if raw_oi is not None else 0

        # Prefer strikes at or just beyond stop_loss for cheaper gap insurance
        if direction == "SELL":
            beyond_sl = 0 if (strike >= stop_loss) else 1
        else:
            beyond_sl = 0 if (strike <= stop_loss) else 1

        # Prefer contracts meeting minimum open interest threshold
        low_oi_penalty = 0 if (oi >= required_oi) else 1
        strike_dist = round(abs(strike - stop_loss), 4)
        dte_dist = abs(dte - target_dte)
        return (beyond_sl, low_oi_penalty, strike_dist, dte_dist, -oi)

    contracts.sort(key=score_contract)
    return contracts[0]


def compute_protective_option_limit_price(
    api_key: str,
    secret_key: str,
    contract,
    take_profit: float,
    stop_loss: float,
) -> float:
    """
    Safeguard 3: Always compute a capped LIMIT price for the option leg using live/latest
    NBBO quotes (with fallback to contract close_price) so wide option spreads are never
    swept with a MARKET order.
    """
    bid_px = 0.0
    ask_px = 0.0
    try:
        opt_data_client = OptionHistoricalDataClient(api_key, secret_key)
        quotes = opt_data_client.get_option_latest_quote(
            OptionLatestQuoteRequest(symbol_or_symbols=contract.symbol)
        )
        quote = quotes.get(contract.symbol) if isinstance(quotes, dict) else None
        if quote is not None:
            bid_px = float(getattr(quote, "bid_price", 0.0) or 0.0)
            ask_px = float(getattr(quote, "ask_price", 0.0) or 0.0)
    except Exception:
        pass

    close_raw = getattr(contract, "close_price", None)
    close_px = float(close_raw) if (close_raw is not None and float(close_raw) > 0) else 0.0

    # Cap maximum acceptable premium at 40% of the equity TP-to-SL band so TP stays net-positive
    band_cap = max(0.05, round(abs(take_profit - stop_loss) * 0.40, 2))

    if ask_px > 0.0:
        if bid_px > 0.0:
            mid_px = 0.5 * (bid_px + ask_px)
            spread_pct = (ask_px - bid_px) / ask_px
            if spread_pct > 0.35:
                print(
                    f"Liquidity note: Wide option spread on {contract.symbol} "
                    f"(bid=${bid_px:.2f}, ask=${ask_px:.2f}, spread={spread_pct*100:.1f}%); "
                    f"capping limit price near mid."
                )
            raw_limit = min(ask_px, mid_px * 1.15)
        else:
            raw_limit = ask_px
        return max(0.05, round(min(raw_limit, band_cap), 2))

    if close_px > 0.0:
        return max(0.05, round(min(close_px * 1.05, band_cap), 2))

    return max(0.05, round(band_cap * 0.50, 2))


def _parse_float(value, default=None):
    if value is None:
        return default
    cleaned = str(value).replace("$", "").replace(",", "").replace("%", "").strip()
    if not cleaned:
        return default
    try:
        num = float(cleaned)
        return num if math.isfinite(num) else default
    except ValueError:
        return default


def _parse_leverage(value, max_leverage: int = DEFAULT_MAX_LEVERAGE) -> int:
    if value is None:
        return 1
    cleaned = str(value).strip().lower().rstrip("x").strip()
    try:
        lev = int(round(float(cleaned)))
    except ValueError:
        lev = 1
    return max(1, min(lev, max_leverage))


def parse_entry_plan(entry_plan: str, fallback_pullback=None) -> dict:
    """
    Parse Entry Plan strings from trading.py / ensemble.py:
      - '85% MKT + 15% LMT@79.30 (TTL=2d)'
      - '82% MKT + 18% LMT@79.30 (TTL=2d)'
      - '85% MKT + 15% LMT@79.30'
      - '100% MKT' / '100% MKT (MID-PROBE)'
    """
    plan_str = str(entry_plan or "100% MKT").strip()
    m = _ENTRY_PLAN_STAGED_RE.search(plan_str)
    if m:
        core_pct = int(m.group("core"))
        pb_pct = int(m.group("pb"))
        pb_price = float(m.group("price"))
        ttl = int(m.group("ttl")) if m.group("ttl") else 2
        if pb_pct > 0 and core_pct > 0 and pb_price > 0.0:
            return {
                "staged": True,
                "core_frac": core_pct / 100.0,
                "pb_frac": pb_pct / 100.0,
                "pb_price": pb_price,
                "ttl": max(1, ttl),
            }
    return {
        "staged": False,
        "core_frac": 1.0,
        "pb_frac": 0.0,
        "pb_price": _parse_float(fallback_pullback, None),
        "ttl": 0,
    }


def _extract_header_spans(header_line: str):
    """
    Match known right-aligned pandas to_string(index=False) column headers and return
    [(col_name, end_col_idx), ...] sorted left-to-right.
    """
    spans = []
    pos = 0
    remaining = header_line.rstrip("\r\n")
    # Match longest header first at each search position so prefixes don't collide
    ordered_headers = sorted(KNOWN_NOTIFY_HEADERS, key=len, reverse=True)
    while pos < len(remaining):
        while pos < len(remaining) and remaining[pos] == " ":
            pos += 1
        if pos >= len(remaining):
            break
        matched = None
        for col in ordered_headers:
            if remaining.startswith(col, pos):
                end_pos = pos + len(col)
                if end_pos == len(remaining) or remaining[end_pos] == " ":
                    matched = (col, end_pos)
                    break
        if matched is None:
            # Unknown column token: advance to next double-space or single-space boundary
            next_sp = remaining.find(" ", pos)
            if next_sp == -1:
                spans.append((remaining[pos:], len(remaining)))
                break
            spans.append((remaining[pos:next_sp], next_sp))
            pos = next_sp + 1
        else:
            spans.append(matched)
            pos = matched[1]
    return spans


def parse_notify_today_text(text: str) -> list:
    """
    Parse the stdout table produced by:
      - trading.py ... --notify-today
      - ensemble.py ... --notify-today
    Handles spaces inside Timestamp, Signal ('BUY (LONG)'), and Entry Plan
    ('85% MKT + 15% LMT@79.30 (TTL=2d)') using right-aligned pandas column boundaries.
    """
    lines = text.splitlines()
    header_idx = None
    header_spans = None

    for idx, line in enumerate(lines):
        if "Symbol" in line and "TP ($)" in line and "SL ($)" in line and "Signal" in line:
            spans = _extract_header_spans(line)
            col_names = {c for c, _ in spans}
            if {"Symbol", "Signal", "TP ($)", "SL ($)"}.issubset(col_names):
                header_idx = idx
                header_spans = spans
                break

    if header_idx is None or not header_spans:
        return []

    records = []
    for line in lines[header_idx + 1:]:
        stripped = line.strip()
        if not stripped:
            if records:
                break
            continue
        if stripped.startswith("====") or stripped.startswith("[INFO]"):
            break

        rec = {}
        prev_end = 0
        for col_name, col_end in header_spans:
            val = line[prev_end:col_end].strip() if prev_end < len(line) else ""
            rec[col_name] = val
            prev_end = col_end
        if len(line) > prev_end and header_spans:
            # Capture trailing characters if last numeric column overflowed slightly
            last_col = header_spans[-1][0]
            tail = line[prev_end:].strip()
            if tail:
                rec[last_col] = (rec[last_col] + " " + tail).strip() if rec[last_col] else tail

        sym = rec.get("Symbol", "").strip().upper()
        sig_raw = rec.get("Signal", "").strip().upper()
        if not sym or not ("BUY" in sig_raw or "SELL" in sig_raw):
            continue
        records.append(rec)

    return records


def _load_module(module_name: str, file_path: Path):
    spec = importlib.util.spec_from_file_location(module_name, str(file_path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _scan_single_symbol_today_trading(task_tuple):
    sym, entries, transform_mode, probe_profile, risk_mult, enable_mid_probe = task_tuple
    if str(SCRIPT_DIR) not in sys.path:
        sys.path.insert(0, str(SCRIPT_DIR))
    import trading as trd

    base_df, signals_by_bar = trd.load_symbol_ensemble_data(entries, transform_mode=transform_mode)
    if base_df is None or not signals_by_bar:
        return None
    return trd.extract_today_signal_from_loaded(
        sym,
        base_df,
        signals_by_bar,
        probe_profile=probe_profile,
        stream_stats=None,
        risk_mult=risk_mult,
        pending_mid_probes=None,
        enable_mid_probe=enable_mid_probe,
    )


def _scan_single_symbol_today_ensemble(task_tuple):
    sym, entries, transform_mode = task_tuple
    if str(SCRIPT_DIR) not in sys.path:
        sys.path.insert(0, str(SCRIPT_DIR))
    import ensemble as ens

    base_df, signals_by_bar = ens.load_symbol_ensemble_data(entries, transform_mode=transform_mode)
    if base_df is None or not signals_by_bar:
        return None
    return ens.extract_today_signal_from_loaded(sym, base_df, signals_by_bar)


def scan_today_signals_directly(
    ensemble_dir: str,
    report_csv: str,
    source: str = "auto",
    transform_mode: str = "continuous",
) -> list:
    """
    Directly scan results/ensemble + results/trading.csv (or ensemble.csv) for today's
    active signals across tickers with strictly positive Return (%) (Hist Ret (%) > 0).
    """
    import pandas as pd

    report_path = Path(report_csv)
    if not report_path.is_file():
        raise FileNotFoundError(f"Report CSV not found: {report_csv}")

    df_report = pd.read_csv(report_path)
    if df_report.empty or "Symbol" not in df_report.columns or "Return (%)" not in df_report.columns:
        return []

    df_report["Return (%)"] = pd.to_numeric(df_report["Return (%)"], errors="coerce")
    df_pos = df_report[df_report["Return (%)"] > 0.0].copy()
    if df_pos.empty:
        return []

    report_map = {str(row["Symbol"]).strip().upper(): row for _, row in df_pos.iterrows()}

    eff_source = source
    if eff_source == "auto":
        eff_source = "ensemble" if report_path.name.lower() == "ensemble.csv" else "trading"

    if str(SCRIPT_DIR) not in sys.path:
        sys.path.insert(0, str(SCRIPT_DIR))

    ensemble_path = Path(ensemble_dir)
    if not ensemble_path.is_dir():
        raise NotADirectoryError(f"Ensemble directory not found: {ensemble_dir}")

    if eff_source == "ensemble":
        ens = _load_module("ensemble", SCRIPT_DIR / "ensemble.py")
        symbol_map = ens.discover_symbol_files(ensemble_path)
        tasks = [
            (sym, entries, transform_mode)
            for sym, entries in sorted(symbol_map.items())
            if sym.upper() in report_map
        ]
        if not tasks:
            return []
        print(
            f"Scanning {len(tasks)} positive-return symbols in {ensemble_dir} "
            f"(source=ensemble, mode={transform_mode}) for today's active signals..."
        )
        with Pool(cpu_count()) as pool:
            raw_signals = [r for r in pool.map(_scan_single_symbol_today_ensemble, tasks) if r is not None]
    else:
        trd = _load_module("trading", SCRIPT_DIR / "trading.py")
        symbol_map = trd.discover_symbol_files(ensemble_path)
        tasks = []
        for sym, entries in sorted(symbol_map.items()):
            perf = report_map.get(sym.upper())
            if perf is None:
                continue
            prof_name = str(perf.get("Probe Profile", "STANDARD")).strip().upper()
            whip = _parse_float(perf.get("Whipsaw (%)"), 0.0) or 0.0
            wmae = _parse_float(perf.get("Win MAE (%)"), 0.0) or 0.0
            if prof_name == "STOP-HUNTER":
                probe_profile = {
                    "profile": "STOP-HUNTER",
                    "beta_sl": trd.STOP_HUNTER_SL_CUSHION_FRAC,
                    "kappa_max": trd.REVERSAL_MAX_OVERSHOOT_SL_RATIO,
                    "w_pb": trd.STOP_HUNTER_PULLBACK_WEIGHT,
                    "eta_lim": trd.REVERSAL_PULLBACK_LIMIT_FRAC,
                    "whipsaw_pct": round(whip, 1),
                    "win_mae_pct": round(wmae, 1),
                }
            elif prof_name == "CLEAN-INFLECT":
                probe_profile = {
                    "profile": "CLEAN-INFLECT",
                    "beta_sl": trd.REVERSAL_SL_CUSHION_FRAC,
                    "kappa_max": trd.REVERSAL_MAX_OVERSHOOT_SL_RATIO,
                    "w_pb": 0.0,
                    "eta_lim": trd.REVERSAL_PULLBACK_LIMIT_FRAC,
                    "whipsaw_pct": round(whip, 1),
                    "win_mae_pct": round(wmae, 1),
                }
            else:
                probe_profile = {
                    "profile": "STANDARD",
                    "beta_sl": trd.REVERSAL_SL_CUSHION_FRAC,
                    "kappa_max": trd.REVERSAL_MAX_OVERSHOOT_SL_RATIO,
                    "w_pb": trd.REVERSAL_PULLBACK_TRANCHE_WEIGHT,
                    "eta_lim": trd.REVERSAL_PULLBACK_LIMIT_FRAC,
                    "whipsaw_pct": round(whip, 1),
                    "win_mae_pct": round(wmae, 1),
                }
            hist_evals = int(_parse_float(perf.get("Evaluations"), 0) or 0)
            hist_pf = _parse_float(perf.get("Profit Factor"), 1.0) or 1.0
            if hist_evals >= trd.HIGH_CONVICTION_MIN_EVALS and hist_pf >= trd.HIGH_CONVICTION_PF:
                risk_mult = trd.HIGH_CONVICTION_RISK_MULT
            elif hist_evals >= trd.PROVEN_CONVICTION_MIN_EVALS and hist_pf >= trd.PROVEN_CONVICTION_PF:
                risk_mult = trd.PROVEN_CONVICTION_RISK_MULT
            else:
                risk_mult = 1.0
            tasks.append((sym, entries, transform_mode, probe_profile, risk_mult, False))

        if not tasks:
            return []
        print(
            f"Scanning {len(tasks)} positive-return symbols in {ensemble_dir} "
            f"(source=trading, mode={transform_mode}) for today's active signals..."
        )
        with Pool(cpu_count()) as pool:
            raw_signals = [r for r in pool.map(_scan_single_symbol_today_trading, tasks) if r is not None]

    enriched = []
    for rec in raw_signals:
        perf = report_map.get(str(rec.get("Symbol", "")).strip().upper())
        if perf is None:
            continue
        rec = dict(rec)
        rec["Hist Win (%)"] = _parse_float(perf.get("Win Rate (%)"), 0.0)
        rec["Hist PF"] = _parse_float(perf.get("Profit Factor"), 0.0)
        rec["Hist DD (%)"] = _parse_float(perf.get("Max Drawdown (%)"), 0.0)
        rec["Hist Ret (%)"] = _parse_float(perf.get("Return (%)"), 0.0)
        enriched.append(rec)

    return enriched


def compute_order_shares(
    equity: float,
    entry_ref: float,
    stop_loss: float,
    leverage: int,
    risk_pct: float = DEFAULT_RISK_PCT,
    max_position_pct: float = DEFAULT_MAX_POSITION_PCT,
) -> int:
    """
    Portfolio-backtest sizing: 1% equity risk at SL (scaled by leverage, capped at 1x below $5),
    strictly capped at max_position_pct (5%) of account equity per position.
    """
    if equity <= 0.0 or entry_ref <= 0.0:
        return 0
    sl_dist = abs(entry_ref - stop_loss)
    if sl_dist <= 0.0:
        return 0
    eff_lev = 1 if entry_ref < ALPACA_MIN_MARGINABLE_PRICE else max(1, int(leverage))
    risk_budget = equity * risk_pct * eff_lev
    desired_shares = risk_budget / sl_dist
    max_shares_by_cap = (equity * max_position_pct) / entry_ref
    return int(math.floor(min(desired_shares, max_shares_by_cap)))


def submit_protective_option_leg(
    client: TradingClient,
    api_key: str,
    secret_key: str,
    symbol: str,
    direction: str,
    quantity: int,
    take_profit: float,
    stop_loss: float,
    option_dte: int,
    min_open_interest: int,
    dry_run: bool = False,
):
    est_option_qty = max(1, round(quantity / 100))
    contract = find_protective_option_contract(
        client=client,
        symbol=symbol.upper(),
        direction=direction,
        take_profit=take_profit,
        stop_loss=stop_loss,
        option_qty=est_option_qty,
        target_dte=option_dte,
        min_open_interest=min_open_interest,
    )
    if contract is None:
        print(f"Warning: No active tradable protective option found for {symbol.upper()}.")
        return

    contract_size = int(float(getattr(contract, "size", 100) or 100))
    option_qty = max(1, round(quantity / contract_size))
    raw_oi = getattr(contract, "open_interest", None)
    oi = int(float(raw_oi)) if raw_oi is not None else 0
    required_oi = max(min_open_interest, option_qty * 2)
    if oi < required_oi:
        print(
            f"Liquidity warning: {contract.symbol} open_interest={oi} is below "
            f"recommended threshold ({required_oi}) for {option_qty} contracts."
        )

    limit_px = compute_protective_option_limit_price(
        api_key=api_key,
        secret_key=secret_key,
        contract=contract,
        take_profit=take_profit,
        stop_loss=stop_loss,
    )
    if dry_run:
        print(
            f"  [DRY-RUN] Protective {contract.type.value.upper()} option LIMIT: "
            f"{contract.symbol} x{option_qty} @ limit=${limit_px:.2f} "
            f"(strike=${float(contract.strike_price):.2f}, exp={contract.expiration_date}, OI={oi})"
        )
        return

    option_order = LimitOrderRequest(
        symbol=contract.symbol,
        qty=option_qty,
        side=OrderSide.BUY,
        type=OrderType.LIMIT,
        time_in_force=TimeInForce.DAY,
        limit_price=limit_px,
    )
    submitted_option = client.submit_order(order_data=option_order)
    print(
        f"Protective {contract.type.value.upper()} option LIMIT order submitted: "
        f"{contract.symbol} x{option_qty} @ limit=${limit_px:.2f} "
        f"(strike=${float(contract.strike_price):.2f}, exp={contract.expiration_date}, OI={oi}) -> "
        f"{submitted_option.id} ({submitted_option.status})"
    )


def place_orders_from_orders_csv(args):
    """
    Funnel viable (Feasible == 'YES') orders from portfolio-backtest.py --emit-today-orders
    (results/today-orders.csv) into Alpaca bracket orders in a sector-diversified batch:
      - Strict per-order SL risk cap: <= --risk-pct (default 1.0% of live equity)
      - Strict total batch SL risk cap: <= --max-batch-risk-pct (default 3.0% of live equity)
      - Sector diversification: round-robin across GICS sectors (max --max-per-sector per sector)
      - Skips symbols already open/pending on Alpaca (unless --allow-duplicate)
    """
    csv_path = Path(args.orders_csv)
    if not csv_path.is_file():
        print(f"Error: orders CSV not found: {csv_path}", file=sys.stderr)
        sys.exit(1)

    with open(csv_path, "r", encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))

    viable = [r for r in rows if str(r.get("Feasible", "")).strip().upper() == "YES"]
    if not viable:
        print(f"[INFO] No Feasible='YES' orders found in {csv_path} ({len(rows)} total rows). No orders placed.")
        return

    api_key = os.environ.get("ALPACA_API_KEY") or os.environ.get("APCA_API_KEY_ID")
    secret_key = os.environ.get("ALPACA_API_SECRET") or os.environ.get("APCA_API_SECRET_KEY")
    client = None
    equity = float(args.capital)
    open_syms = set()
    open_position_count = 0

    if api_key and secret_key:
        try:
            client = TradingClient(api_key, secret_key, paper=True)
            account = client.get_account()
            equity = float(account.equity)
            positions = client.get_all_positions()
            open_position_count = len(positions)
            open_syms.update(str(p.symbol).upper() for p in positions)
            open_orders = client.get_orders(GetOrdersRequest(status=QueryOrderStatus.OPEN))
            open_syms.update(str(o.symbol).upper() for o in open_orders)
        except Exception as err:
            if not args.dry_run:
                print(f"Error connecting to Alpaca paper account: {err}", file=sys.stderr)
                sys.exit(1)
            print(
                f"[WARN] Could not query live Alpaca account in --dry-run ({err}); "
                f"using fallback capital=${equity:,.2f}."
            )
            client = None
    else:
        if not args.dry_run:
            print("Error: ALPACA_API_KEY and ALPACA_API_SECRET environment variables are required.", file=sys.stderr)
            sys.exit(1)
        print(f"[INFO] ALPACA API credentials not set; --dry-run using fallback capital=${equity:,.2f}.")

    max_order_risk_dollars = equity * float(args.risk_pct)
    max_batch_risk_dollars = equity * float(args.max_batch_risk_pct)
    max_pos_notional = equity * float(args.max_position_pct)
    max_per_sector = max(1, int(args.max_per_sector))

    # Group viable orders by GICS sector (preserving Rank order within each sector)
    # and interleave round-robin across sectors so the batch is maximally diversified.
    by_sector = {}
    sector_order = []
    for rec in viable:
        sym = str(rec.get("Symbol", "")).strip().upper()
        if not sym:
            continue
        if sym in open_syms and not args.allow_duplicate:
            continue
        sec = str(rec.get("Sector", "")).strip() or "UNMAPPED"
        if sec not in by_sector:
            by_sector[sec] = []
            sector_order.append(sec)
        by_sector[sec].append(rec)

    diversified_queue = []
    for round_idx in range(max_per_sector):
        for sec in sector_order:
            if round_idx < len(by_sector[sec]):
                diversified_queue.append(by_sector[sec][round_idx])

    mode_label = "DRY-RUN" if args.dry_run else "PAPER LIVE"
    print("=" * 115)
    print(f"  ALPACA DIVERSIFIED --orders-csv EXECUTOR [{mode_label}] (source: {csv_path})")
    print(
        f"  Account Equity: ${equity:,.2f} | Max Order Risk: {args.risk_pct*100:.2f}% (${max_order_risk_dollars:,.2f}) | "
        f"Max Batch Risk: {args.max_batch_risk_pct*100:.2f}% (${max_batch_risk_dollars:,.2f}) | "
        f"Max/Sector: {max_per_sector} | Open: {open_position_count}/{args.max_concurrent}"
    )
    print(f"  Viable Feasible='YES' pool: {len(viable)} rows across {len(sector_order)} sector(s) -> {len(diversified_queue)} diversified candidates")
    print("=" * 115)

    available_slots = max(0, args.max_concurrent - open_position_count)
    if available_slots == 0 and not args.allow_duplicate:
        print(f"[INFO] Portfolio already at max concurrent positions ({open_position_count}/{args.max_concurrent}).")
        return

    placed_count = 0
    skipped_count = 0
    batch_risk_used = 0.0
    batch_notional_used = 0.0
    sectors_used = {}

    for rec in diversified_queue:
        if placed_count >= available_slots:
            print(f"[INFO] Reached max concurrent position cap ({args.max_concurrent}); stopping batch.")
            break
        remaining_batch_risk = max_batch_risk_dollars - batch_risk_used
        if remaining_batch_risk <= 1.0:
            print(f"[INFO] Reached max batch risk cap ({args.max_batch_risk_pct*100:.2f}% = ${max_batch_risk_dollars:,.2f}); stopping batch.")
            break

        sym = str(rec.get("Symbol", "")).strip().upper()
        direction = str(rec.get("Side", "")).strip().upper()
        sec = str(rec.get("Sector", "")).strip() or "UNMAPPED"
        sleeve = str(rec.get("Sleeve", "")).strip() or "PDE"
        if direction not in ("BUY", "SELL"):
            skipped_count += 1
            continue
        if sectors_used.get(sec, 0) >= max_per_sector:
            continue

        live_px = _parse_float(rec.get("LivePx ($)"), None)
        collar_px = _parse_float(rec.get("LimitCollar ($)"), None)
        ref_px = _parse_float(rec.get("RefClose ($)"), None)
        tp_val = _parse_float(rec.get("TP ($)"), None)
        sl_val = _parse_float(rec.get("SL ($)"), None)
        entry_px = live_px if (live_px is not None and live_px > 0.0) else (collar_px or ref_px)
        limit_px = collar_px if (collar_px is not None and collar_px > 0.0) else entry_px

        if not entry_px or not limit_px or not tp_val or not sl_val:
            skipped_count += 1
            continue

        tp_dec = truncate_to_cent(Decimal(str(tp_val)))
        sl_dec = truncate_to_cent(Decimal(str(sl_val)))
        lmt_dec = truncate_to_cent(Decimal(str(limit_px)))
        if (direction == "BUY" and not (sl_dec < lmt_dec < tp_dec)) or (
            direction == "SELL" and not (tp_dec < lmt_dec < sl_dec)
        ):
            print(f"[SKIP] {sym}: invalid bracket geometry (LMT=${lmt_dec}, TP=${tp_dec}, SL=${sl_dec}).")
            skipped_count += 1
            continue

        # Size strictly within <= 1% order risk, <= remaining 3% batch risk, and <= max-position-pct notional
        sl_dist = abs(float(lmt_dec) - float(sl_dec))
        if sl_dist <= 0.01:
            skipped_count += 1
            continue
        allowed_risk = min(max_order_risk_dollars, remaining_batch_risk)
        qty_risk = int(math.floor(allowed_risk / sl_dist))
        qty_notional = int(math.floor(max_pos_notional / float(lmt_dec)))
        qty = min(qty_risk, qty_notional)
        if qty < 1:
            print(
                f"[SKIP] {sym} ({sec}): 1 share risk=${sl_dist:.2f} / price=${float(lmt_dec):.2f} exceeds "
                f"remaining budget (risk<=${allowed_risk:.2f}, notional<=${max_pos_notional:.2f})."
            )
            skipped_count += 1
            continue

        order_risk = qty * sl_dist
        order_notional = qty * float(lmt_dec)
        if batch_risk_used + order_risk > max_batch_risk_dollars + 1e-6:
            skipped_count += 1
            continue

        if client is not None:
            try:
                verify_equity_liquidity_and_borrow(
                    client=client,
                    symbol=sym,
                    direction=direction,
                    allow_htb=args.allow_htb,
                )
            except Exception as err:
                print(f"[SKIP] {sym}: {err}")
                skipped_count += 1
                continue

        print(
            f"  [{direction}] {sym:<6s} ({sleeve:<8s} | {sec:<18s}) qty={qty:3d} @ LMT ${lmt_dec} "
            f"(Live=${entry_px:.2f}, TP=${tp_dec}, SL=${sl_dec}) | "
            f"Risk=${order_risk:6.2f} ({100.0*order_risk/equity:.2f}%) | "
            f"Notional=${order_notional:7.2f} ({100.0*order_notional/equity:.2f}%)"
        )

        if args.dry_run:
            batch_risk_used += order_risk
            batch_notional_used += order_notional
            sectors_used[sec] = sectors_used.get(sec, 0) + 1
            open_syms.add(sym)
            placed_count += 1
            continue

        try:
            order = LimitOrderRequest(
                symbol=sym,
                qty=qty,
                side=OrderSide(direction.lower()),
                type=OrderType.LIMIT,
                time_in_force=TimeInForce.DAY,
                limit_price=float(lmt_dec),
                order_class=OrderClass.BRACKET,
                take_profit=TakeProfitRequest(limit_price=float(tp_dec)),
                stop_loss=StopLossRequest(stop_price=float(sl_dec)),
            )
            sub = client.submit_order(order_data=order)
            print(f"    -> Submitted LMT bracket: {sub.id} ({sub.status})")
            batch_risk_used += order_risk
            batch_notional_used += order_notional
            sectors_used[sec] = sectors_used.get(sec, 0) + 1
            open_syms.add(sym)
            placed_count += 1
        except Exception as err:
            print(f"    [ERROR] Failed to submit {sym}: {err}", file=sys.stderr)
            skipped_count += 1

    print("-" * 115)
    print(
        f"  BATCH SUMMARY [{mode_label}]: {placed_count} order(s) across {len(sectors_used)} sector(s) | "
        f"Total Risk: ${batch_risk_used:,.2f} ({100.0*batch_risk_used/equity:.2f}% / {args.max_batch_risk_pct*100:.2f}% cap) | "
        f"Total Notional: ${batch_notional_used:,.2f} ({100.0*batch_notional_used/equity:.2f}%) | Skipped: {skipped_count}"
    )
    print("=" * 115)


def place_orders_from_notify_today(args):
    # 1. Auto-detect source: parse non-empty piped stdin if piped, else scan results/ensemble + report CSV
    piped_text = ""
    if not sys.stdin.isatty():
        piped_text = sys.stdin.read()

    if piped_text.strip():
        signals = parse_notify_today_text(piped_text)
        source_desc = "piped stdin"
    else:
        signals = scan_today_signals_directly(
            ensemble_dir=args.ensemble_dir,
            report_csv=args.report_csv,
            source=args.source,
            transform_mode=args.transform_mode,
        )
        source_desc = f"{args.ensemble_dir} + {args.report_csv}"

    if not signals:
        print(f"[INFO] No active signals found from {source_desc}. No orders placed.")
        return

    # Filter strictly to positive Hist Ret (%) when present and sort highest Hist Ret (%) first
    filtered = []
    for rec in signals:
        hist_ret = _parse_float(rec.get("Hist Ret (%)"), None)
        if hist_ret is not None and hist_ret <= 0.0:
            continue
        filtered.append(rec)

    if not filtered:
        print(f"[INFO] No active signals with positive Hist Ret (%) from {source_desc}. No orders placed.")
        return

    filtered.sort(
        key=lambda r: (
            _parse_float(r.get("Hist Ret (%)"), 0.0) or 0.0,
            _parse_float(r.get("Hist PF"), 0.0) or 0.0,
            _parse_float(r.get("R/R"), 0.0) or 0.0,
        ),
        reverse=True,
    )

    api_key = os.environ.get("ALPACA_API_KEY")
    secret_key = os.environ.get("ALPACA_API_SECRET")
    client = None
    equity = float(args.capital)
    open_syms = set()
    open_position_count = 0

    if api_key and secret_key:
        try:
            client = TradingClient(api_key, secret_key, paper=True)
            account = client.get_account()
            equity = float(account.equity)
            positions = client.get_all_positions()
            open_position_count = len(positions)
            open_syms.update(str(p.symbol).upper() for p in positions)
            open_orders = client.get_orders(GetOrdersRequest(status=QueryOrderStatus.OPEN))
            open_syms.update(str(o.symbol).upper() for o in open_orders)
        except Exception as err:
            if not args.dry_run:
                print(f"Error connecting to Alpaca paper account: {err}", file=sys.stderr)
                sys.exit(1)
            print(
                f"[WARN] Could not query live Alpaca account in --dry-run ({err}); "
                f"using fallback capital=${equity:,.2f}."
            )
            client = None
    else:
        if not args.dry_run:
            print("Error: ALPACA_API_KEY and ALPACA_API_SECRET environment variables are required.", file=sys.stderr)
            sys.exit(1)
        print(f"[INFO] ALPACA API credentials not set; --dry-run using fallback capital=${equity:,.2f}.")

    mode_label = "DRY-RUN" if args.dry_run else "PAPER LIVE"
    print("=" * 115)
    print(f"  ALPACA --notify-today BATCH ORDER EXECUTOR [{mode_label}] (source: {source_desc})")
    print(
        f"  Account Equity: ${equity:,.2f} | Risk: {args.risk_pct * 100:.2f}% | "
        f"Max Pos Cap: {args.max_position_pct * 100:.1f}% | Open Positions: {open_position_count}/{args.max_concurrent}"
    )
    print("=" * 115)

    available_slots = max(0, args.max_concurrent - open_position_count)
    if available_slots == 0 and not args.allow_duplicate:
        print(f"[INFO] Portfolio already at max concurrent positions ({open_position_count}/{args.max_concurrent}).")
        return

    placed_count = 0
    skipped_count = 0

    for rec in filtered:
        if placed_count >= available_slots:
            print(f"[INFO] Reached max concurrent position cap ({args.max_concurrent}); stopping batch.")
            break

        sym = str(rec.get("Symbol", "")).strip().upper()
        sig_raw = str(rec.get("Signal", "")).strip().upper()
        direction = "BUY" if "BUY" in sig_raw else ("SELL" if "SELL" in sig_raw else None)
        if not sym or direction is None:
            print(f"[SKIP] Invalid signal row: {rec}")
            skipped_count += 1
            continue

        if sym in open_syms and not args.allow_duplicate:
            print(f"[SKIP] {sym}: already has an open position or open order on Alpaca.")
            skipped_count += 1
            continue

        close_px = _parse_float(rec.get("Close ($)"), None)
        tp_raw = _parse_float(rec.get("TP ($)"), None)
        sl_raw = _parse_float(rec.get("SL ($)"), None)
        if close_px is None or tp_raw is None or sl_raw is None or close_px <= 0 or tp_raw <= 0 or sl_raw <= 0:
            print(f"[SKIP] {sym}: missing or invalid Close/TP/SL prices.")
            skipped_count += 1
            continue

        tp_dec = truncate_to_cent(Decimal(str(tp_raw)))
        sl_dec = truncate_to_cent(Decimal(str(sl_raw)))
        if tp_dec <= 0 or sl_dec <= 0:
            print(f"[SKIP] {sym}: TP or SL truncated below $0.01.")
            skipped_count += 1
            continue
        if direction == "BUY" and tp_dec <= sl_dec:
            print(f"[SKIP] {sym}: invalid BUY bracket (TP=${tp_dec} <= SL=${sl_dec}).")
            skipped_count += 1
            continue
        if direction == "SELL" and tp_dec >= sl_dec:
            print(f"[SKIP] {sym}: invalid SELL bracket (TP=${tp_dec} >= SL=${sl_dec}).")
            skipped_count += 1
            continue

        plan = parse_entry_plan(rec.get("Entry Plan", "100% MKT"), fallback_pullback=rec.get("Pullback ($)"))
        lev = _parse_leverage(rec.get("Leverage", "1x"), max_leverage=args.max_leverage)
        eff_entry_ref = (
            plan["core_frac"] * close_px + plan["pb_frac"] * plan["pb_price"]
            if (plan["staged"] and plan["pb_price"])
            else close_px
        )
        total_qty = compute_order_shares(
            equity=equity,
            entry_ref=eff_entry_ref,
            stop_loss=float(sl_dec),
            leverage=lev,
            risk_pct=args.risk_pct,
            max_position_pct=args.max_position_pct,
        )
        if total_qty < 1:
            print(f"[SKIP] {sym}: computed share size < 1 (equity=${equity:,.2f}, ref=${eff_entry_ref:.2f}, SL=${sl_dec}).")
            skipped_count += 1
            continue

        # Validate staged pullback price strictly inside (SL, TP)
        use_staged = False
        pb_dec = None
        core_qty = total_qty
        pb_qty = 0
        if plan["staged"] and plan["pb_price"] is not None and total_qty >= 2:
            cand_pb = truncate_to_cent(Decimal(str(plan["pb_price"])))
            pb_valid = (
                (sl_dec < cand_pb < tp_dec) if direction == "BUY" else (tp_dec < cand_pb < sl_dec)
            )
            if pb_valid:
                pb_qty = max(1, int(math.floor(total_qty * plan["pb_frac"])))
                core_qty = total_qty - pb_qty
                if core_qty >= 1 and pb_qty >= 1:
                    use_staged = True
                    pb_dec = cand_pb

        # Safeguard 1: Check tradable / shortable / ETB when client is connected
        if client is not None:
            try:
                verify_equity_liquidity_and_borrow(
                    client=client,
                    symbol=sym,
                    direction=direction,
                    allow_htb=args.allow_htb,
                )
            except Exception as err:
                print(f"[SKIP] {sym}: {err}")
                skipped_count += 1
                continue

        hist_ret = _parse_float(rec.get("Hist Ret (%)"), None)
        ret_str = f" | HistRet={hist_ret:+.2f}%" if hist_ret is not None else ""
        notional = total_qty * eff_entry_ref
        print(
            f"\n[{direction}] {sym}: qty={total_qty} (~${notional:,.2f}, {100.0*notional/equity:.2f}% eq) | "
            f"TP=${tp_dec} | SL=${sl_dec} | Plan='{rec.get('Entry Plan', '100% MKT')}'{ret_str}"
        )

        if args.dry_run:
            if use_staged:
                pb_tif = "DAY" if plan["ttl"] <= 1 else "GTC"
                print(
                    f"  [DRY-RUN] Tranche 1 (Core MKT Bracket): {direction} {core_qty} {sym} @ MKT "
                    f"(TP=${tp_dec}, SL=${sl_dec}, TIF=GTC)"
                )
                print(
                    f"  [DRY-RUN] Tranche 2 (Pullback LMT Bracket): {direction} {pb_qty} {sym} @ LMT ${pb_dec} "
                    f"(TP=${tp_dec}, SL=${sl_dec}, TIF={pb_tif}, cancel after {plan['ttl']}d if unfilled)"
                )
            else:
                print(
                    f"  [DRY-RUN] Single MKT Bracket: {direction} {total_qty} {sym} @ MKT "
                    f"(TP=${tp_dec}, SL=${sl_dec}, TIF=GTC)"
                )
            if args.protect and client is not None:
                submit_protective_option_leg(
                    client, api_key, secret_key, sym, direction, total_qty,
                    float(tp_dec), float(sl_dec), args.option_dte, args.min_open_interest, dry_run=True,
                )
            open_syms.add(sym)
            placed_count += 1
            continue

        try:
            core_order = MarketOrderRequest(
                symbol=sym,
                qty=core_qty,
                side=OrderSide(direction.lower()),
                type=OrderType.MARKET,
                time_in_force=TimeInForce.GTC,
                order_class=OrderClass.BRACKET,
                take_profit=TakeProfitRequest(limit_price=float(tp_dec)),
                stop_loss=StopLossRequest(stop_price=float(sl_dec)),
            )
            sub_core = client.submit_order(order_data=core_order)
            tranche_label = "Tranche 1 (Core MKT bracket)" if use_staged else "Paper bracket order"
            print(f"  {tranche_label} submitted: {sub_core.id} ({sub_core.status}) [{direction} {core_qty} {sym}]")

            if use_staged and pb_qty >= 1 and pb_dec is not None:
                pb_tif = TimeInForce.DAY if plan["ttl"] <= 1 else TimeInForce.GTC
                pb_order = LimitOrderRequest(
                    symbol=sym,
                    qty=pb_qty,
                    side=OrderSide(direction.lower()),
                    type=OrderType.LIMIT,
                    time_in_force=pb_tif,
                    limit_price=float(pb_dec),
                    order_class=OrderClass.BRACKET,
                    take_profit=TakeProfitRequest(limit_price=float(tp_dec)),
                    stop_loss=StopLossRequest(stop_price=float(sl_dec)),
                )
                sub_pb = client.submit_order(order_data=pb_order)
                print(
                    f"  Tranche 2 (Pullback LMT bracket) submitted: {sub_pb.id} ({sub_pb.status}) "
                    f"[{direction} {pb_qty} {sym} @ ${pb_dec}, TTL={plan['ttl']}d]"
                )

            if args.protect:
                submit_protective_option_leg(
                    client, api_key, secret_key, sym, direction, total_qty,
                    float(tp_dec), float(sl_dec), args.option_dte, args.min_open_interest, dry_run=False,
                )

            open_syms.add(sym)
            placed_count += 1
        except Exception as err:
            print(f"  [ERROR] Failed to submit order for {sym}: {err}", file=sys.stderr)
            skipped_count += 1

    print("\n" + "=" * 115)
    print(f"  Batch complete [{mode_label}]: {placed_count} symbol(s) processed, {skipped_count} skipped.")
    print("=" * 115)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description=(
            "Submit paper bracket order(s) with liquidity/borrow checks and optional protective options. "
            "Supports both single manual orders (SYMBOL BUY|SELL QTY TP SL) and batch --notify-today execution."
        )
    )
    parser.add_argument("symbol", nargs="?", default=None, help="Ticker symbol (required in manual mode).")
    parser.add_argument(
        "direction",
        nargs="?",
        default=None,
        type=str.upper,
        choices=("BUY", "SELL"),
        metavar="direction",
        help="Order side: BUY or SELL (required in manual mode).",
    )
    parser.add_argument("quantity", nargs="?", default=None, type=int, help="Number of whole shares (manual mode).")
    parser.add_argument("take_profit", nargs="?", default=None, type=positive_price, metavar="take-profit")
    parser.add_argument("stop_loss", nargs="?", default=None, type=positive_price, metavar="stop-loss")

    # Batch --notify-today execution options
    parser.add_argument(
        "--notify-today",
        "--notify-tody",
        dest="notify_today",
        action="store_true",
        help=(
            "Place orders from today's active signals: parses piped --notify-today stdout if piped, "
            "otherwise scans --ensemble-dir + --report-csv directly."
        ),
    )
    parser.add_argument(
        "--ensemble-dir",
        default=DEFAULT_ENSEMBLE_DIR,
        help=f"Ensemble CSV root for direct --notify-today scan (default: {DEFAULT_ENSEMBLE_DIR}).",
    )
    parser.add_argument(
        "--report-csv",
        default=DEFAULT_REPORT_CSV,
        help=f"Trading/ensemble summary CSV for direct --notify-today scan (default: {DEFAULT_REPORT_CSV}).",
    )
    parser.add_argument(
        "--source",
        choices=("auto", "trading", "ensemble"),
        default="auto",
        help="Signal extractor for direct --notify-today scan (default: auto from --report-csv filename).",
    )
    parser.add_argument(
        "--transform-mode",
        choices=("continuous", "binary", "binary-strict"),
        default="continuous",
        help="Transform mode for direct --notify-today scan (default: continuous).",
    )
    parser.add_argument(
        "--risk-pct",
        type=float,
        default=DEFAULT_RISK_PCT,
        help=f"Fraction of equity risked at SL per trade in --notify-today mode (default: {DEFAULT_RISK_PCT}).",
    )
    parser.add_argument(
        "--max-position-pct",
        type=float,
        default=DEFAULT_MAX_POSITION_PCT,
        help=f"Max fraction of equity notional per trade in --notify-today mode (default: {DEFAULT_MAX_POSITION_PCT}).",
    )
    parser.add_argument(
        "--max-concurrent",
        type=int,
        default=DEFAULT_MAX_CONCURRENT,
        help=f"Max concurrent open positions in --notify-today mode (default: {DEFAULT_MAX_CONCURRENT}).",
    )
    parser.add_argument(
        "--max-leverage",
        type=int,
        default=DEFAULT_MAX_LEVERAGE,
        help=f"Max margin leverage cap in --notify-today mode (default: {DEFAULT_MAX_LEVERAGE}).",
    )
    parser.add_argument(
        "--capital",
        type=float,
        default=10000.0,
        help="Fallback equity ($) used only if --dry-run cannot query live Alpaca account (default: 10000.0).",
    )
    parser.add_argument(
        "--orders-csv",
        default=None,
        help="Funnel Feasible='YES' orders from portfolio-backtest.py --emit-today-orders CSV (e.g. results/today-orders.csv) in a sector-diversified batch.",
    )
    parser.add_argument(
        "--max-batch-risk-pct",
        type=float,
        default=DEFAULT_MAX_BATCH_RISK_PCT,
        help=f"Max cumulative equity risk fraction across the entire --orders-csv batch (default: {DEFAULT_MAX_BATCH_RISK_PCT} = 3%%).",
    )
    parser.add_argument(
        "--max-per-sector",
        type=int,
        default=DEFAULT_MAX_PER_SECTOR,
        help=f"Max orders per GICS sector per --orders-csv batch (default: {DEFAULT_MAX_PER_SECTOR}).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview computed orders and share quantities without submitting to Alpaca.",
    )
    parser.add_argument(
        "--allow-duplicate",
        action="store_true",
        help="Allow placing orders even if the symbol already has an open position/order on Alpaca.",
    )

    parser.add_argument(
        "--option-dte",
        type=int,
        default=21,
        help="Target days to expiration for the protective option (7 to 90, default: 21).",
    )
    parser.add_argument(
        "--min-open-interest",
        type=int,
        default=10,
        help="Minimum preferred open interest for the protective option (default: 10).",
    )
    parser.add_argument(
        "--allow-htb",
        action="store_true",
        help="Allow shorting Hard-to-Borrow (non-ETB) symbols.",
    )
    parser.add_argument(
        "--protect",
        type=str_to_bool,
        nargs="?",
        const=True,
        default=False,
        help="Submit a protective Call/Put option order (default: False).",
    )
    args = parser.parse_args()

    if not (7 <= args.option_dte <= 90):
        parser.error("--option-dte must be between 7 and 90 days")

    if args.orders_csv:
        if args.risk_pct <= 0.0 or args.max_batch_risk_pct <= 0.0 or args.max_position_pct <= 0.0 or args.max_concurrent <= 0:
            parser.error("--risk-pct, --max-batch-risk-pct, --max-position-pct, and --max-concurrent must be positive")
        place_orders_from_orders_csv(args)
        sys.exit(0)

    if args.notify_today:
        if args.risk_pct <= 0.0 or args.max_position_pct <= 0.0 or args.max_concurrent <= 0:
            parser.error("--risk-pct, --max-position-pct, and --max-concurrent must be positive")
        place_orders_from_notify_today(args)
        sys.exit(0)

    if any(v is None for v in (args.symbol, args.direction, args.quantity, args.take_profit, args.stop_loss)):
        parser.error(
            "manual mode requires: symbol direction quantity take-profit stop-loss (or pass --notify-today)"
        )

    args.take_profit = truncate_to_cent(args.take_profit)
    args.stop_loss = truncate_to_cent(args.stop_loss)
    if args.take_profit <= 0 or args.stop_loss <= 0:
        parser.error("take-profit and stop-loss must be at least $0.01")
    if args.quantity <= 0:
        parser.error("quantity must be a positive whole number")
    if args.direction == "BUY" and args.take_profit <= args.stop_loss:
        parser.error("for BUY, take-profit must be greater than stop-loss")
    if args.direction == "SELL" and args.take_profit >= args.stop_loss:
        parser.error("for SELL, take-profit must be less than stop-loss")

    api_key = os.environ.get("ALPACA_API_KEY")
    secret_key = os.environ.get("ALPACA_API_SECRET")

    if args.dry_run:
        print(
            f"[DRY-RUN] Paper bracket order: {args.direction} {args.quantity} {args.symbol.upper()} "
            f"@ MKT (TP=${args.take_profit}, SL=${args.stop_loss}, TIF=GTC)"
        )
        sys.exit(0)

    client = TradingClient(api_key, secret_key, paper=True)

    # Safeguard 1: Check short borrow / ETB status before submitting
    try:
        verify_equity_liquidity_and_borrow(
            client=client,
            symbol=args.symbol.upper(),
            direction=args.direction,
            allow_htb=args.allow_htb,
        )
    except RuntimeError as err:
        print(f"Error: {err}", file=sys.stderr)
        sys.exit(1)

    order = MarketOrderRequest(
        symbol=args.symbol.upper(),
        qty=args.quantity,
        side=OrderSide(args.direction.lower()),
        type=OrderType.MARKET,
        time_in_force=TimeInForce.GTC,
        order_class=OrderClass.BRACKET,
        take_profit=TakeProfitRequest(limit_price=float(args.take_profit)),
        stop_loss=StopLossRequest(stop_price=float(args.stop_loss)),
    )
    submitted_order = client.submit_order(order_data=order)
    print(
        f"Paper bracket order submitted: "
        f"{submitted_order.id} ({submitted_order.status})"
    )

    if args.protect:
        submit_protective_option_leg(
            client=client,
            api_key=api_key,
            secret_key=secret_key,
            symbol=args.symbol.upper(),
            direction=args.direction,
            quantity=args.quantity,
            take_profit=float(args.take_profit),
            stop_loss=float(args.stop_loss),
            option_dte=args.option_dte,
            min_open_interest=args.min_open_interest,
            dry_run=False,
        )