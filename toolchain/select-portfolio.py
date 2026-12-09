#!/usr/bin/env python3
"""
Institutional Portfolio Selection & Universe Construction (documents/PortfolioContruction.md).
"""

import argparse
import csv
import os
import time
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple
from urllib.parse import parse_qsl, urlencode

import pyodbc
from bs4 import BeautifulSoup

try:
    from curl_cffi import requests as http_requests
    _USE_CURL_CFFI = True
except ImportError:
    import requests as http_requests
    _USE_CURL_CFFI = False

FINVIZ_SCREENER_URL = "https://finviz.com/screener/stocks"
DEFAULT_PORTFOLIO_NAME = "hyperbolic"
DEFAULT_SECTORS_CSV = str(Path(__file__).resolve().parent.parent / "documents" / "sectors.csv")

_DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

# ==============================================================================
# Layer 1 (Liquid Universe Hygiene) Finviz Filter Definitions
# Maps directly to Section 2 of documents/PortfolioContruction.md:
#   - Operating equities only (no ETFs/ETNs): ind_stocksonly
#   - Mid/Large/Mega-cap liquidity universe:  cap_midover (>= $2B market cap)
#   - Shortable & optionable (Alpaca shorts + protective options): sh_opt_optionshort
#   - Causal price floor Close >= $10.00 + disjoint Price x AvgVol staircase:
#       * Core Tier (ADDV >= $20M strictly guaranteed across every band):
#           [$10-$20  & AvgVol >= 2M], [$20-$50 & AvgVol >= 1M],
#           [$50-$100 & AvgVol >= 400K], [>= $100 & AvgVol >= 200K]
#       * Core + Satellite Tier (ADDV >= $5M strictly guaranteed across every band):
#           [$10-$20  & AvgVol >= 500K], [$20-$50 & AvgVol >= 300K],
#           [$50-$100 & AvgVol >= 100K], [>= $100 & AvgVol >= 50K]
#   - Earnings-gap blackout exclusion: yesterday, today, tomorrow
# ==============================================================================
_LAYER1_BASE_FILTERS = "cap_midover,ind_stocksonly,sh_opt_optionshort"

CORE_ADDV20M_QUERIES = (
    f"v=111&f={_LAYER1_BASE_FILTERS},sh_price_10to20,sh_avgvol_o2000",
    f"v=111&f={_LAYER1_BASE_FILTERS},sh_price_20to50,sh_avgvol_o1000",
    f"v=111&f={_LAYER1_BASE_FILTERS},sh_price_50to100,sh_avgvol_o400",
    f"v=111&f={_LAYER1_BASE_FILTERS},sh_price_o100,sh_avgvol_o200",
)

ALL_ADDV5M_QUERIES = (
    f"v=111&f={_LAYER1_BASE_FILTERS},sh_price_10to20,sh_avgvol_o500",
    f"v=111&f={_LAYER1_BASE_FILTERS},sh_price_20to50,sh_avgvol_o300",
    f"v=111&f={_LAYER1_BASE_FILTERS},sh_price_50to100,sh_avgvol_o100",
    f"v=111&f={_LAYER1_BASE_FILTERS},sh_price_o100,sh_avgvol_o50",
)

EARNINGS_BLACKOUT_QUERIES = (
    "v=111&f=ind_stocksonly,sh_price_o10,earningsdate_yesterday",
    "v=111&f=ind_stocksonly,sh_price_o10,earningsdate_today",
    "v=111&f=ind_stocksonly,sh_price_o10,earningsdate_tomorrow",
)

DELETE_PORTFOLIO_STOCK_SQL = "DELETE FROM PORTFOLIO_STOCK;"
INSERT_PORTFOLIO_STOCK_SQL = "INSERT INTO PORTFOLIO_STOCK (PORTFOLIO_NAME, SYMBOL) VALUES (?, ?);"


