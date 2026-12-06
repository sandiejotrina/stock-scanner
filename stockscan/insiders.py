"""Corporate insider open market purchases (SEC Form 4, code P) via OpenInsider.

Only purchases count here. Insiders sell for many reasons (taxes, houses, diversifying)
but buy with their own cash for one reason: they think the stock is going up.
"""

import io
import re

import pandas as pd
import requests

HEADERS = {"User-Agent": "Mozilla/5.0 (stock-scanner research)"}

SCREENER = (
    "http://openinsider.com/screener?s=&o=&pl=&ph=&ll=&lh=&fd={days}&fdr=&td=0&tdr=&fdlyl=&fdlyh="
    "&daysago=&xp=1&vl={min_k}&vh=&ocl=&och=&sic1=-1&sicl=100&sich=9999&grp=0&nfl=&nfh=&nil=&nih="
    "&nol=&noh=&v2l=&v2h=&oc2l=&oc2h=&sortcol=0&cnt=1000&page=1"
)

ROLE_WEIGHT = {"CEO": 3, "CFO": 2, "COB": 2, "Pres": 2, "COO": 2, "Dir": 1, "10%": 1}


def _clean_cols(df: pd.DataFrame) -> pd.DataFrame:
    df.columns = [re.sub(r"\s+", " ", str(c).replace("\xa0", " ")).strip() for c in df.columns]
    return df


def _money(x) -> float:
    s = re.sub(r"[^0-9.\-]", "", str(x))
    return float(s) if s not in ("", "-", ".") else 0.0


def parse_openinsider(html: str) -> pd.DataFrame:
    """Turn the OpenInsider screener table into tidy rows."""
    tables = pd.read_html(io.StringIO(html))
    table = next((t for t in map(_clean_cols, tables) if {"Ticker", "Trade Type"} <= set(t.columns)), None)
    if table is None:
        return pd.DataFrame()
    df = table[table["Trade Type"].astype(str).str.startswith("P")].copy()
    return pd.DataFrame({
        "filed": pd.to_datetime(df["Filing Date"], errors="coerce").dt.strftime("%Y-%m-%d"),
        "traded": pd.to_datetime(df["Trade Date"], errors="coerce").dt.strftime("%Y-%m-%d"),
        "ticker": df["Ticker"].astype(str).str.strip().str.upper(),
        "company": df.get("Company Name", pd.Series("", index=df.index)).astype(str),
        "insider": df["Insider Name"].astype(str),
        "title": df["Title"].astype(str),
        "price": df["Price"].map(_money),
        "value": df["Value"].map(_money),
        "own_change": df.get("ΔOwn", pd.Series("", index=df.index)).astype(str),
    })


def role_weight(title: str) -> int:
    return max((w for k, w in ROLE_WEIGHT.items() if k in title), default=1)


INT_MAX = 2147483647  # a value stuck at the 32 bit limit is a broken filing field (SHMD, Nov 2026)


def clean_trades(rows: pd.DataFrame, limit: float = 3.0) -> pd.DataFrame:
    """Drop single trades that cannot be real: a value at the 32 bit limit, or a price more than 3x away from the
    median price of the same company's other buys (TSM showed a $60.57 buy next to $357 buys, Nov 2026)."""
    rows = rows[(rows["value"] < INT_MAX) & (rows["price"] > 0)]
    med = rows.groupby("ticker")["price"].transform("median")
    return rows[(rows["price"] <= med * limit) & (rows["price"] >= med / limit)]


def summarize(rows: pd.DataFrame) -> list[dict]:
    """One line per company: how many insiders bought, how much, and who."""
    if rows.empty:
        return []
    rows = clean_trades(rows)
    out = []
    for ticker, g in rows.groupby("ticker"):
        insiders = g["insider"].nunique()
        total = float(g["value"].sum())
        weight = int(g["title"].map(role_weight).max())
        out.append({
            "ticker": ticker,
            "company": g["company"].iloc[0],
            "insiders": int(insiders),
            "cluster": bool(insiders >= 2),
            "total_value": round(total),
            "top_role": g.loc[g["title"].map(role_weight).idxmax(), "title"],
            "last_trade": g["traded"].max(),
            "last_filed": g["filed"].max(),
            "avg_price": round(float((g["price"] * g["value"]).sum() / total), 2) if total else None,
            # Bigger, more senior, more people buying = stronger signal.
            "score": round(min(insiders, 5) * 2 + weight + min(total / 1e6, 5), 1),
            "trades": g.sort_values("traded", ascending=False)[
                ["traded", "insider", "title", "price", "value", "own_change"]
            ].to_dict("records"),
        })
    return sorted(out, key=lambda r: r["score"], reverse=True)


def fetch(days: int = 30, min_value_k: int = 50) -> list[dict]:
    resp = requests.get(SCREENER.format(days=days, min_k=min_value_k), headers=HEADERS, timeout=60)
    resp.raise_for_status()
    return summarize(parse_openinsider(resp.text))


# Names not in the scan have no market price to compare. A US share over $5,000 is rare, so a higher price on one of
# them is a foreign currency or another share class (LOMA showed 90,892 a share in pesos, Dec 2026), unless listed here.
MAX_UNCHECKED_PRICE = 5000.0
HIGH_PRICED = {"BRK.A", "BRK-A", "NVR", "SEB", "TPL", "MKL", "AZO", "BKNG", "FCNCA", "WTM", "CABO", "MTD"}


def drop_price_mismatch(by_ticker: list[dict], market: dict, limit: float = 3.0) -> tuple[list[dict], list[str]]:
    """Leave out buys whose price is nowhere near the stock's price (more than 3x apart). That is a different share
    class, a unit or warrant, or a parsing error, not a real signal (BBD buys near $17 against a $2.55 ADR, 2026-10)."""
    kept, notes = [], []
    for r in by_ticker:
        px, paid = (market.get(r["ticker"]) or {}).get("price"), r.get("avg_price")
        if px and paid and not (1 / limit <= paid / px <= limit):
            notes.append(f"Insider buys: left out {r['ticker']}, bought near ${paid:g} while the stock is ${px:g} "
                         "(likely another share class or bad data)")
            continue
        if not px and paid and paid > MAX_UNCHECKED_PRICE and r["ticker"].upper() not in HIGH_PRICED:
            notes.append(f"Insider buys: left out {r['ticker']}, bought near ${paid:g} a share with no market price to "
                         "check it against (likely a foreign currency or another share class)")
            continue
        kept.append(r)
    return kept, notes
