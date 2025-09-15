
from __future__ import annotations

import argparse
from typing import Iterable, Optional

import pandas as pd

from .crawler import fetch_index
from .parser import parse_index
from .valuation import (
    after_tax_annual_cf,
    blended_fair_value,
    commodity_multiplier,
    fv_cf_range,
    fv_nma_range,
)
from .constants import (
    CF_MULT_HIGH,
    CF_MULT_LOW,
    DEFAULT_GAS_PCT,
    DEFAULT_OIL_PCT,
)


def crawl(pages: Optional[int] = None, delay: float = 1.5, start_page: int = 1, timeout: float = 30, retries: int = 5) -> pd.DataFrame:
    import time
    all_rows = []
    p = start_page
    while True:
        html = fetch_index(p, timeout=timeout, retries=retries, base_sleep=delay)
        rows = parse_index(html)
        if not rows:
            break
        all_rows.extend(rows)
        if pages and (p - start_page + 1) >= pages:
            break
        p += 1
        time.sleep(delay)
    df = pd.DataFrame(all_rows).drop_duplicates(subset=["listing_id"])
    return df


def analyze(
    df: pd.DataFrame,
    states: Optional[Iterable[str]] = None,
    min_acres: Optional[float] = None,
    min_monthly_cf: Optional[float] = None,
    oil_pct: float = DEFAULT_OIL_PCT,
    gas_pct: float = DEFAULT_GAS_PCT,
    mult_low: float = CF_MULT_LOW,
    mult_high: float = CF_MULT_HIGH,
) -> pd.DataFrame:
    if df.empty:
        return df.copy()

    out = df.copy()
    if states:
        out = out[out["state"].isin(states)]
    if min_acres is not None:
        out = out[out["net_acres"].fillna(0) >= float(min_acres)]
    if min_monthly_cf is not None:
        out = out[out["avg_monthly_net_cash_flow"].fillna(0) >= float(min_monthly_cf)]
    if out.empty:
        return out

    mult = commodity_multiplier(oil_pct, gas_pct)
    out["annual_cf_gross"] = out["avg_monthly_net_cash_flow"].fillna(0) * 12 * mult
    out["after_tax_annual_cf"] = [after_tax_annual_cf(v, s) for v, s in zip(out["annual_cf_gross"], out["state"])]

    cf_pairs = [fv_cf_range(v, s, mult_low, mult_high) for v, s in zip(out["annual_cf_gross"], out["state"])]
    nma_pairs = [fv_nma_range(n, s) for n, s in zip(out["net_acres"], out["state"])]
    out["fv_cf_low"], out["fv_cf_high"] = zip(*cf_pairs)
    out["fv_nma_low"], out["fv_nma_high"] = zip(*nma_pairs)

    out["fv_blended"] = [blended_fair_value(a, b, c, d) for (a, b), (c, d) in zip(cf_pairs, nma_pairs)]
    def safe_div(a, b):
        return (a / b) if (a is not None and b not in (None, 0)) else None

    out["yield"] = [safe_div(at, fv) for at, fv in zip(out["after_tax_annual_cf"], out["fv_blended"])]
    out["years_to_break_even"] = [safe_div(fv, at) for fv, at in zip(out["fv_blended"], out["after_tax_annual_cf"])]

    inv_be = out["years_to_break_even"].rdiv(1.0).fillna(0)
    out["score"] = out["yield"].fillna(0) * 100 + inv_be * 100

    cols = [
        "listing_id","state","county","net_acres","avg_monthly_net_cash_flow",
        "annual_cf_gross","after_tax_annual_cf",
        "fv_cf_low","fv_cf_high","fv_nma_low","fv_nma_high","fv_blended",
        "yield","years_to_break_even","score"
    ]
    extra = [c for c in out.columns if c not in cols]
    return out[cols + extra].sort_values("score", ascending=False)


def cli_main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="USME listings crawler + yield/ROI analysis")
    ap.add_argument("--all", action="store_true", help="Crawl until an empty page is reached")
    ap.add_argument("--pages", type=int, default=None, help="Max pages to crawl (omit if using --all)")
    ap.add_argument("--start-page", type=int, default=1, help="Start crawling from this page number")
    ap.add_argument("--states", nargs="*", default=None, help="Filter to states, e.g. --states TX NM")
    ap.add_argument("--min-acres", type=float, default=None, help="Minimum net acres")
    ap.add_argument("--min-monthly-cf", type=float, default=None, help="Minimum monthly CF")
    ap.add_argument("--cf-low", type=float, default=CF_MULT_LOW, help="CF low multiple (years)")
    ap.add_argument("--cf-high", type=float, default=CF_MULT_HIGH, help="CF high multiple (years)")
    ap.add_argument("--oil-pct", type=float, default=DEFAULT_OIL_PCT, help="Default oil share [0..1]")
    ap.add_argument("--gas-pct", type=float, default=DEFAULT_GAS_PCT, help="Default gas share [0..1]")
    ap.add_argument("--delay", type=float, default=1.5, help="Base delay between requests (sec)")
    ap.add_argument("--timeout", type=float, default=30, help="Request timeout (sec)")
    ap.add_argument("--retry", type=int, default=5, help="Retries per page on 429/5xx")
    ap.add_argument("--output", type=str, default="usme_analysis.csv", help="CSV output path")

    args = ap.parse_args(argv)

    pages = None if args.all else (args.pages or 3)
    df = crawl(pages=pages, delay=args.delay, start_page=args.start_page, timeout=args.timeout, retries=args.retry)
    out = analyze(
        df,
        states=set(args.states) if args.states else None,
        min_acres=args.min_acres,
        min_monthly_cf=args.min_monthly_cf,
        oil_pct=args.oil_pct,
        gas_pct=args.gas_pct,
        mult_low=args.cf_low,
        mult_high=args.cf_high,
    )
    print(out.head(25).to_string(index=False))
    out.to_csv(args.output, index=False)
    print(f"Saved {len(out)} rows to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(cli_main())
