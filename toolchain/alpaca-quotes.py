import pandas as pd
import pyodbc
import datetime
import os
import re
import sys
import argparse
from multiprocessing import Pool
import subprocess
import psutil
import numpy as np
from alpaca.common.exceptions import APIError
from alpaca.data.enums import Adjustment, DataFeed
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame, TimeFrameUnit

OUT_OF_DATE_SYMBOLS = """
SELECT 
    S.SYMBOL, 
    MAX(
        CAST(
            COALESCE(CAST(Q.[TIMESTAMP] AS DATE), DATEADD(YEAR, -10, CAST(GETDATE() AS DATE))) 
        AS DATETIME)
    ) AS LAST_TIMESTAMP
FROM SYMBOLS S 
LEFT JOIN QUOTE Q ON S.SYMBOL = Q.SYMBOL
GROUP BY S.SYMBOL
"""

PORTFOLIO_STOCK_WITHOUT_QUOTES = """
SELECT DISTINCT
    CAST(PS.SYMBOL AS VARCHAR(20)) AS SYMBOL,
    CAST(DATEADD(YEAR, -10, CAST(GETDATE() AS DATE)) AS DATETIME) AS LAST_TIMESTAMP
FROM PORTFOLIO_STOCK PS
WHERE NOT EXISTS (
    SELECT 1
    FROM QUOTE Q
    WHERE Q.SYMBOL = CAST(PS.SYMBOL AS VARCHAR(20))
)
ORDER BY SYMBOL
"""

QUOTE_COLUMNS = [
    "SYMBOL",
    "TIMESTAMP",
    "OPEN_PRICE",
    "HIGH_PRICE",
    "LOW_PRICE",
    "CLOSE_PRICE",
    "VOLUME",
]


def get_mac_p_cores():
    try:
        output = subprocess.check_output(["sysctl", "-n", "hw.perflevel0.physicalcpu"])
        return int(output.strip())
    except Exception:
        return None


def get_gen_p_cores():
    freqs = psutil.cpu_freq(percpu=True)
    if not freqs:
        return psutil.cpu_count(logical=False)

    max_freq = max(f.max for f in freqs)
    # Count logical cores running at the highest max frequency tier
    p_logical = sum(1 for f in freqs if f.max == max_freq)
    return p_logical


def get_p_cores():
    if sys.platform == "darwin":
        return get_mac_p_cores() or os.cpu_count() or 1
    return get_gen_p_cores() or os.cpu_count() or 1


def get_last_record_dates(dsn):
    connection = pyodbc.connect(dsn)
    cursor = connection.cursor()

    try:
        cursor.execute(OUT_OF_DATE_SYMBOLS)
        data_frame = pd.DataFrame.from_records(
            cursor.fetchall(),
            columns=["SYMBOL", "LAST_TIMESTAMP"],
        )
        return data_frame
    finally:
        cursor.close()
        connection.close()


def get_portfolio_symbols_without_quotes(dsn):
    """Return distinct symbols in PORTFOLIO_STOCK that currently have no QUOTE records."""
    connection = pyodbc.connect(dsn)
    cursor = connection.cursor()

    try:
        print("before get_portfolio_symbols_without_quotes->cursor.execute(PORTFOLIO_STOCK_WITHOUT_QUOTES)")
        cursor.execute(PORTFOLIO_STOCK_WITHOUT_QUOTES)
        print("after get_portfolio_symbols_without_quotes->cursor.execute(PORTFOLIO_STOCK_WITHOUT_QUOTES)")

        rows = cursor.fetchall()
        print("get_portfolio_symbols_without_quotes->cursor.fetchall()")

        if not rows:
            return pd.DataFrame(columns=["SYMBOL", "LAST_TIMESTAMP"])
        return pd.DataFrame.from_records(
            rows,
            columns=["SYMBOL", "LAST_TIMESTAMP"],
        )
    finally:
        cursor.close()
        connection.close()


_INVALID_SYMBOL_RE = re.compile(r"invalid symbol:\s*([^\s\"',}]+)", re.IGNORECASE)