def _extract_finviz_rows_with_metadata(html: str) -> List[Dict[str, str]]:
    """
    Extract ticker symbols plus GICS Sector & Industry from Finviz screener HTML (`v=111`).
    Uses `div[role='row'][data-row-key]` for symbols, dynamically resolving Sector/Industry via:
      1. Finviz filter anchor links (`a[href*='f=sec_']` and `a[href*='f=ind_']`),
      2. Column header positions (`div[role='columnheader']` matching 'sector' / 'industry'),
      3. Standard `v=111` Overview cell positions (index 3 = Sector, index 4 = Industry).
    """
    soup = BeautifulSoup(html, "html.parser")

    # Determine column indices from grid headers when present
    sector_col_idx: Optional[int] = None
    industry_col_idx: Optional[int] = None
    headers = soup.select("div[role='columnheader'], th")
    for idx, hdr in enumerate(headers):
        label = hdr.get_text(strip=True).lower()
        if label == "sector" and sector_col_idx is None:
            sector_col_idx = idx
        elif label == "industry" and industry_col_idx is None:
            industry_col_idx = idx

    rows_out: List[Dict[str, str]] = []
    for row in soup.select("div[role='row']"):
        key = row.get("data-row-key")
        if not key:
            continue
        cleaned = key.strip().upper()
        if not cleaned:
            continue

        sector = ""
        industry = ""

        # 1. Preferred: Finviz sector/industry filter links inside the row
        sec_link = row.select_one("a[href*='f=sec_']")
        if sec_link is not None:
            sector = sec_link.get_text(strip=True)
        ind_link = row.select_one("a[href*='f=ind_']")
        if ind_link is not None:
            industry = ind_link.get_text(strip=True)

        # 2. Fallback: gridcell / td position matching header index (or standard v=111 Overview indices 3 & 4)
        if not sector or not industry:
            cells = row.select("div[role='gridcell'], td")
            sec_i = sector_col_idx if sector_col_idx is not None else 3
            ind_i = industry_col_idx if industry_col_idx is not None else 4
            if not sector and len(cells) > sec_i:
                sector = cells[sec_i].get_text(strip=True)
            if not industry and len(cells) > ind_i:
                industry = cells[ind_i].get_text(strip=True)

        rows_out.append({"symbol": cleaned, "sector": sector, "industry": industry})
    return rows_out


def _extract_finviz_row_keys(html: str) -> List[str]:
    """
    Extract ticker symbols from Finviz screener HTML matching:
      Array.from(document.querySelectorAll("div[role='row']"))
           .map(it => it.getAttribute("data-row-key"))
    """
    return [r["symbol"] for r in _extract_finviz_rows_with_metadata(html)]


def _build_finviz_page_url(query_string: str, start_row: int) -> str:
    """Normalize query_string (with or without leading '?') and set Finviz's 1-based pagination param `r`."""
    raw_qs = (query_string or "").strip().lstrip("?")
    params = [(k, v) for k, v in parse_qsl(raw_qs, keep_blank_values=True) if k != "r"]
    if not any(k == "v" for k, _ in params):
        params.insert(0, ("v", "111"))
    if start_row > 1:
        params.append(("r", str(start_row)))
    encoded = urlencode(params)
    return f"{FINVIZ_SCREENER_URL}?{encoded}" if encoded else FINVIZ_SCREENER_URL


def fetch_from_finviz_with_sectors(
    query_string: str,
    delay: float = 0.35,
    timeout: float = 15.0,
    max_retries: int = 3,
    max_pages: Optional[int] = None,
) -> List[Dict[str, str]]:
    """
    Crawl paginated stock screener results from https://finviz.com/screener/stocks
    and return an ordered, deduplicated list of dicts:
      [{"symbol": ..., "sector": ..., "industry": ...}, ...]
    """
    records: List[Dict[str, str]] = []
    seen = set()
    start_row = 1
    page_size: Optional[int] = None
    page_num = 0

    session = http_requests.Session()
    try:
        while True:
            if max_pages is not None and page_num >= max_pages:
                break

            url = _build_finviz_page_url(query_string, start_row)
            html: Optional[str] = None
            last_error: Optional[Exception] = None

            for attempt in range(max_retries):
                try:
                    if _USE_CURL_CFFI:
                        resp = session.get(url, impersonate="chrome", timeout=timeout)
                    else:
                        resp = session.get(url, headers=_DEFAULT_HEADERS, timeout=timeout)

                    if resp.status_code == 200:
                        html = resp.text
                        break
                    if resp.status_code in (429, 500, 502, 503, 504):
                        time.sleep(max(delay, 1.0) * (2 ** attempt))
                        continue
                    resp.raise_for_status()
                except Exception as exc:
                    last_error = exc
                    if attempt + 1 < max_retries:
                        time.sleep(max(delay, 1.0) * (2 ** attempt))

            if html is None:
                raise RuntimeError(
                    f"Failed to fetch Finviz page (r={start_row}) for url={url}"
                ) from last_error

            page_rows = _extract_finviz_rows_with_metadata(html)
            if not page_rows:
                break

            if page_size is None:
                page_size = len(page_rows)

            new_rows = [r for r in page_rows if r["symbol"] not in seen]
            if not new_rows:
                # Finviz clamps out-of-range `r` back to the last page and repeats rows
                break

            for r in new_rows:
                seen.add(r["symbol"])
                records.append(r)
            page_num += 1

            # Short final page (< full page size) indicates end of pagination
            if len(page_rows) < page_size:
                break

            start_row += len(page_rows)
            if delay > 0:
                time.sleep(delay)
    finally:
        session.close()

    return records


