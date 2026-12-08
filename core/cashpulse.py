"""
Monday Cash Pulse (one row per Mon–Sat week) and the monthly roll-up (Sunlit month = 26th to 25th).

Built only from the daily frame of core/cashflow.py, so every figure ties to the daily report:
operating in / out = actual minus APPROVED rows on the Exclusions tab (KSFE etc.).

pulse_job.py freezes the pulse every Monday into the 'Cash_Pulse_Weekly' tab; the page shows the
frozen figure and how much late entries (weekend collections, a Federal book uploaded late) have
moved it since.

No Streamlit dependency.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from core.cashflow import month_label, sunlit_month, target_for, working_days
from core.config import CASH_PULSE as CP

FROZEN_COLS = ["week_start", "week_end", "frozen_at", "days", "inflow", "outflow", "net", "excl_in", "excl_out",
               "month", "mtd_net", "target", "pace_target", "own_funds", "od_headroom", "od_used", "od_limit",
               "od_util_pct", "hdfc_util_pct", "fed_util_pct", "oblig_7d", "recv_14d", "books_pending", "flags"]


# ---------------------------------------------------------------------------
# Calendar helpers
# ---------------------------------------------------------------------------

def week_start(dt) -> pd.Timestamp:
    """Monday of the date's week (Sunday entries roll into Monday's tab)."""
    dt = pd.Timestamp(dt).normalize()
    return dt - pd.Timedelta(days=dt.dayofweek)


# ---------------------------------------------------------------------------
# Weekly pulse
# ---------------------------------------------------------------------------

def _od(row) -> dict:
    fu, fl, hu, hl = (row.get(k, np.nan) for k in ("od_fed_used", "od_fed_limit", "od_hdfc_used", "od_hdfc_limit"))
    fu, hu = (max(x, 0.0) if pd.notna(x) else x for x in (fu, hu))   # available above the limit = no OD in use
    used = np.nansum([fu, hu]) if pd.notna(fu) or pd.notna(hu) else np.nan
    limit = np.nansum([fl, hl]) if pd.notna(fl) or pd.notna(hl) else np.nan
    pct = lambda u, l: u / l * 100 if pd.notna(u) and pd.notna(l) and l else np.nan  # noqa: E731
    return {"od_used": used, "od_limit": limit, "od_util_pct": pct(used, limit),
            "fed_util_pct": pct(fu, fl), "hdfc_util_pct": pct(hu, hl)}


def week_pulse(cf: pd.DataFrame, ws, prev_net: float | None = None) -> dict | None:
    """Pulse for the Mon–Sat week starting `ws`."""
    ws = week_start(ws)
    we = ws + pd.Timedelta(days=5)
    w = cf[(cf["date"] >= ws) & (cf["date"] <= we) & cf["has_actual"]]
    if w.empty:
        return None
    last = w.iloc[-1]
    ms, me = sunlit_month(we)
    m = cf[(cf["date"] >= ms) & (cf["date"] <= we) & cf["has_actual"]]
    target = target_for(ms)
    done, total = working_days(ms, we), working_days(ms, me)
    p = {
        "week_start": ws, "week_end": we, "days": len(w),
        "inflow": float(w["inflow_op"].sum()), "outflow": float(w["outflow_op"].sum()),
        "excl_in": float(w["excl_in"].sum()), "excl_out": float(w["excl_out"].sum()),
        "inflow_plan": float(w["inflow_exp"].sum()),
        "month": month_label(ms, me), "month_start": ms, "month_end": me,
        "mtd_net": float(m["net_op"].sum()), "target": target,
        "pace_target": target * done / total if total else np.nan,
        "own_funds": float(np.nansum([last["close_cash"], last["close_sbi"]])),
        "od_headroom": float(np.nansum([last["close_federal"], last.get("close_hdfc", np.nan)])),
        "close_total": float(last["close_total"]),
        "oblig_7d": last["oblig_7d"], "recv_14d": last["recv_14d"],
        "books_pending": bool(w.get("books_pending", pd.Series(False)).any()),
        "last_day": last["date"],
    }
    p["net"] = p["inflow"] - p["outflow"]
    p["collection_pct"] = p["inflow"] / p["inflow_plan"] * 100 if p["inflow_plan"] else np.nan
    p.update(_od(last))
    p["flags"] = pulse_flags(p, prev_net)
    return p


def pulse_flags(p: dict, prev_net: float | None) -> list[str]:
    f = []
    if p["net"] < 0:
        f.append("🔴 Net operating cash flow negative this week"
                 + (" — second week running" if prev_net is not None and prev_net < 0 else ""))
    if pd.notna(p["pace_target"]) and p["mtd_net"] < p["pace_target"]:
        f.append(f"🟡 Month behind pace: need {_l(p['pace_target'])} by now, at {_l(p['mtd_net'])}")
    lim = CP["od_util_alert_pct"]
    for k, name in (("hdfc_util_pct", "HDFC"), ("fed_util_pct", "Federal")):
        if pd.notna(p.get(k)) and p[k] >= lim:
            f.append(f"🟠 {name} OD {p[k]:.0f}% used")
    if p["books_pending"]:
        f.append("⏳ A bank book was not fully uploaded — figures may move")
    return f


def _l(x) -> str:
    return f"{'-' if x < 0 else ''}₹{abs(x) / 1e5:.2f} L"


def pulse_history(cf: pd.DataFrame, upto=None) -> pd.DataFrame:
    """Every completed Mon–Sat week up to `upto` (default: the latest report day)."""
    if cf.empty:
        return pd.DataFrame()
    upto = pd.Timestamp(upto or cf["date"].max())
    rows, prev = [], None
    for ws in sorted(set(cf["date"].map(week_start))):
        if ws + pd.Timedelta(days=5) > upto:          # week not finished yet
            continue
        p = week_pulse(cf, ws, prev)
        if p:
            rows.append(p)
            prev = p["net"]
    return pd.DataFrame(rows)


def top_parties(parties: pd.DataFrame, ws, side: str, n: int = 5) -> pd.DataFrame:
    if parties is None or parties.empty:
        return pd.DataFrame(columns=["party", "amount"])
    ws = week_start(ws)
    p = parties[(parties["date"] >= ws) & (parties["date"] <= ws + pd.Timedelta(days=5)) & (parties["side"] == side)]
    p = p.assign(party=p["party"].str.replace(r"\s*\|\d+$", "", regex=True).str.strip())
    return p.groupby("party", as_index=False)["amount"].sum().nlargest(n, "amount")


# ---------------------------------------------------------------------------
# Monthly roll-up
# ---------------------------------------------------------------------------

def monthly_rollup(cf: pd.DataFrame, today=None) -> pd.DataFrame:
    """One row per Sunlit month (26th–25th). Status: Running / Provisional / Final."""
    if cf.empty:
        return pd.DataFrame()
    a = cf[cf["has_actual"]].copy()
    if a.empty:
        return pd.DataFrame()
    today = pd.Timestamp(today or pd.Timestamp.today()).normalize()
    latest = cf["date"].max()
    a["ms"] = a["date"].map(lambda d: sunlit_month(d)[0])
    rows = []
    for ms, g in a.groupby("ms"):
        me = sunlit_month(ms)[1]
        g = g.sort_values("date")
        target = target_for(ms)
        net = float(g["net_op"].sum())
        util = g.apply(lambda r: _od(r)["od_util_pct"], axis=1)
        pending = bool(g.get("books_pending", pd.Series(False)).any())
        status = "Running" if today <= me else "Provisional" if pending or latest <= me else "Final"
        rows.append({
            "month": month_label(ms, me), "month_start": ms, "month_end": me, "days": len(g),
            "open_total": g.iloc[0]["open_total"], "close_total": g.iloc[-1]["close_total"],
            "own_funds_close": float(np.nansum([g.iloc[-1]["close_cash"], g.iloc[-1]["close_sbi"]])),
            "inflow": float(g["inflow_op"].sum()), "outflow": float(g["outflow_op"].sum()), "net": net,
            "excl_in": float(g["excl_in"].sum()), "excl_out": float(g["excl_out"].sum()),
            "target": target, "vs_target": net - target, "pct_target": net / target * 100 if target else np.nan,
            "inflow_plan": float(g["inflow_exp"].sum()),
            "od_util_avg": float(util.mean()) if util.notna().any() else np.nan,
            "od_util_peak": float(util.max()) if util.notna().any() else np.nan,
            "status": status,
        })
    r = pd.DataFrame(rows).sort_values("month_start").reset_index(drop=True)
    r["collection_pct"] = np.where(r["inflow_plan"] > 0, r["inflow"] / r["inflow_plan"] * 100, np.nan)
    return r


# ---------------------------------------------------------------------------
# Frozen snapshots (Cash_Pulse_Weekly tab)
# ---------------------------------------------------------------------------

def to_frozen_row(p: dict, frozen_at: pd.Timestamp) -> list:
    v = {**p, "frozen_at": frozen_at, "flags": " | ".join(p["flags"]), "books_pending": "YES" if p["books_pending"] else ""}
    out = []
    for k in FROZEN_COLS:
        x = v.get(k, "")
        if isinstance(x, pd.Timestamp):
            x = x.strftime("%d-%m-%Y %H:%M") if k == "frozen_at" else x.strftime("%d-%m-%Y")
        elif isinstance(x, (float, np.floating)):
            x = "" if np.isnan(x) else round(float(x), 2)
        out.append(x)
    return out


def parse_frozen(rows: list[list[str]]) -> pd.DataFrame:
    if not rows or len(rows) < 2:
        return pd.DataFrame(columns=FROZEN_COLS)
    hdr = rows[0]
    body = [list(r) + [""] * (len(hdr) - len(r)) for r in rows[1:]]
    f = pd.DataFrame(body, columns=hdr)
    for c in ("week_start", "week_end"):
        f[c] = pd.to_datetime(f[c], dayfirst=True, errors="coerce")
    f["frozen_at"] = pd.to_datetime(f["frozen_at"], dayfirst=True, errors="coerce")
    for c in FROZEN_COLS:
        if c in f and c not in ("week_start", "week_end", "frozen_at", "month", "flags", "books_pending"):
            f[c] = pd.to_numeric(f[c].astype(str).str.replace(",", ""), errors="coerce")
    return f.dropna(subset=["week_start"]).drop_duplicates("week_start", keep="first").reset_index(drop=True)