ADJUSTMENT_MAP = {
    "split": Adjustment.SPLIT,
    "raw": Adjustment.RAW,
    "dividend": Adjustment.DIVIDEND,
    "all": Adjustment.ALL,
}
DEFAULT_ADJUSTMENT = "split"
VALID_TIMEFRAMES = ("1D", "4H", "1H")
DEFAULT_TIMEFRAME = "1D"


def _resolve_alpaca_timeframe(timeframe_code: str) -> TimeFrame:
    tf = str(timeframe_code).strip().upper()
    if tf == "1D":
        return TimeFrame.Day
    if tf in ("4H", "1H"):
        # Fetch 1H bars for both 1H and 4H so 4H can be cleanly aggregated strictly over RTH (09:30-16:00 ET)
        return TimeFrame.Hour
    raise ValueError(f"Unsupported timeframe: {timeframe_code}")


def _output_csv_name(timeframe_code: str) -> str:
    tf = str(timeframe_code).strip().upper()
    if tf == "1D":
        return "alpaca.csv"
    return f"alpaca_{tf.lower()}.csv"


def _fetch_bars_for_symbols(client, symbols, start_date, end_date, adjustment=Adjustment.SPLIT, timeframe_code=DEFAULT_TIMEFRAME):
    request_params = StockBarsRequest(
        symbol_or_symbols=symbols,
        timeframe=_resolve_alpaca_timeframe(timeframe_code),
        start=start_date,
        end=end_date,
        adjustment=adjustment,
        feed=DataFeed.SIP,
    )
    bars = client.get_stock_bars(request_params)
    return bars.df if hasattr(bars, "df") else pd.DataFrame()


SIP_DELAY_MINUTES = 16


def _resolve_query_window(last_timestamp, timeframe_code=DEFAULT_TIMEFRAME, now_utc=None):
    """
    Compute timezone-aware UTC (start_dt, end_dt) bounds for Alpaca StockBarsRequest.

    - Anchors start_dt at 00:00:00 America/New_York on (last_timestamp + 1 day) so
      US trading-day daily bars (timestamped 00:00 ET = 05:00Z EST / 04:00Z EDT)
      are matched accurately without UTC-midnight off-by-one cutoffs.
    - Sets end_dt <= now_utc - 16m to respect Alpaca's 15-minute SIP delay.
    - For 1D bars, excludes today's unfinished intraday bar prior to 16:00 ET
      (16:16 ET wall-clock) by capping end_dt at 23:59:59 ET of the prior day;
      once 16:16 ET has passed (5:16 PM AST in EST / 4:16 PM AST in EDT),
      today's finalized RTH daily bar is included immediately.
    """
    if now_utc is None:
        now_utc_ts = pd.Timestamp.now(tz="UTC")
    else:
        now_utc_ts = pd.Timestamp(now_utc)
        if now_utc_ts.tzinfo is None:
            now_utc_ts = now_utc_ts.tz_localize("UTC")
        else:
            now_utc_ts = now_utc_ts.tz_convert("UTC")

    end_ts_utc = now_utc_ts - pd.Timedelta(minutes=SIP_DELAY_MINUTES)
    tf = str(timeframe_code).strip().upper()
    if tf == "1D":
        end_ts_et = end_ts_utc.tz_convert("America/New_York")
        if end_ts_et.hour < 16:
            # Market RTH session not yet closed/settled for end_ts_et's date;
            # cap at 23:59:59 ET of the previous calendar day so incomplete
            # intraday 1D bars are never saved as final closes.
            end_ts_utc = (end_ts_et.normalize() - pd.Timedelta(seconds=1)).tz_convert("UTC")

    start_day = (pd.Timestamp(last_timestamp).tz_localize(None) + pd.Timedelta(days=1)).normalize()
    start_ts_utc = start_day.tz_localize("America/New_York").tz_convert("UTC")
    return start_ts_utc.to_pydatetime(), end_ts_utc.to_pydatetime()


