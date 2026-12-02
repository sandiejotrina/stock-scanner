"""Relative strength rating (1 to 99) and group rank: buy the strongest stocks in the strongest groups.

- RS rating: each stock's weighted performance, 40% the last 3 months and 20% each for 6, 9 and 12 months (the
  latest quarter counts double, as IBD's rating does), ranked against every priced stock: 99 is the strongest 1%.
- Group rank: every theme or industry group with 3 or more priced members gets the median RS rating of its members.
  Groups are ranked 1 (strongest) down. A stock takes the rank of its strongest group.
Pure functions, no network.
"""
from __future__ import annotations

import pandas as pd

WEIGHTS = ((63, 0.4), (126, 0.2), (189, 0.2), (252, 0.2))
MIN_GROUP = 3


def weighted_perf(df: pd.DataFrame) -> float | None:
    c = df["Close"]
    if len(c) < 64:
        return None
    total = 0.0
    for n, w in WEIGHTS:
        base = c.iloc[-1 - n] if len(c) > n else c.iloc[0]
        total += w * (float(c.iloc[-1]) / float(base) - 1)
    return total


def rs_ratings(prices: dict[str, pd.DataFrame]) -> dict[str, int]:
    perf = {t: p for t, df in prices.items() if (p := weighted_perf(df)) is not None}
    if not perf:
        return {}
    s = pd.Series(perf).rank(pct=True)
    return {t: int(min(99, max(1, round(99 * v)))) for t, v in s.items()}


def group_ranks(ratings: dict[str, int], groups_of: dict[str, list[str]]) -> tuple[list[dict], dict[str, dict]]:
    """groups_of: ticker -> group names. Returns the ranked groups and, per ticker, its strongest group."""
    members: dict[str, list[int]] = {}
    for t, gs in groups_of.items():
        if t in ratings:
            for g in set(gs):
                members.setdefault(g, []).append(ratings[t])
    rows = [{"group": g, "rs": int(pd.Series(v).median()), "members": len(v)}
            for g, v in members.items() if len(v) >= MIN_GROUP]
    rows.sort(key=lambda r: -r["rs"])
    total = len(rows)
    for i, r in enumerate(rows):
        r["rank"] = i + 1
        r["pct"] = int(round(100 * (1 - i / total))) if total else None
    by = {r["group"]: r for r in rows}
    best = {}
    for t, gs in groups_of.items():
        ranked = [by[g] for g in set(gs) if g in by]
        if ranked:
            top = min(ranked, key=lambda r: r["rank"])
            best[t] = {"group": top["group"], "group_rank": top["rank"], "group_pct": top["pct"], "groups": total}
    return rows, best
