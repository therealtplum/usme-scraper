#!/usr/bin/env python3
"""
usme_mobile_sms.py — SMS-friendly USME summary
Build: 2025-09-22T19:55 (adds fv_blended/fv_cf_*)
"""

import argparse, sys, re, importlib
from pathlib import Path
import pandas as pd

# Banner so you KNOW the right file is running
BANNER = "USME_SMS build 2025-09-22T19:55"
print(BANNER)

# ----- Column name fallback candidates -----
CANDIDATES = {
    "id":       ["listing_id","id","listing","usme_id"],
    "state":    ["state","st"],
    "county":   ["county","cnty","parish"],
    "acres":    ["nma","net_acres","acres","net_mineral_acres","net"],
    "cf_month": ["monthly_cf","est_monthly_cf","cashflow_month","cf_month","net_monthly","monthly_net","net_monthly_cf","avg_monthly_net_cash_flow"],
    "cf_ask":   ["ask_price","asking_price","price","list_price","ask","asking","asking_total","ask_total","list","list_total","price_total","total_price","purchase_price","offer_price"],
    "cf_fair":  ["fair_value","est_value","my_value","target_value","fv","est_price","fair_val","fair","my_fair_value","my_estimated_value","estimated_value","calc_fair_value","calc_value","valuation","valuation_total","comp_value","target","target_val","npv","npv_total","pv", "fv_blended", "fv_cf_low", "fv_cf_high", "fv_nma_low", "fv_nma_high"],
    "oil_pct":  ["oil_pct","oil_percent","oil_ratio","oil%","oil_share"],
    "gas_pct":  ["gas_pct","gas_percent","gas_ratio","gas%","gas_share"],
    "notes":    ["notes","comment","summary","flags"],
    "url":      ["url","link","page_url"],
    "score":    ["score","rank","priority","signal"],
    "cash_on_cash": ["coc","cash_on_cash","cash_yield","yield","cashoncash"],
}

def _lower_map(df):
    return {c.lower(): c for c in df.columns}

def pick_col(cands, df):
    # exact
    for c in cands:
        if c in df.columns:
            return c
    # case-insensitive exact
    low = _lower_map(df)
    for c in cands:
        if c.lower() in low:
            return low[c.lower()]
    return None

def pick_col_fuzzy(kind, df):
    """Fuzzy detection for tricky fields when exact mapping fails."""
    low = _lower_map(df)
    cols = list(low.keys())

    def contains_all(hay, needles):
        return all(n in hay for n in needles)

    if kind == "cf_ask":
        # look for "ask" + "price" or "list" or standalone "ask"
        for k in cols:
            if contains_all(k, ["ask","price"]) or contains_all(k, ["list","price"]) or " ask" in k or k.startswith("ask"):
                return low[k]
        # fallback: any column named exactly "price"
        if "price" in low: return low["price"]

    if kind == "cf_fair":
        for k in cols:
            if "fair" in k or "target_value" in k or k.endswith("_fv") or "fv" == k:
                return low[k]
        for k in cols:
            if "value" in k and ("est" in k or "calc" in k or "my" in k or "target" in k):
                return low[k]

    if kind == "cf_month":
        for k in cols:
            if contains_all(k, ["month","cf"]) or contains_all(k, ["monthly","net"]) or "net_month" in k:
                return low[k]

    return None

def num_fmt(x):
    try:
        v = float(x)
    except Exception:
        return str(x)
    if abs(v) >= 1_000_000:
        return f"${v/1_000_000:.2f}M"
    if abs(v) >= 1_000:
        return f"${v/1000:.1f}k"
    return f"${v:.0f}"

def acres_fmt(x):
    try:
        v = float(x)
        return f"{v:,.0f} ac" if v >= 100 else f"{v:.1f} ac"
    except Exception:
        return str(x)

def pct_fmt(x):
    try:
        v = float(x)
        if v <= 1:
            v *= 100
        return f"{v:.0f}%"
    except Exception:
        return str(x)

def load_df_from_csv(p: Path):
    if not p.exists():
        raise FileNotFoundError(f"CSV not found: {p}")
    return pd.read_csv(p)

def try_run_analyze():
    try:
        mod = importlib.import_module("usme_analyze")
    except Exception:
        return None
    for fn_name in ["analyze","run","main_analyze","pipeline","analyze_all"]:
        fn = getattr(mod, fn_name, None)
        if callable(fn):
            try:
                out = fn()
                if isinstance(out, pd.DataFrame):
                    return out
            except Exception:
                pass
    df = getattr(mod, "RESULT_DF", None)
    return df if isinstance(df, pd.DataFrame) else None