def download_chunk(arguments):
    (chunk, dsn, api_key, secret_key, idx, adjustment, timeframe_code) = arguments
    if chunk.empty:
        return pd.DataFrame()

    client = StockHistoricalDataClient(api_key=api_key, secret_key=secret_key)
    start_date, end_date = _resolve_query_window(
        chunk["LAST_TIMESTAMP"].min(), timeframe_code=timeframe_code
    )
    if start_date > end_date:
        return pd.DataFrame()

    remaining = [str(s).strip() for s in chunk["SYMBOL"].tolist() if s and str(s).strip()]
    while remaining:
        try:
            history = _fetch_bars_for_symbols(
                client, remaining, start_date, end_date, adjustment=adjustment, timeframe_code=timeframe_code
            )
            print(f"Downloaded chunk {idx}")
            return history
        except APIError as exc:
            err_msg = str(exc)
            match = _INVALID_SYMBOL_RE.search(err_msg)
            if match:
                bad_sym = match.group(1)
                filtered = [s for s in remaining if s.upper() != bad_sym.upper()]
                if len(filtered) < len(remaining):
                    print(f"[WARN] Chunk {idx}: ignoring invalid Alpaca symbol '{bad_sym}' and continuing.")
                    remaining = filtered
                    continue

            # Fallback: fetch remaining symbols individually so valid symbols are not lost
            print(f"[WARN] Chunk {idx}: batch request failed ({err_msg}); retrying symbols individually.")
            frames = []
            for sym in remaining:
                try:
                    df_sym = _fetch_bars_for_symbols(
                        client, [sym], start_date, end_date, adjustment=adjustment, timeframe_code=timeframe_code
                    )
                    if df_sym is not None and not df_sym.empty:
                        frames.append(df_sym)
                except Exception as sym_exc:
                    print(f"[WARN] Chunk {idx}: skipping symbol '{sym}' due to error: {sym_exc}")
            print(f"Downloaded chunk {idx} (with individual fallback)")
            return pd.concat(frames) if frames else pd.DataFrame()
        except Exception as exc:
            print(f"[WARN] Chunk {idx}: unexpected error ({exc}); retrying symbols individually.")
            frames = []
            for sym in remaining:
                try:
                    df_sym = _fetch_bars_for_symbols(
                        client, [sym], start_date, end_date, adjustment=adjustment, timeframe_code=timeframe_code
                    )
                    if df_sym is not None and not df_sym.empty:
                        frames.append(df_sym)
                except Exception as sym_exc:
                    print(f"[WARN] Chunk {idx}: skipping symbol '{sym}' due to error: {sym_exc}")
            return pd.concat(frames) if frames else pd.DataFrame()

    print(f"[WARN] Chunk {idx}: no valid symbols remaining after skipping invalid entries.")
    return pd.DataFrame()


def _aggregate_rth_intraday(quote_dataframe: pd.DataFrame, timeframe_code: str) -> pd.DataFrame:
    """
    Filter intraday bars strictly to Regular Trading Hours (09:00-15:59 ET hourly bar opens,
    covering 09:30-16:00 ET) and for '4H' aggregate into two clean RTH half-session bars per day:
      - Morning session  (09:00 <= hour < 13:00 ET) -> YYYY-MM-DD 09:30:00
      - Afternoon session (13:00 <= hour < 16:00 ET) -> YYYY-MM-DD 13:00:00
    """
    if quote_dataframe.empty:
        return quote_dataframe
    ts = pd.to_datetime(quote_dataframe["TIMESTAMP"], utc=True, errors="coerce")
    ts_et = ts.dt.tz_convert("America/New_York")
    hours = ts_et.dt.hour
    rth_mask = (hours >= 9) & (hours < 16)
    df = quote_dataframe.loc[rth_mask].copy()
    if df.empty:
        return pd.DataFrame(columns=QUOTE_COLUMNS)

    ts_et = ts_et.loc[rth_mask]
    df = df.assign(_ts_et=ts_et).sort_values(["SYMBOL", "_ts_et"])

    tf = str(timeframe_code).strip().upper()
    if tf == "1H":
        df["TIMESTAMP"] = df["_ts_et"].dt.tz_localize(None)
        return df[QUOTE_COLUMNS].reset_index(drop=True)

    # 4H RTH: two clean half-session OHLCV bars per trading day
    day_floor = df["_ts_et"].dt.tz_localize(None).dt.normalize()
    is_afternoon = df["_ts_et"].dt.hour >= 13
    bucket_ts = day_floor + pd.to_timedelta(np.where(is_afternoon, 13 * 60, 9 * 60 + 30), unit="m")
    df["TIMESTAMP"] = bucket_ts

    agg = (
        df.groupby(["SYMBOL", "TIMESTAMP"], sort=True, as_index=False)
        .agg(
            OPEN_PRICE=("OPEN_PRICE", "first"),
            HIGH_PRICE=("HIGH_PRICE", "max"),
            LOW_PRICE=("LOW_PRICE", "min"),
            CLOSE_PRICE=("CLOSE_PRICE", "last"),
            VOLUME=("VOLUME", "sum"),
        )
    )
    return agg[QUOTE_COLUMNS]


