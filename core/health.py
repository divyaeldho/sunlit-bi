"""
Monthly Business Health Audit — the 12 Key Numbers (King Maker lecture 21.11.2026).

Every number compares a rolling 12-month window with the same window a year earlier, using Sunlit
months (26th–25th; a month is named after the month it ends in). Each gets Green / Amber / Red;
8 or more Greens = strong business. The Reds become next month's priorities.

Sources
  * Tally sales (all parties)          -> revenue growth, biggest customer %, repeat customer revenue %
  * Dealer outstanding (Tally)         -> receivables months (+ project receivables from the Inputs tab)
  * Daily cash flow report             -> cash months
  * Inputs tab (Finance / Robin sir)   -> profit, salary cost, staff, debt, FDs, owner cost, drawings,
                                          away score, owner hours

No Streamlit dependency.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from core.cashflow import month_label, sunlit_month
from core.config import HEALTH as H

GROUPS = ["Money", "Cash", "Risk", "People"]
GREEN, AMBER, RED, NA = "Green", "Amber", "Red", "No data"
ICON = {GREEN: "🟢", AMBER: "🟡", RED: "🔴", NA: "⚪"}


# ---------------------------------------------------------------------------
# Windows
# ---------------------------------------------------------------------------

def month_end_of(dt) -> pd.Timestamp:
    return sunlit_month(dt)[1]


def window(m_end: pd.Timestamp, back_years: int = 0) -> tuple[pd.Timestamp, pd.Timestamp]:
    """12 Sunlit months ending at m_end (shifted back by whole years)."""
    e = pd.Timestamp(m_end) - pd.DateOffset(years=back_years)
    s = sunlit_month(e)[0] - pd.DateOffset(months=11)
    return s, e


def completed_months(sales: pd.DataFrame, today=None) -> list[pd.Timestamp]:
    """Sunlit month-ends (25th) that are over, newest first, that have sales."""
    if sales is None or sales.empty:
        return []
    today = pd.Timestamp(today or pd.Timestamp.today()).normalize()
    last = month_end_of(today)
    if last >= today:
        last = sunlit_month(last)[0] - pd.Timedelta(days=1)
    first = month_end_of(sales["date"].min())
    out, m = [], last
    while m >= first:
        out.append(m)
        m = sunlit_month(m)[0] - pd.Timedelta(days=1)
    return out


def _between(df, s, e, col="date"):
    return df[(df[col] >= s) & (df[col] <= e)]


# ---------------------------------------------------------------------------
# Rating helpers
# ---------------------------------------------------------------------------

def _hi(v, g, a):      # higher is better: > g green, >= a amber
    return NA if v is None or pd.isna(v) else GREEN if v > g else AMBER if v >= a else RED


def _lo(v, g, a):      # lower is better: < g green, <= a amber
    return NA if v is None or pd.isna(v) else GREEN if v < g else AMBER if v <= a else RED


def _trend(pct):
    band = H["flat_band_pct"]
    return NA if pct is None or pd.isna(pct) else GREEN if pct > band else AMBER if pct >= -band else RED


def _l(x):
    if x is None or pd.isna(x):
        return "—"
    return f"{'-' if x < 0 else ''}₹{abs(x) / 1e5:,.2f} L" if abs(x) < 1e7 else f"{'-' if x < 0 else ''}₹{abs(x) / 1e7:,.2f} Cr"


def _g(key, group, name, value, display, status, rule, source, note=""):
    return {"key": key, "group": group, "name": name, "value": value, "display": display,
            "status": status, "rule": rule, "source": source, "note": note}


# ---------------------------------------------------------------------------
# The 12 numbers for one month
# ---------------------------------------------------------------------------

def _customers(sales: pd.DataFrame, groups: pd.DataFrame) -> pd.Series:
    """Customer key per sales line: group name if mapped, else party name."""
    key = sales["party"].astype(str).str.strip()
    if groups is not None and not groups.empty:
        up = key.str.upper()
        for _, g in groups.iterrows():
            key = key.where(~up.str.contains(g["contains"], regex=False), g["group"])
    return key


def _real_customer(sales: pd.DataFrame) -> pd.Series:
    up = sales["party"].astype(str).str.upper().str.strip()
    excl = [e.upper() for e in H["exclude_parties"]]
    return ~up.isin(excl)


def team_cost_from_cash(parties: pd.DataFrame) -> pd.DataFrame:
    """Salary / PF / ESI / remuneration paid per Sunlit month, from the daily cash flow report's party lines."""
    if parties is None or parties.empty:
        return pd.DataFrame(columns=["month_end", "paid"])
    p = parties[parties["party"].str.contains(H["team_cost_parties"], case=False, regex=True, na=False)]
    if p.empty:
        return pd.DataFrame(columns=["month_end", "paid"])
    signed = np.where(p["side"] == "Out", p["amount"], -p["amount"])
    out = pd.DataFrame({"month_end": p["date"].map(month_end_of), "paid": signed})
    return out.groupby("month_end", as_index=False)["paid"].sum()


