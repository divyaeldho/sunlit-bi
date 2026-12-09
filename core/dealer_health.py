"""
Dealer Health & Risk Score (BI Phase 3).

Every active dealer gets a 0–100 score from four parts (25 points each):

  1. Order recency   — days since the last order, against the dealer's own usual reorder gap
  2. Sales trend     — last 3 months' billing vs the 3 months before
  3. Overdue share   — share of the outstanding that is above 60 days (Tally ageing)
  4. Payment delay   — how old the unpaid amount is: today's outstanding is matched against the
                       dealer's most recent bills (GST added), newest first, and the amount-weighted
                       age of those bills is taken. A dealer who pays on time only owes recent bills.

Bands: Healthy (70+), Watch (45–69), At Risk (below 45). The weakest part decides the suggested action.

No Streamlit dependency. Rules live in core/config.py → DEALER_HEALTH.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from core.config import DEALER_HEALTH as DH

HEALTHY, WATCH, RISK = "Healthy", "Watch", "At Risk"
BAND_ICON = {HEALTHY: "🟢", WATCH: "🟡", RISK: "🔴"}
PARTS = ["recency", "trend", "overdue", "delay"]
PART_NAME = {"recency": "Order recency", "trend": "Sales trend", "overdue": "Overdue >60 days", "delay": "Payment delay"}


def _lin(x, good, bad):
    """25 points at `good`, 0 at `bad`, straight line between (works for either direction)."""
    if x is None or pd.isna(x):
        return np.nan
    t = (x - bad) / (good - bad) if good != bad else 1.0
    return float(np.clip(t, 0, 1) * 25)


def _unpaid_age(bills: pd.DataFrame, outstanding: float, today: pd.Timestamp) -> tuple[float, float]:
    """(amount-weighted age in days, age of the oldest unpaid bill) — FIFO: the newest bills are the unpaid ones."""
    if outstanding is None or pd.isna(outstanding) or outstanding <= 0 or bills.empty:
        return 0.0, 0.0
    left, w_age, w_amt, oldest = float(outstanding), 0.0, 0.0, 0.0
    for d, amt in zip(bills["date"], bills["gross"]):          # bills sorted newest first
        if left <= 0:
            break
        take = min(left, amt)
        age = (today - d).days
        w_age += take * age
        w_amt += take
        oldest = age
        left -= take
    if left > 0:                                               # owes more than all bills in the data
        age = (today - bills["date"].min()).days if len(bills) else 0
        w_age += left * age
        w_amt += left
        oldest = max(oldest, age)
    return (w_age / w_amt if w_amt else 0.0), float(oldest)


def score_dealers(sales: pd.DataFrame, customers: pd.DataFrame, outstanding: pd.DataFrame,
                  collections: pd.DataFrame | None = None, today=None) -> pd.DataFrame:
    """One row per active dealer with the four part-scores, total, band, reason and action."""
    if sales is None or sales.empty:
        return pd.DataFrame()
    today = pd.Timestamp(today or sales["date"].max()).normalize()
    s = sales[sales["cust_code"].astype(str).str.fullmatch(r"\d+")].copy()
    s = s[s["date"] <= today]
    active_from = today - pd.Timedelta(days=DH["active_days"])
    m3 = today - pd.Timedelta(days=90)
    m6 = today - pd.Timedelta(days=180)

    # invoices (one row per voucher) for recency / gaps / FIFO
    inv = (s.groupby(["cust_code", "voucher"], as_index=False)
             .agg(date=("date", "max"), amount=("amount", "sum")))
    inv["gross"] = inv["amount"] * DH["gst_factor"]

    g = s.groupby("cust_code")
    base = pd.DataFrame({
        "party": g["party"].last(),
        "last_order": g["date"].max(),
        "first_order": g["date"].min(),
        "sales_12m": s[s["date"] > active_from].groupby("cust_code")["amount"].sum(),
        "sales_3m": s[s["date"] > m3].groupby("cust_code")["amount"].sum(),
        "sales_prev3m": s[(s["date"] > m6) & (s["date"] <= m3)].groupby("cust_code")["amount"].sum(),
        "orders_12m": inv[inv["date"] > active_from].groupby("cust_code")["voucher"].nunique(),
    }).fillna({"sales_12m": 0, "sales_3m": 0, "sales_prev3m": 0, "orders_12m": 0})
    base = base[(base["last_order"] > active_from) & (base["sales_12m"] >= DH["min_sales_12m"])]
    if base.empty:
        return pd.DataFrame()

    # usual reorder gap: median days between invoices (last 12 months), else master's Avg Gap
    gaps = (inv[inv["date"] > active_from].sort_values("date")
              .groupby("cust_code")["date"].apply(lambda d: d.drop_duplicates().diff().dt.days.median()))
    base["usual_gap"] = gaps
    if customers is not None and not customers.empty:
        cm = customers.set_index("dealer_code")
        base["executive"] = cm["executive"].reindex(base.index).fillna("Unassigned")
        base["dealer"] = cm["dealer"].reindex(base.index).fillna(base["party"])
        base["usual_gap"] = base["usual_gap"].fillna(cm["avg_gap"].reindex(base.index))
    else:
        base["executive"], base["dealer"] = "Unassigned", base["party"]
    base["usual_gap"] = base["usual_gap"].fillna(30).clip(lower=DH["min_gap_days"])
    base["days_since"] = (today - base["last_order"]).dt.days

    os_ = outstanding.set_index("dealer_code") if outstanding is not None and not outstanding.empty else pd.DataFrame()
    base["outstanding"] = os_["amount"].reindex(base.index).fillna(0) if not os_.empty else 0.0
    base["above60"] = os_["above60"].reindex(base.index).fillna(0) if not os_.empty else 0.0
    base["overdue_pct"] = np.where(base["outstanding"] > 0, base["above60"].clip(lower=0) / base["outstanding"] * 100, 0.0)

    ages = {c: _unpaid_age(inv[inv["cust_code"] == c].sort_values("date", ascending=False),
                           base.at[c, "outstanding"], today) for c in base.index}
    base["unpaid_age"] = [ages[c][0] for c in base.index]
    base["oldest_unpaid"] = [ages[c][1] for c in base.index]

    if collections is not None and not collections.empty:
        col = collections[collections["date"] > m3].groupby("dealer_code")["amount"].sum()
        base["collected_3m"] = col.reindex(base.index).fillna(0)
    else:
        base["collected_3m"] = np.nan

    base["trend_pct"] = np.where(base["sales_prev3m"] > 0,
                                 (base["sales_3m"] / base["sales_prev3m"] - 1) * 100,
                                 np.where(base["sales_3m"] > 0, 0.0, -100.0))
    base["gap_ratio"] = base["days_since"] / base["usual_gap"]

    r = DH["rules"]
    base["recency"] = base["gap_ratio"].map(lambda x: _lin(x, *r["recency"]))
    base["trend"] = base["trend_pct"].map(lambda x: _lin(x, *r["trend"]))
    base["overdue"] = base["overdue_pct"].map(lambda x: _lin(x, *r["overdue"]))
    base["delay"] = base["unpaid_age"].map(lambda x: _lin(x, *r["delay"]))
    base["score"] = base[PARTS].sum(axis=1).round(0)
    base["band"] = np.where(base["score"] >= DH["healthy_min"], HEALTHY,
                            np.where(base["score"] >= DH["watch_min"], WATCH, RISK))
    # hard rule: big money stuck above 60 days is always At Risk
    hard = base["above60"] >= DH["at_risk_above60"]
    base.loc[hard, "band"] = RISK

    base["reason"] = base.apply(_reason, axis=1)
    base["action"] = base.apply(_action, axis=1)
    base.index.name = "dealer_code"
    out = base.reset_index().sort_values(["score", "sales_12m"], ascending=[True, False])
    cols = ["dealer_code", "dealer", "executive", "band", "score", *PARTS, "reason", "action",
            "last_order", "days_since", "usual_gap", "sales_3m", "sales_prev3m", "trend_pct", "sales_12m",
            "orders_12m", "outstanding", "above60", "overdue_pct", "unpaid_age", "oldest_unpaid", "collected_3m"]
    return out[cols].reset_index(drop=True)


def _reason(r) -> str:
    bits = []
    weak = sorted(PARTS, key=lambda p: r[p])
    for p in weak[:2]:
        if r[p] >= 20:
            continue
        if p == "recency":
            bits.append(f"No order for {r['days_since']:.0f} days (usual gap {r['usual_gap']:.0f})")
        elif p == "trend":
            bits.append(f"Sales {r['trend_pct']:+.0f}% (last 3 months vs previous 3)")
        elif p == "overdue":
            bits.append(f"₹{r['above60']:,.0f} above 60 days ({r['overdue_pct']:.0f}% of dues)")
        elif p == "delay":
            bits.append(f"Unpaid bills on average {r['unpaid_age']:.0f} days old (oldest {r['oldest_unpaid']:.0f})")
    return "; ".join(bits) if bits else "All signals fine"


def _action(r) -> str:
    if r["band"] == HEALTHY:
        return "Keep normal visits"
    pay = min(r["overdue"], r["delay"])
    buy = min(r["recency"], r["trend"])
    if pay <= buy and r["above60"] > 0:
        return "Collect first — clear dues above 60 days before the next big order"
    if r["recency"] <= r["trend"]:
        return "Call / visit for an order — overdue against usual reorder gap"
    return "Review with dealer — falling sales; check competitor, stock, scheme"


def dealer_history(sales: pd.DataFrame, code: str, months: int = 12) -> pd.DataFrame:
    s = sales[sales["cust_code"] == code]
    if s.empty:
        return pd.DataFrame(columns=["month", "amount"])
    end = s["date"].max()
    s = s[s["date"] > end - pd.DateOffset(months=months)]
    return s.groupby(s["date"].dt.to_period("M").dt.to_timestamp())["amount"].sum().rename_axis("month").reset_index()


def band_counts(scored: pd.DataFrame) -> dict:
    return {b: int((scored["band"] == b).sum()) for b in (HEALTHY, WATCH, RISK)} if not scored.empty else {}