def _format_quote_dataframe(chunk_dataframes, timeframe_code=DEFAULT_TIMEFRAME):
    non_empty = [df for df in chunk_dataframes if df is not None and not df.empty]
    if not non_empty:
        return pd.DataFrame(columns=QUOTE_COLUMNS)

    merged_dataframe = pd.concat(non_empty)
    print("_format_quote_dataframe->pd.concat(non_empty)")
    tf = str(timeframe_code).strip().upper()

    if tf == "1D":
        if isinstance(merged_dataframe.index, pd.MultiIndex):
            index = merged_dataframe.index
            timestamp_values = index.get_level_values(-1).tz_localize(None).normalize()
            merged_dataframe.index = pd.MultiIndex.from_arrays(
                [
                    *(index.get_level_values(level) for level in range(index.nlevels - 1)),
                    timestamp_values,
                ],
                names=index.names,
            )
            print("_format_quote_dataframe->pd.MultiIndex.from_arrays")
        elif isinstance(merged_dataframe.index, pd.DatetimeIndex):
            print("_format_quote_dataframe->merged_dataframe.index.tz_localize(None).normalize()")
            merged_dataframe.index = merged_dataframe.index.tz_localize(None).normalize()

    if merged_dataframe.empty:
        return pd.DataFrame(columns=QUOTE_COLUMNS)

    quote_dataframe = merged_dataframe.reset_index()
    quote_dataframe = quote_dataframe.rename(
        columns={
            column: str(column).strip().lower()
            for column in quote_dataframe.columns
        }
    )
    print("_format_quote_dataframe->quote_dataframe.rename().1")

    quote_dataframe = quote_dataframe.rename(
        columns={
            "symbol": "SYMBOL",
            "timestamp": "TIMESTAMP",
            "open": "OPEN_PRICE",
            "high": "HIGH_PRICE",
            "low": "LOW_PRICE",
            "close": "CLOSE_PRICE",
            "volume": "VOLUME",
        }
    )[QUOTE_COLUMNS]
    print("_format_quote_dataframe->quote_dataframe.rename().2")
    if tf in ("4H", "1H"):
        quote_dataframe = _aggregate_rth_intraday(quote_dataframe, tf)
        print(f"_format_quote_dataframe->_aggregate_rth_intraday({tf}) -> {len(quote_dataframe):,} bars")
    return quote_dataframe


def fetch_quotes_dataframe(cores, symbol_dates, dsn, api_key, secret_key, adjustment=Adjustment.SPLIT, timeframe_code=DEFAULT_TIMEFRAME):
    if symbol_dates is None or symbol_dates.empty:
        return pd.DataFrame(columns=QUOTE_COLUMNS)

    n_splits = max(1, min(len(symbol_dates), max(cores, 1) * 10))
    non_empty_splits = [
        idx for idx in np.array_split(range(len(symbol_dates)), n_splits) if len(idx) > 0
    ]
    chunks = tuple(
        (symbol_dates.iloc[idx], dsn, api_key, secret_key, chunk_index, adjustment, timeframe_code)
        for chunk_index, idx in enumerate(non_empty_splits)
    )
    if not chunks:
        return pd.DataFrame(columns=QUOTE_COLUMNS)

    with Pool(min(max(cores, 1), len(chunks))) as pool:
        chunk_dataframes = pool.map(download_chunk, chunks)
    return _format_quote_dataframe(chunk_dataframes, timeframe_code=timeframe_code)