def audit(m_end, sales: pd.DataFrame, inputs: pd.DataFrame, outstanding: pd.DataFrame,
          cash_monthly: pd.DataFrame, cashflow: pd.DataFrame, groups: pd.DataFrame | None = None,
          today=None, os_project: pd.DataFrame | None = None, cash_parties: pd.DataFrame | None = None) -> dict:
    """All 12 gauges for the Sunlit month ending m_end."""
    m_end = pd.Timestamp(m_end)
    ws, we = window(m_end)
    ps, pe = window(m_end, 1)
    data_start = sales["date"].min() if not sales.empty else pd.NaT
    w = _between(sales, ws, we)
    p = _between(sales, ps, pe)
    rev_w, rev_p = float(w["amount"].sum()), float(p["amount"].sum())
    prior_full = pd.notna(data_start) and data_start <= ps + pd.Timedelta(days=7)
    avg_rev = rev_w / 12 if rev_w else np.nan

    inp = inputs.copy() if inputs is not None and not inputs.empty else pd.DataFrame(columns=["month_end"])
    iw = inp[(inp["month_end"] >= ws) & (inp["month_end"] <= we)] if not inp.empty else inp
    cur = inp[inp["month_end"] == m_end].iloc[0] if not inp.empty and (inp["month_end"] == m_end).any() else None
    yago = inp[inp["month_end"] == m_end - pd.DateOffset(years=1)]
    yago = yago.iloc[0] if not yago.empty else None

    def rev_of_months(rows):
        return sum(float(_between(sales, sunlit_month(me)[0], me)["amount"].sum()) for me in rows["month_end"])

    def inp_val(row, k):
        return np.nan if row is None else row.get(k, np.nan)

    g = []
    # ---- Money ------------------------------------------------------------------------------
    growth = (rev_w / rev_p - 1) * 100 if prior_full and rev_p else np.nan
    g.append(_g("growth", "Money", "Yearly revenue growth", growth,
                f"{growth:+.1f}%" if pd.notna(growth) else "—", _trend(growth),
                "Green: up · Amber: unchanged · Red: down",
                "Tally sales (all parties)",
                f"{_l(rev_w)} vs {_l(rev_p)} a year earlier" if prior_full else
                f"Needs sales from {ps:%d %b %Y}; data starts {data_start:%d %b %Y}" if pd.notna(data_start) else "No sales data"))

    pr = iw.dropna(subset=["profit"]) if "profit" in iw else iw.iloc[0:0]
    n_pr = len(pr)
    rev_pr = rev_of_months(pr) if n_pr else 0.0
    profit_sum = float(pr["profit"].sum()) if n_pr else np.nan
    profit_pct = profit_sum / rev_pr * 100 if n_pr and rev_pr else np.nan
    g.append(_g("profit", "Money", "Profit %", profit_pct,
                f"{profit_pct:.1f}%" if pd.notna(profit_pct) else "—", _hi(profit_pct, 15, 8),
                "Green: above 15% · Amber: 8–15% · Red: below 8%",
                "Inputs: Net profit + Tally sales",
                f"{n_pr} of 12 months entered" if n_pr else "Enter Net profit on the Inputs tab"))

    bp = pr.dropna(subset=["owner_cost"]) if n_pr else pr
    if len(bp) and bp["profit"].sum():
        P, D, E = bp["profit"].sum(), bp["owner_cost"].sum(), bp["drawings"].fillna(0).sum()
        buyer = (P - D + E) / P * 100
    else:
        buyer = np.nan
    g.append(_g("buyer", "Money", "Buyer's profit %", buyer,
                f"{buyer:.1f}%" if pd.notna(buyer) else "—", _hi(buyer, 90, 75),
                "Green: above 90% · Amber: 75–90% · Red: below 75%",
                "Inputs: Net profit, Owner replacement cost, Owner drawings",
                f"{len(bp)} of 12 months entered" if len(bp) else "Enter Owner replacement cost (and drawings)"))

    # ---- Cash -------------------------------------------------------------------------------
    cash_m, cash_note = np.nan, "Cash flow report not connected"
    if cashflow is not None and not cashflow.empty:
        cfm = cashflow[(cashflow["date"] <= m_end) & cashflow["has_actual"]]
        if not cfm.empty:
            last = cfm.iloc[-1]
            cash = float(np.nansum([last["close_cash"], last["close_sbi"]]))
            fd = inp_val(cur, "fd")
            cash += 0 if pd.isna(fd) else float(fd)
            if H["count_od_headroom_as_cash"]:
                cash += float(np.nansum([last["close_federal"], last.get("close_hdfc", np.nan)]))
            cm = cash_monthly[(cash_monthly["month_end"] <= m_end) & (cash_monthly["status"] != "Running")] \
                if cash_monthly is not None and not cash_monthly.empty else pd.DataFrame()
            cm = cm.tail(H["opex_months"])
            opex = float(cm["outflow"].mean()) if not cm.empty else np.nan
            cash_m = cash / opex if opex else np.nan
            cash_note = (f"{_l(cash)} cash & bank{' + FDs' if pd.notna(fd) and fd else ''} on {last['date']:%d %b} "
                         f"÷ {_l(opex)} average monthly operating outflow (last {len(cm)} months)")
    g.append(_g("cash_months", "Cash", "Cash months", cash_m,
                (f"{cash_m:.2f} months" if cash_m < 1 else f"{cash_m:.1f} months") if pd.notna(cash_m) else "—", _hi(cash_m, 3, 1),
                "Green: above 3 months · Amber: 1–3 · Red: below 1",
                "Daily cash flow report (+ FDs from Inputs)", cash_note))

    dealer_os = float(outstanding["amount"].clip(lower=0).sum()) if outstanding is not None and not outstanding.empty else np.nan
    other = inp_val(cur, "other_recv")
    other_src = "Inputs"
    if pd.isna(other) and os_project is not None and not os_project.empty:
        other, other_src = float(os_project["receivable"].iloc[0]), "Tally OS Project"
    recv = (0 if pd.isna(dealer_os) else dealer_os) + (0 if pd.isna(other) else float(other))
    latest_month = (pd.Timestamp(today or pd.Timestamp.today()).normalize() - m_end).days <= 40
    # dealer outstanding is only known for today, so past months are not rated
    recv_m = recv / avg_rev if recv and avg_rev and latest_month else np.nan
    g.append(_g("recv_months", "Cash", "Receivables months", recv_m,
                f"{recv_m:.1f} months" if pd.notna(recv_m) else "—", _lo(recv_m, 1, 2),
                "Green: below 1 month · Amber: 1–2 · Red: above 2",
                "Dealer outstanding + project & industry outstanding (Tally)",
                (f"{_l(recv)} receivable ÷ {_l(avg_rev)} average monthly sales"
                 + (f" (dealers {_l(dealer_os)} + projects {_l(other)} from {other_src})" if pd.notna(other)
                    else " · project receivables not available")) if latest_month
                else "Only rated for the latest month (dealer outstanding has no history)"))

    debt = inp_val(cur, "debt")
    avg_profit = profit_sum / n_pr if n_pr else np.nan
    if pd.isna(debt) or pd.isna(avg_profit):
        debt_m, debt_st = np.nan, NA
    elif avg_profit <= 0:
        debt_m, debt_st = np.inf, RED
    else:
        debt_m = debt / avg_profit
        debt_st = _lo(debt_m, 12, 24)
    g.append(_g("debt_months", "Cash", "Debt in months of profit", debt_m,
                "no profit" if debt_m == np.inf else f"{debt_m:.0f} months" if pd.notna(debt_m) else "—", debt_st,
                "Green: below 12 months · Amber: 12–24 · Red: above 24",
                "Inputs: Total debt, Net profit",
                f"{_l(debt)} debt ÷ {_l(avg_profit)} average monthly profit" if pd.notna(debt) else "Enter Total debt for this month"))

    # ---- Risk -------------------------------------------------------------------------------
    real = w[_real_customer(w)]
    by_cust = real.groupby(_customers(real, groups))["amount"].sum().sort_values(ascending=False)
    big = by_cust.iloc[0] / rev_w * 100 if len(by_cust) and rev_w else np.nan
    g.append(_g("biggest", "Risk", "Biggest customer %", big,
                f"{big:.1f}%" if pd.notna(big) else "—", _lo(big, 10, 20),
                "Green: below 10% · Amber: 10–20% · Red: above 20%",
                "Tally sales (group companies combined via Customer_Groups tab)",
                f"{by_cust.index[0]}: {_l(by_cust.iloc[0])}" if len(by_cust) else ""))

    inv = real.groupby(_customers(real, groups))["voucher"].nunique()
    repeat_custs = inv[inv >= 2].index
    rep_rev = float(by_cust[by_cust.index.isin(repeat_custs)].sum())
    rep = rep_rev / rev_w * 100 if rev_w else np.nan
    g.append(_g("repeat", "Risk", "Repeat customer revenue %", rep,
                f"{rep:.0f}%" if pd.notna(rep) else "—", _hi(rep, 60, 30),
                "Green: above 60% · Amber: 30–60% · Red: below 30%",
                "Tally sales (customers with 2+ invoices in the 12 months)",
                f"{len(repeat_custs)} of {len(inv)} customers bought 2+ times"))

    away = inp_val(cur, "away")
    away_st = NA if pd.isna(away) else GREEN if away >= 4 else AMBER if away >= 2 else RED
    g.append(_g("away", "Risk", "Away score", away, f"{away:.0f} / 5" if pd.notna(away) else "—", away_st,
                "Green: 4–5 · Amber: 2–3 · Red: 0–1",
                "Inputs: Robin sir (customer service, new orders, collection, bills & salary, daily problems)",
                "" if pd.notna(away) else "Enter Away score for this month"))

    # ---- People -----------------------------------------------------------------------------
    tc = iw.dropna(subset=["team_cost"])[["month_end", "team_cost"]] if "team_cost" in iw else pd.DataFrame(columns=["month_end", "team_cost"])
    n_inp = len(tc)
    auto = team_cost_from_cash(cash_parties)
    if not auto.empty:
        auto = auto[(auto["month_end"] >= ws) & (auto["month_end"] <= we) & ~auto["month_end"].isin(tc["month_end"])]
        # only whole months the cash report covers
        first_cf = cash_parties["date"].min() if cash_parties is not None and not cash_parties.empty else pd.NaT
        this_month = month_end_of(pd.Timestamp(today or pd.Timestamp.today()))
        keep = [bool(sunlit_month(me)[0] >= first_cf - pd.Timedelta(days=1) and me < this_month)
                for me in auto["month_end"]]
        auto = auto.loc[np.array(keep, dtype=bool)] if len(auto) else auto
        tc = pd.concat([tc, auto.rename(columns={"paid": "team_cost"})], ignore_index=True)
    rev_tc = rev_of_months(tc) if len(tc) else 0.0
    team = float(tc["team_cost"].sum()) / rev_tc * 100 if len(tc) and rev_tc else np.nan
    tg, ta = (30, 50) if H["service_business"] else (30, 45)
    g.append(_g("team_cost", "People", "Team cost %", team,
                f"{team:.1f}%" if pd.notna(team) else "—", _lo(team, tg, ta),
                f"Green: below {tg}% · Amber: {tg}–{ta}% · Red: above {ta}%",
                "Salary / PF / ESI paid (daily cash flow report) or Inputs, ÷ Tally sales",
                (f"{len(tc)} of 12 months ({n_inp} entered, {len(tc) - n_inp} from cash flow payments)")
                if len(tc) else "No salary payments found yet — enter Salary + benefits on the Inputs tab"))

    staff = inp_val(cur, "staff")
    staff = H["default_staff"] if pd.isna(staff) else staff
    staff_p = inp_val(yago, "staff")
    staff_p = staff if pd.isna(staff_p) else staff_p
    rpp, rpp_p = rev_w / staff if staff else np.nan, rev_p / staff_p if staff_p else np.nan
    rpp_chg = (rpp / rpp_p - 1) * 100 if prior_full and rpp_p else np.nan
    g.append(_g("rev_person", "People", "Revenue per person", rpp,
                _l(rpp) if pd.notna(rpp) else "—", _trend(rpp_chg),
                "Green: up vs last year · Amber: unchanged · Red: down",
                "Tally sales ÷ Inputs: Staff count",
                (f"{rpp_chg:+.1f}% vs {_l(rpp_p)} a year earlier" if pd.notna(rpp_chg) else "Needs a full prior year of sales")
                + (f" · staff {staff:.0f}" + (" (default — enter Staff count)" if pd.isna(inp_val(cur, 'staff')) else ""))))

    hrs = inp_val(cur, "owner_hours")
    g.append(_g("owner_hours", "People", "Owner's working hours", hrs,
                f"{hrs:.0f} h/week" if pd.notna(hrs) else "—", _lo(hrs, 30, 50),
                "Green: below 30 · Amber: 30–50 · Red: above 50",
                "Inputs: Robin sir", "" if pd.notna(hrs) else "Enter Owner hours / week for this month"))

    gauges = pd.DataFrame(g)
    greens = int((gauges["status"] == GREEN).sum())
    rated = int((gauges["status"] != NA).sum())
    return {"month_end": m_end, "label": month_label(sunlit_month(m_end)[0], m_end),
            "window": (ws, we), "prior": (ps, pe), "revenue": rev_w, "revenue_prior": rev_p,
            "gauges": gauges, "greens": greens, "rated": rated,
            "verdict": "Strong" if greens >= H["green_needed"] else "Needs correction",
            "top_customers": by_cust.head(10)}


def history(months: list, **kw) -> pd.DataFrame:
    """Status of every gauge for several months (rows = gauges, columns = months)."""
    cols = {}
    for m in months:
        a = audit(m, **kw)
        cols[a["label"]] = a["gauges"].set_index("name")["status"].map(ICON)
        cols[a["label"]]["Greens"] = f"{a['greens']} / 12"
    out = pd.DataFrame(cols)
    out.index.name = "Number"
    return out