def clean_loc(county, state):
    if county and state:
        # Normalize weird forms like "OK- Grady" or "Grady, OK"
        county = re.sub(rf'^\s*{re.escape(state)}\s*[-,]\s*', '', county, flags=re.I)
        county = re.sub(rf'\s*,\s*{re.escape(state)}\s*$', '', county, flags=re.I)
        return f"{county}, {state}"
    return county or state or "USME"

def resolve_colmap(df):
    colmap = {k: pick_col(v, df) for k, v in CANDIDATES.items()}
    # Fuzzy pass for key fields if still None
    for kind in ["cf_ask","cf_fair","cf_month"]:
        if colmap.get(kind) is None:
            fuzz = pick_col_fuzzy(kind, df)
            if fuzz: colmap[kind] = fuzz
    return colmap

def build_lines(df, top=10, sep="  |  ", include_url=False, derive=False):
    """sep is accepted for backwards-compat but unused in block layout."""
    colmap = resolve_colmap(df)
    sort_key = colmap.get("score") or colmap.get("cf_month") or colmap.get("cf_fair") or colmap.get("cf_ask")
    if sort_key in df.columns:
        sdf = df.sort_values(sort_key, ascending=False, kind="mergesort").head(top).copy()
    else:
        sdf = df.head(top).copy()

    lines = []
    for _, r in sdf.iterrows():
        parts = []
        # Location & ID
        county = str(r[colmap["county"]]).strip() if colmap["county"] and pd.notna(r.get(colmap["county"])) else None
        state  = str(r[colmap["state"]]).strip()  if colmap["state"]  and pd.notna(r.get(colmap["state"]))  else None
        head = clean_loc(county, state)
        if colmap["id"] and pd.notna(r.get(colmap["id"])):
            head += f"  (ID {str(r[colmap['id']]).strip()})"
        parts.append(head)

        # 1) Acres
        if colmap["acres"] and pd.notna(r.get(colmap["acres"])):
            parts.append(acres_fmt(r[colmap["acres"]]))

        # 2) CF/mo (monthly cash flow)
        cf_month_str = None
        if colmap["cf_month"] and pd.notna(r.get(colmap["cf_month"])):
            cf_month_str = f"CF/mo {num_fmt(r[colmap['cf_month']])}"

        # 3) Ask vs FV
        ask = r.get(colmap["cf_ask"]) if colmap["cf_ask"] else None
        fv  = r.get(colmap["cf_fair"]) if colmap["cf_fair"] else None
        askfv_str = None
        if pd.notna(ask) and pd.notna(fv):
            askfv_str = f"Ask {num_fmt(ask)} vs FV {num_fmt(fv)}"
        elif pd.notna(ask):
            askfv_str = f"Ask {num_fmt(ask)}"
        elif pd.notna(fv):
            askfv_str = f"FV {num_fmt(fv)}"


        # If Ask/FV are both missing but we can derive an implied value from CF & CoC
        implied_val_str = None
        try:
            if (askfv_str is None) and derive:
                # Prefer to compute from CF/mo and CoC if both present
                if cf_month_str and colmap["cash_on_cash"] and pd.notna(r.get(colmap["cash_on_cash"])):
                    # extract numeric monthly value from formatted string cf_month_str like "CF/mo $770"
                    m = re.search(r"\$([0-9,.]+)", cf_month_str)
                    if m:
                        monthly_val = float(m.group(1).replace(",", ""))
                        coc = float(r[colmap["cash_on_cash"]])
                        coc_dec = coc if coc < 1 else coc / 100.0
                        if coc_dec > 0:
                            implied = monthly_val * 12.0 / coc_dec
                            implied_val_str = f"Implied value ~ {num_fmt(implied)}"
                # Or, compute from Ask & CoC if Ask exists but FV doesn't (gives a reference FV)
                elif pd.notna(ask) and colmap["cash_on_cash"] and pd.notna(r.get(colmap["cash_on_cash"])):
                    coc = float(r[colmap["cash_on_cash"]])
                    coc_dec = coc if coc < 1 else coc / 100.0
                    if coc_dec > 0:
                        implied = float(ask)  # Ask already represents a value; keep as reference
                        implied_val_str = f"Value ref (Ask) {num_fmt(implied)}"
        except Exception:
            pass
        # If CF/mo missing but derive=True and we have Ask & CoC, estimate CF/mo
        if not cf_month_str and derive and pd.notna(ask) and colmap["cash_on_cash"] and pd.notna(r.get(colmap["cash_on_cash"])):
            try:
                coc = float(r[colmap["cash_on_cash"]])
                coc_dec = coc if coc < 1 else coc / 100.0
                est_monthly = float(ask) * coc_dec / 12.0
                cf_month_str = f"CF/mo ~ {num_fmt(est_monthly)}"
            except Exception:
                pass

        if cf_month_str:
            parts.append(cf_month_str)
        if askfv_str:
            parts.append(askfv_str)
        if implied_val_str:
            parts.append(implied_val_str)

        # 4) Mix (Oil/Gas)
        oil = r.get(colmap["oil_pct"]) if colmap["oil_pct"] else None
        gas = r.get(colmap["gas_pct"]) if colmap["gas_pct"] else None
        mix = []
        if pd.notna(oil): mix.append(f"Oil {pct_fmt(oil)}")
        if pd.notna(gas): mix.append(f"Gas {pct_fmt(gas)}")
        if mix: parts.append("/".join(mix))

        # 5) CoC
        if colmap["cash_on_cash"] and pd.notna(r.get(colmap["cash_on_cash"])):
            parts.append(f"CoC {pct_fmt(r[colmap['cash_on_cash']])}")

        # 6) Break-even & Score
        ybe_val = None
        if "years_to_break_even" in df.columns and pd.notna(r.get("years_to_break_even")):
            try:
                ybe_val = float(r["years_to_break_even"])
            except Exception:
                ybe_val = None
        # derive break-even from CoC if missing
        if ybe_val is None and colmap["cash_on_cash"] and pd.notna(r.get(colmap["cash_on_cash"])):
            try:
                coc = float(r[colmap["cash_on_cash"]])
                coc_dec = coc if coc < 1 else coc / 100.0
                if coc_dec > 0:
                    ybe_val = 1.0 / coc_dec
            except Exception:
                pass
        if ybe_val is not None:
            parts.append(f"Break-even {ybe_val:.1f} yrs")

        if "score" in df.columns and pd.notna(r.get("score")):
            try:
                sc = float(r["score"])
                parts.append(f"Score {sc:.1f}")
            except Exception:
                pass

        # 7) Notes
        if colmap["notes"] and pd.notna(r.get(colmap["notes"])):
            txt = str(r[colmap["notes"]]).strip()
            txt = re.sub(r"\s+", " ", txt)
            if len(txt) > 90:
                txt = txt[:87].rstrip() + "…"
            parts.append(txt)

        # 8) URL (optional)
        if include_url and colmap["url"] and pd.notna(r.get(colmap["url"])):
            parts.append(str(r[colmap["url"]]).strip())

        block = "\n".join(f"- {p}" for p in parts)   # REAL newline here
        lines.append(block)

    return lines, colmap, sort_key