def download(cores, last_record_dates, dsn, output_folder, api_key, secret_key, adjustment=Adjustment.SPLIT, timeframe_code=DEFAULT_TIMEFRAME):
    quote_dataframe = fetch_quotes_dataframe(
        cores, last_record_dates, dsn, api_key, secret_key, adjustment=adjustment, timeframe_code=timeframe_code
    )
    print("download->fetch_quotes_dataframe(cores, last_record_dates, dsn, api_key, secret_key, adjustment, timeframe)")
    output_file_path = os.path.join(output_folder, _output_csv_name(timeframe_code))
    quote_dataframe.to_csv(
        output_file_path,
        index=False,
        date_format="%Y-%m-%d %H:%M:%S",
        lineterminator="\n",
    )
    print(f"download->quote_dataframe.to_csv({output_file_path})")
    return quote_dataframe


def load_missing_portfolio_quotes(
    cores,
    dsn,
    output_folder,
    api_key,
    secret_key,
    exclude_symbols=None,
    adjustment=Adjustment.SPLIT,
    timeframe_code=DEFAULT_TIMEFRAME,
):
    """
    Step 2: Unconditionally fetch quotes for every symbol in PORTFOLIO_STOCK that
    currently has no QUOTE records and append them to `<output_folder>/<alpaca*.csv>`
    without writing to the database.
    """
    print("before load_missing_portfolio_quotes-> get_portfolio_symbols_without_quotes(dsn)")
    missing_symbols = get_portfolio_symbols_without_quotes(dsn)
    print(f"after load_missing_portfolio_quotes-> get_portfolio_symbols_without_quotes(dsn)->{len(missing_symbols)}")

    if exclude_symbols:
        excluded = {str(s).strip().upper() for s in exclude_symbols if s}
        missing_symbols = missing_symbols[
            ~missing_symbols["SYMBOL"].astype(str).str.strip().str.upper().isin(excluded)
        ].reset_index(drop=True)

    if missing_symbols.empty:
        print("Step 2: All PORTFOLIO_STOCK symbols already have QUOTE records (or were fetched in Step 1).")
        return 0, 0

    print(
        f"Step 2: Fetching quotes for {len(missing_symbols)} PORTFOLIO_STOCK symbol(s) "
        f"with no QUOTE records ({timeframe_code})..."
    )
    quote_dataframe = fetch_quotes_dataframe(
        cores, missing_symbols, dsn, api_key, secret_key, adjustment=adjustment, timeframe_code=timeframe_code
    )
    if quote_dataframe.empty:
        print("Step 2: Alpaca returned no bars for the missing PORTFOLIO_STOCK symbols.")
        return 0, 0

    output_file_path = os.path.join(output_folder, _output_csv_name(timeframe_code))
    write_header = (not os.path.exists(output_file_path)) or (os.path.getsize(output_file_path) == 0)
    quote_dataframe.to_csv(
        output_file_path,
        mode="a",
        header=write_header,
        index=False,
        date_format="%Y-%m-%d %H:%M:%S",
        lineterminator="\n",
    )

    sym_count = int(quote_dataframe["SYMBOL"].nunique())
    row_count = len(quote_dataframe)
    print(
        f"Step 2: Appended {row_count:,} QUOTE record(s) across {sym_count} symbol(s) "
        f"from PORTFOLIO_STOCK to {output_file_path}."
    )
    return sym_count, row_count