def fetch_from_finviz(
    query_string: str,
    delay: float = 0.35,
    timeout: float = 15.0,
    max_retries: int = 3,
    max_pages: Optional[int] = None,
) -> List[str]:
    """
    Crawl paginated stock screener results from https://finviz.com/screener/stocks
    using the supplied filter `query_string` (e.g. 'v=111&f=cap_largeover,sh_price_o10').

    Returns an ordered, deduplicated list of ticker symbols extracted from
    `div[role='row'][data-row-key]`.
    """
    rows = fetch_from_finviz_with_sectors(
        query_string,
        delay=delay,
        timeout=timeout,
        max_retries=max_retries,
        max_pages=max_pages,
    )
    return [r["symbol"] for r in rows]


def _fetch_union_with_sectors(
    queries: Sequence[str],
    delay: float,
    timeout: float,
    max_pages_per_query: Optional[int],
) -> Dict[str, Tuple[str, str]]:
    """Fetch and deduplicate ticker -> (sector, industry) mapping across Finviz queries."""
    result: Dict[str, Tuple[str, str]] = {}
    for idx, qs in enumerate(queries):
        for rec in fetch_from_finviz_with_sectors(
            qs,
            delay=delay,
            timeout=timeout,
            max_pages=max_pages_per_query,
        ):
            sym = rec["symbol"]
            prev = result.get(sym)
            sec = rec["sector"] or (prev[0] if prev else "")
            ind = rec["industry"] or (prev[1] if prev else "")
            result[sym] = (sec, ind)
        if delay > 0 and idx + 1 < len(queries):
            time.sleep(delay)
    return result


def _fetch_union(
    queries: Sequence[str],
    delay: float,
    timeout: float,
    max_pages_per_query: Optional[int],
) -> set:
    """Fetch and deduplicate tickers across a sequence of Finviz query strings."""
    return set(_fetch_union_with_sectors(queries, delay, timeout, max_pages_per_query).keys())


def liquid_universe_hygiene_with_sectors(
    tier: str = "core",
    exclude_earnings: bool = True,
    delay: float = 0.35,
    timeout: float = 15.0,
    max_pages_per_query: Optional[int] = None,
) -> Tuple[List[str], Dict[str, Tuple[str, str]]]:
    """
    Retrieve the Layer 1 liquid equity universe AND each symbol's (sector, industry)
    from Finviz in a single pass (zero extra HTTP requests).
    """
    tier_norm = (tier or "core").strip().lower()
    if tier_norm == "core":
        queries = CORE_ADDV20M_QUERIES
    elif tier_norm in ("all", "satellite"):
        queries = ALL_ADDV5M_QUERIES
    else:
        raise ValueError(f"Unsupported tier '{tier}'; expected 'core' or 'all'.")

    universe_map = _fetch_union_with_sectors(
        queries,
        delay=delay,
        timeout=timeout,
        max_pages_per_query=max_pages_per_query,
    )

    if exclude_earnings and universe_map:
        blackout = _fetch_union(
            EARNINGS_BLACKOUT_QUERIES,
            delay=delay,
            timeout=timeout,
            max_pages_per_query=None,
        )
        for sym in blackout:
            universe_map.pop(sym, None)

    sorted_syms = sorted(universe_map.keys())
    return sorted_syms, universe_map


# Liquid Universe Hygiene (Layer 1 — documents/PortfolioContruction.md Section 2)
def liquid_universe_hygiene(
    tier: str = "core",
    exclude_earnings: bool = True,
    delay: float = 0.35,
    timeout: float = 15.0,
    max_pages_per_query: Optional[int] = None,
) -> List[str]:
    """
    Retrieve the Layer 1 liquid equity universe from Finviz using `fetch_from_finviz`.
    Returns a sorted, deduplicated list of eligible ticker symbols.
    """
    symbols, _ = liquid_universe_hygiene_with_sectors(
        tier=tier,
        exclude_earnings=exclude_earnings,
        delay=delay,
        timeout=timeout,
        max_pages_per_query=max_pages_per_query,
    )
    return symbols


def save_sectors_csv(
    sectors_map: Dict[str, Tuple[str, str]],
    output_path: str = DEFAULT_SECTORS_CSV,
) -> int:
    """
    Export symbol -> GICS sector & industry mapping to CSV (`symbol,sector,industry`)
    directly consumable by `toolchain/portfolio-backtest.py --sector-csv`.
    """
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    written = 0
    with open(out, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["symbol", "sector", "industry"])
        for sym in sorted(sectors_map.keys()):
            sec, ind = sectors_map[sym]
            writer.writerow([sym, sec, ind])
            written += 1
    return written


