import pandas as pd
import pyodbc
import datetime
import os
import sys
import argparse
from multiprocessing import Pool
import subprocess
import psutil
import numpy as np
from alpaca.data.enums import Adjustment, DataFeed
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame

OUT_OF_DATE_SYMBOLS="""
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
        return get_mac_p_cores()
    return get_gen_p_cores()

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

def download_chunk(arguments):
    (chunk, dsn, api_key, secret_key) = arguments
    connection = pyodbc.connect(dsn)
    cursor = connection.cursor()
    client = StockHistoricalDataClient(api_key=api_key, secret_key=secret_key)

    try:    
        start_date = chunk["LAST_TIMESTAMP"].min() + pd.Timedelta(days=1)
        start_date = pd.Timestamp(start_date).tz_localize(None).date()
        end_date = pd.Timestamp.today().normalize().tz_localize(None).date()        
        symbols = chunk["SYMBOL"].tolist()
        request_params = StockBarsRequest(
            symbol_or_symbols=symbols,
            timeframe=TimeFrame.Day,
            start=start_date,
            end=end_date,
            adjustment=Adjustment.RAW,
            feed=DataFeed.SIP,
        )
        bars = client.get_stock_bars(request_params)
        history = bars.df if hasattr(bars, "df") else pd.DataFrame()
        return history
    finally:
        cursor.close()
        connection.close()     
    


def download(cores, last_record_dates, dsn, output_folder, api_key, secret_key):
    chunks = tuple(
        (last_record_dates.iloc[idx], dsn,  api_key, secret_key)
        for _, idx in enumerate(
            np.array_split(range(len(last_record_dates)), cores * 10)
        )
    )
    pool = Pool(cores)
    chunk_dataframes = pool.map(download_chunk, chunks)
    merged_dataframe = pd.concat(chunk_dataframes)
    if isinstance(merged_dataframe.index, pd.MultiIndex):
        index = merged_dataframe.index
        timestamp_values = (
            index.get_level_values(-1).tz_localize(None).normalize()
        )
        merged_dataframe.index = pd.MultiIndex.from_arrays(
            [
                *(index.get_level_values(level) for level in range(index.nlevels - 1)),
                timestamp_values,
            ],
            names=index.names,
        )
    elif isinstance(merged_dataframe.index, pd.DatetimeIndex):
        merged_dataframe.index = merged_dataframe.index.tz_localize(None).normalize()

    quote_columns = [
        "SYMBOL",
        "TIMESTAMP",
        "OPEN_PRICE",
        "HIGH_PRICE",
        "LOW_PRICE",
        "CLOSE_PRICE",
        "VOLUME",
    ]
    if merged_dataframe.empty:
        quote_dataframe = pd.DataFrame(columns=quote_columns)
    else:
        quote_dataframe = merged_dataframe.reset_index()
        quote_dataframe = quote_dataframe.rename(
            columns={
                column: str(column).strip().lower()
                for column in quote_dataframe.columns
            }
        )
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
        )[quote_columns]

    output_file_path = os.path.join(output_folder, "alpaca.csv")
    quote_dataframe.to_csv(
        output_file_path,
        index=False,
        date_format="%Y-%m-%d %H:%M:%S",
        lineterminator="\n",
    )
    
def parse_args():
    parser = argparse.ArgumentParser(
        description="Download historical quotes from Alpaca for tickers in a listing CSV and insert them into SQL Server."
    )
    parser.add_argument(
        "sqlserver_host",
        metavar="sqlserver-host",
        nargs="?",
        default="nas",
        help="SQL Server database host (default: nas).",
    )
    parser.add_argument(
        "sqlserver_user",
        metavar="sqlserver-user",
        nargs="?",
        default="sa",
        help="SQL Server database user (default: sa).",
    )
    parser.add_argument(
        "sqlserver_password",
        metavar="sqlserver-password",
        nargs="?",
        default="YourStrongPass123!",
        help="SQL Server database password (default: YourStrongPass123!).",
    )
    parser.add_argument(
        "database",
        metavar="database",
        nargs="?",
        default="CRM",
        help="SQL Server database name (default: CRM).",
    )
    parser.add_argument(
        "--api-key",
        metavar="api_key",
        default=None,
        help="Alpaca API key ID (defaults to APCA_API_KEY_ID / ALPACA_API_KEY env var or built-in default).",
    )
    parser.add_argument( # nfs://nas/media/rafael-solano-martinez/seagate_data/alpaca-downloads
        "--secret-key",
        metavar="secret_key",
        default=None,
        help="Alpaca API secret key (defaults to APCA_API_SECRET_KEY / ALPACA_SECRET_KEY env var or built-in default).",
    )
    parser.add_argument( # nfs://nas/media/rafael-solano-martinez/seagate_data/alpaca-downloads
        "--output-folder",
        metavar="output_folder",
        default="/Volumes/alpaca-downloads",
        help="Folder wherein downloaded data will be stored.",
    )    
    return parser.parse_args()


if __name__ == "__main__":
    arguments = parse_args()
    api_key = (
        arguments.api_key
        or os.environ.get("ALPACA_API_KEY")
    )
    secret_key = (
        arguments.secret_key
        or os.environ.get("ALPACA_API_SECRET")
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
    last_record_dates = get_last_record_dates(dsn)
    cores = get_p_cores()
    download(cores, last_record_dates, dsn, output_folder, api_key, secret_key)