def parse_args():
    parser = argparse.ArgumentParser(
        description="Download historical quotes from Alpaca for existing SYMBOLS and missing PORTFOLIO_STOCK symbols."
    )
    parser.add_argument(
        "sqlserver_host",
        metavar="sqlserver-host",
        nargs="?",
        default=os.environ.get("ENSEMBLE_SERVER", "nas"),
        help="SQL Server database host (default: $ENSEMBLE_SERVER or nas).",
    )
    parser.add_argument(
        "sqlserver_user",
        metavar="sqlserver-user",
        nargs="?",
        default=os.environ.get("ENSEMBLE_UID", "sa"),
        help="SQL Server database user (default: $ENSEMBLE_UID or sa).",
    )
    parser.add_argument(
        "sqlserver_password",
        metavar="sqlserver-password",
        nargs="?",
        default=os.environ.get("ENSEMBLE_PWD", "YourStrongPass123!"),
        help="SQL Server database password (default: $ENSEMBLE_PWD or built-in default).",
    )
    parser.add_argument(
        "database",
        metavar="database",
        nargs="?",
        default=os.environ.get("ENSEMBLE_DB", "CRM"),
        help="SQL Server database name (default: $ENSEMBLE_DB or CRM).",
    )
    parser.add_argument(
        "--api-key",
        metavar="api_key",
        default=None,
        help="Alpaca API key ID (defaults to ALPACA_API_KEY / APCA_API_KEY_ID env var).",
    )
    parser.add_argument(  # nfs://nas/media/rafael-solano-martinez/seagate_data/alpaca-downloads
        "--secret-key",
        metavar="secret_key",
        default=None,
        help="Alpaca API secret key (defaults to ALPACA_API_SECRET / APCA_API_SECRET_KEY env var).",
    )
    parser.add_argument(  # nfs://nas/media/rafael-solano-martinez/seagate_data/alpaca-downloads
        "--output-folder",
        metavar="output_folder",
        default="/Volumes/alpaca-downloads",
        help="Folder wherein downloaded Step 1 data will be stored.",
    )
    parser.add_argument(
        "--adjustment",
        choices=tuple(ADJUSTMENT_MAP.keys()),
        default=DEFAULT_ADJUSTMENT,
        help="Alpaca corporate-action adjustment mode: 'split' (default, split-adjusted OHLCV), 'raw', 'dividend', or 'all'.",
    )
    parser.add_argument(
        "--timeframe",
        choices=VALID_TIMEFRAMES,
        default=DEFAULT_TIMEFRAME,
        help="Bar timeframe: '1D' (default -> alpaca.csv), '4H' (RTH 2-bar/day 09:30 & 13:00 ET -> alpaca_4h.csv), or '1H' (RTH hourly -> alpaca_1h.csv).",
    )
    parser.add_argument(
        "--full-refresh-years",
        type=int,
        default=0,
        help="If > 0 (e.g. 10), ignore existing QUOTE timestamps and download a clean N-year history for all SYMBOLS (use once when migrating from RAW to SPLIT-adjusted quotes).",
    )
    return parser.parse_args()


if __name__ == "__main__":
    arguments = parse_args()
    api_key = (
        arguments.api_key
        or os.environ.get("ALPACA_API_KEY")
        or os.environ.get("APCA_API_KEY_ID")
    )
    secret_key = (
        arguments.secret_key
        or os.environ.get("ALPACA_API_SECRET")
        or os.environ.get("APCA_API_SECRET_KEY")
    )

    dsn = (
        "DRIVER={ODBC Driver 18 for SQL Server};"
        f"SERVER={arguments.sqlserver_host};"
        f"DATABASE={arguments.database};"
        f"UID={arguments.sqlserver_user};"
        f"PWD={arguments.sqlserver_password};"
        "Encrypt=yes;"
        "TrustServerCertificate=yes;"
    )
    output_folder = arguments.output_folder
    adjustment = ADJUSTMENT_MAP[arguments.adjustment]
    timeframe_code = arguments.timeframe
    cores = get_p_cores()
    print(f"Alpaca quote download: timeframe={timeframe_code} -> {_output_csv_name(timeframe_code)} | adjustment={arguments.adjustment} ({adjustment})")

    # Step 1: Incremental (or full N-year) quote refresh for existing SYMBOLS
    last_record_dates = get_last_record_dates(dsn)
    if arguments.full_refresh_years > 0 and not last_record_dates.empty:
        cutoff = pd.Timestamp.today().normalize() - pd.DateOffset(years=arguments.full_refresh_years)
        last_record_dates["LAST_TIMESTAMP"] = cutoff
        print(f"Full refresh enabled: resetting Step 1 start cutoff to {cutoff.date()} ({arguments.full_refresh_years}y) for {len(last_record_dates)} symbols.")
    download(
        cores, last_record_dates, dsn, output_folder, api_key, secret_key,
        adjustment=adjustment, timeframe_code=timeframe_code,
    )

    # Step 2: Unconditionally fetch quotes for PORTFOLIO_STOCK symbols without QUOTE records and append
    step1_symbols = last_record_dates["SYMBOL"].tolist() if not last_record_dates.empty else []
    load_missing_portfolio_quotes(
        cores,
        dsn,
        output_folder,
        api_key,
        secret_key,
        exclude_symbols=step1_symbols,
        adjustment=adjustment,
        timeframe_code=timeframe_code,
    )

    