def build_odbc_connection_string() -> str:
    """
    Build the SQL Server ODBC connection string from `ENSEMBLE_*` environment variables
    exported by `source env.sh` (matching C++ ODBCDataSource and toolchain/alpaca-quotes.py).
    """
    dsn = os.environ.get("ENSEMBLE_DSN", "").strip()
    uid = os.environ.get("ENSEMBLE_UID", "").strip()
    pwd = os.environ.get("ENSEMBLE_PWD", "").strip()
    server = os.environ.get("ENSEMBLE_SERVER", "").strip()
    database = os.environ.get("ENSEMBLE_DB", "").strip()

    if dsn and uid and pwd:
        return f"DSN={dsn};UID={uid};PWD={pwd};"

    if server and database and uid and pwd:
        return (
            "DRIVER={ODBC Driver 18 for SQL Server};"
            f"SERVER={server};"
            f"DATABASE={database};"
            f"UID={uid};"
            f"PWD={pwd};"
            "Encrypt=yes;"
            "TrustServerCertificate=yes;"
        )

    raise RuntimeError(
        "Missing ENSEMBLE_* database environment variables. "
        "Run `source env.sh` before invoking toolchain/select-portfolio."
    )


def save_portfolio_stocks(
    symbols: Sequence[str],
    portfolio_name: str = DEFAULT_PORTFOLIO_NAME,
    connection_string: Optional[str] = None,
) -> int:
    """
    Atomically clear `PORTFOLIO_STOCK` and insert `(PORTFOLIO_NAME, SYMBOL)` rows
    for all deduplicated ticker symbols in `symbols`.
    """
    clean_symbols = sorted({s.strip().upper() for s in symbols if s and s.strip()})
    conn_str = connection_string or build_odbc_connection_string()

    connection = pyodbc.connect(conn_str, autocommit=False)
    cursor = connection.cursor()
    try:
        cursor.execute(DELETE_PORTFOLIO_STOCK_SQL)
        if clean_symbols:
            cursor.fast_executemany = True
            rows = [(portfolio_name, sym) for sym in clean_symbols]
            cursor.executemany(INSERT_PORTFOLIO_STOCK_SQL, rows)
        connection.commit()
        return len(clean_symbols)
    except Exception:
        connection.rollback()
        raise
    finally:
        cursor.close()
        connection.close()


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Layer 1 Liquid Universe Hygiene screener -> SQL Server PORTFOLIO_STOCK."
    )
    parser.add_argument(
        "--tier",
        choices=("core", "all"),
        default="core",
        help="Liquidity tier: 'core' (ADDV >= $20M, default) or 'all' (Core + Satellite, ADDV >= $5M).",
    )
    parser.add_argument(
        "--portfolio",
        type=str,
        default=DEFAULT_PORTFOLIO_NAME,
        help=f"PORTFOLIO_NAME value to insert into PORTFOLIO_STOCK (default: {DEFAULT_PORTFOLIO_NAME}).",
    )
    parser.add_argument(
        "--keep-earnings",
        action="store_true",
        help="Do not exclude tickers reporting earnings yesterday/today/tomorrow.",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=0.35,
        help="Delay in seconds between Finviz requests (default: 0.35).",
    )
    parser.add_argument(
        "--sectors-csv",
        type=str,
        default=DEFAULT_SECTORS_CSV,
        help=f"Destination CSV for GICS symbol,sector,industry export (default: {DEFAULT_SECTORS_CSV}; pass '' to disable).",
    )
    parser.add_argument(
        "--no-sectors-csv",
        action="store_true",
        help="Skip exporting GICS sector mapping CSV.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Fetch and display eligible tickers without modifying PORTFOLIO_STOCK or writing sectors CSV.",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = _parse_args()
    symbols, sectors_map = liquid_universe_hygiene_with_sectors(
        tier=args.tier,
        exclude_earnings=not args.keep_earnings,
        delay=args.delay,
    )
    if args.dry_run:
        with_sec = sum(1 for s, _ in sectors_map.values() if s)
        print(
            f"[DRY-RUN] Retrieved {len(symbols)} Layer 1 ({args.tier}) tickers "
            f"({with_sec} with GICS sector) for portfolio '{args.portfolio}':"
        )
        print(", ".join(symbols))
    else:
        inserted = save_portfolio_stocks(symbols, portfolio_name=args.portfolio)
        print(
            f"Cleared PORTFOLIO_STOCK and inserted {inserted} Layer 1 ({args.tier}) "
            f"symbols for portfolio '{args.portfolio}'."
        )
        if not args.no_sectors_csv and args.sectors_csv:
            n_sec = save_sectors_csv(sectors_map, args.sectors_csv)
            with_sec = sum(1 for s, _ in sectors_map.values() if s)
            print(f"Exported {n_sec} symbol rows ({with_sec} with GICS sector) to {args.sectors_csv}.")