def main():
    ap = argparse.ArgumentParser(description="Summarize USME analysis into SMS lines.")
    ap.add_argument("--csv", type=str, default="usme_analysis.csv", help="CSV path if not importing analyze()")
    ap.add_argument("--top", type=int, default=3, help="How many lines to output (default: 3)")
    ap.add_argument("--include-url", action="store_true", help="Append URL at the end of each block")
    ap.add_argument("--debug", action="store_true", help="Print detected columns and a sample row")
    ap.add_argument("--derive", action="store_true", help="If CF/mo missing, estimate from Ask & CoC")
    ap.add_argument("--sep", type=str, default="  |  ", help="(ignored) kept for compatibility")
    args = ap.parse_args()

    df = try_run_analyze()
    if df is None:
        df = load_df_from_csv(Path(args.csv))

    if not isinstance(df, pd.DataFrame) or df.empty:
        print("No data available to summarize.", file=sys.stderr)
        sys.exit(2)

    # Debug block: show mappings and a sample row
    if args.debug:
        colmap_dbg = resolve_colmap(df)
        print("\n[DEBUG] detected columns:")
        for k in sorted(colmap_dbg):
            print(f"  {k:12s} -> {colmap_dbg[k]}")
        if len(df):
            r0 = df.iloc[0]
            keys = ["cf_month","cf_ask","cf_fair","cash_on_cash","score","years_to_break_even","acres","state","county","id"]
            print("\n[DEBUG] sample row values:")
            for k in keys:
                col = colmap_dbg.get(k)
                val = (r0.get(col) if (col and col in df.columns) else None)
                print(f"  {k:12s} = {val}")
        print("")

    lines, colmap, sort_key = build_lines(df, top=args.top, include_url=args.include_url, derive=args.derive)
    out_text = "-----\n" + ("\n-----\n".join(lines))   # REAL newlines here too
    print(out_text)
    print(f"\nShowing top {len(lines)} of {len(df)} total")

    out_path = Path("usme_sms.txt")
    with out_path.open("w") as f:
        f.write(out_text + "\n")
    print(f"Saved {len(lines)} lines to {out_path}", file=sys.stderr)

if __name__ == "__main__":
    main()
