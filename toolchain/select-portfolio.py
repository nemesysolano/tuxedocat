#!/usr/bin/env python3
"""
Institutional Portfolio Selection & Universe Construction (documents/PortfolioContruction.md).
"""

import argparse
import os
import time
from typing import List, Optional, Sequence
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


def _extract_finviz_row_keys(html: str) -> List[str]:
    """
    Extract ticker symbols from Finviz screener HTML matching:
      Array.from(document.querySelectorAll("div[role='row']"))
           .map(it => it.getAttribute("data-row-key"))
    """
    soup = BeautifulSoup(html, "html.parser")
    tickers: List[str] = []
    for row in soup.select("div[role='row']"):
        key = row.get("data-row-key")
        if key:
            cleaned = key.strip()
            if cleaned:
                tickers.append(cleaned)
    return tickers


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
    tickers: List[str] = []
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

            page_tickers = _extract_finviz_row_keys(html)
            if not page_tickers:
                break

            if page_size is None:
                page_size = len(page_tickers)

            new_tickers = [t for t in page_tickers if t not in seen]
            if not new_tickers:
                # Finviz clamps out-of-range `r` back to the last page and repeats rows
                break

            seen.update(new_tickers)
            tickers.extend(new_tickers)
            page_num += 1

            # Short final page (< full page size) indicates end of pagination
            if len(page_tickers) < page_size:
                break

            start_row += len(page_tickers)
            if delay > 0:
                time.sleep(delay)
    finally:
        session.close()

    return tickers


def _fetch_union(
    queries: Sequence[str],
    delay: float,
    timeout: float,
    max_pages_per_query: Optional[int],
) -> set:
    """Fetch and deduplicate tickers across a sequence of Finviz query strings."""
    result = set()
    for idx, qs in enumerate(queries):
        result.update(
            fetch_from_finviz(
                qs,
                delay=delay,
                timeout=timeout,
                max_pages=max_pages_per_query,
            )
        )
        if delay > 0 and idx + 1 < len(queries):
            time.sleep(delay)
    return result


# Liquid Universe Hygiene (Layer 1 — documents/PortfolioContruction.md Section 2)
def liquid_universe_hygiene(
    tier: str = "core",
    exclude_earnings: bool = True,
    delay: float = 0.35,
    timeout: float = 15.0,
    max_pages_per_query: Optional[int] = None,
) -> List[str]:
    """
    Retrieve the Layer 1 liquid equity universe from Finviz using `fetch_from_finviz`:

      - Operating equities only (`ind_stocksonly`), Mid/Large/Mega-cap (`cap_midover`),
        Price >= $10.00, Optionable & Shortable (`sh_opt_optionshort`).
      - Disjoint Price x AvgVol staircase enforcing the ADDV threshold:
          * `tier="core"` (default): ADDV >= $20M strictly across all price bands.
          * `tier="all"` / `"satellite"`: ADDV >= $5M (Core + Satellite tiers).
      - Optional `exclude_earnings=True`: removes tickers reporting earnings yesterday,
        today, or tomorrow to guard against overnight earnings-gap jumps.

    Returns a sorted, deduplicated list of eligible ticker symbols.
    """
    tier_norm = (tier or "core").strip().lower()
    if tier_norm == "core":
        queries = CORE_ADDV20M_QUERIES
    elif tier_norm in ("all", "satellite"):
        queries = ALL_ADDV5M_QUERIES
    else:
        raise ValueError(f"Unsupported tier '{tier}'; expected 'core' or 'all'.")

    universe = _fetch_union(
        queries,
        delay=delay,
        timeout=timeout,
        max_pages_per_query=max_pages_per_query,
    )

    if exclude_earnings and universe:
        blackout = _fetch_union(
            EARNINGS_BLACKOUT_QUERIES,
            delay=delay,
            timeout=timeout,
            max_pages_per_query=None,
        )
        universe -= blackout

    return sorted(universe)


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
        "--dry-run",
        action="store_true",
        help="Fetch and display eligible tickers without modifying PORTFOLIO_STOCK.",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = _parse_args()
    symbols = liquid_universe_hygiene(
        tier=args.tier,
        exclude_earnings=not args.keep_earnings,
        delay=args.delay,
    )
    if args.dry_run:
        print(f"[DRY-RUN] Retrieved {len(symbols)} Layer 1 ({args.tier}) tickers for portfolio '{args.portfolio}':")
        print(", ".join(symbols))
    else:
        inserted = save_portfolio_stocks(symbols, portfolio_name=args.portfolio)
        print(
            f"Cleared PORTFOLIO_STOCK and inserted {inserted} Layer 1 ({args.tier}) "
            f"symbols for portfolio '{args.portfolio}'."
        )
