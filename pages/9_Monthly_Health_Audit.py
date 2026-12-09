"""
Monthly Health Audit — the 12 Key Numbers (King Maker 21.11.2026), reviewed on the last Saturday of the month.

Rolling 12 Sunlit months (26th–25th) vs the same 12 months a year earlier. Green / Amber / Red per number;
8+ Greens = strong. The Reds become next month's priorities.
"""
import pandas as pd
import streamlit as st

from core.cashpulse import monthly_rollup
from core.config import HEALTH, SHEETS
from core.health import AMBER, GREEN, GROUPS, ICON, NA, RED, audit, completed_months, history
from core.ui import STATUS, download, get_data, page_setup, sidebar

page_setup("Monthly Health Audit", "🩺", key="health")
b, _alerts = get_data()
sidebar(b)

st.title("🩺 Monthly Health Audit — 12 Key Numbers")
sales = b.get("sales_all")
if sales.empty:
    st.warning("All-sales data not connected. Share **Tally Uploads (Order Management)** with the BI service account "
               "(Viewer) — see *Data sources* in the sidebar.")
    st.stop()

cf = b.get("cashflow")
kw = dict(sales=sales, inputs=b.get("health_inputs"), outstanding=b.get("outstanding"),
          cash_monthly=monthly_rollup(cf) if not cf.empty else pd.DataFrame(), cashflow=cf,
          groups=b.get("health_groups"),
          os_project=b.get("os_project"), cash_parties=b.get("cash_parties"))

months = completed_months(sales)
pick = st.selectbox("Month", months, format_func=lambda m: f"{m:%b %Y} (26 {m - pd.DateOffset(months=1):%b} – 25 {m:%b %Y})")
a = audit(pick, **kw)
ws, we = a["window"]
ps, pe = a["prior"]
st.caption(f"Rolling 12 months **{ws:%d %b %Y} – {we:%d %b %Y}** vs **{ps:%d %b %Y} – {pe:%d %b %Y}** · "
           f"inputs from the [Monthly Health Audit sheet](https://docs.google.com/spreadsheets/d/{SHEETS['health_inputs']['sheet_id']})")

gz = a["gauges"]
c = st.columns(4)
c[0].metric("Green", f"{a['greens']} / 12", f"need {HEALTH['green_needed']} for a strong business", delta_color="off", delta_arrow="off")
c[1].metric("Amber", int((gz["status"] == AMBER).sum()))
c[2].metric("Red", int((gz["status"] == RED).sum()))
c[3].metric("Not rated yet", int((gz["status"] == NA).sum()), "inputs missing" if (gz["status"] == NA).any() else None,
            delta_color="off", delta_arrow="off")
if a["greens"] >= HEALTH["green_needed"]:
    st.success(f"**Strong** — {a['greens']} of 12 numbers are green.")
else:
    st.warning(f"**Needs correction** — {a['greens']} green (need {HEALTH['green_needed']}). "
               + (f"{a['rated']} of 12 can be rated so far; fill the Inputs tab for the rest." if a["rated"] < 12 else ""))

COLOR = {GREEN: STATUS["Good"], AMBER: STATUS["Medium"], RED: STATUS["Critical"], NA: "#9e9e9e"}
for grp in GROUPS:
    st.subheader({"Money": "💰 Money", "Cash": "💵 Cash", "Risk": "⚠️ Risk", "People": "👥 People"}[grp])
    cols = st.columns(3)
    for col, (_, r) in zip(cols, gz[gz["group"] == grp].iterrows()):
        with col:
            st.markdown(
                f"<div style='border:1px solid rgba(128,128,128,.25);border-left:6px solid {COLOR[r['status']]};"
                f"border-radius:10px;padding:10px 14px;min-height:150px'>"
                f"<div style='font-size:.9rem;opacity:.8'>{ICON[r['status']]} {r['name']}</div>"
                f"<div style='font-size:1.6rem;font-weight:600;margin:4px 0'>{r['display']}</div>"
                f"<div style='font-size:.8rem;opacity:.75'>{r['note']}</div>"
                f"<div style='font-size:.75rem;opacity:.6;margin-top:6px'>{r['rule']}</div></div>",
                unsafe_allow_html=True)

st.divider()
reds = gz[gz["status"] == RED]
st.subheader("🎯 Next month's priorities (the Reds)")
if reds.empty:
    st.markdown("No red numbers this month.")
else:
    for _, r in reds.iterrows():
        st.markdown(f"- **{r['name']}** — {r['display']}. {r['note']}")

t1, t2, t3 = st.tabs(["Last 6 months", "Biggest customers", "How each number is worked out"])
with t1:
    idx = months.index(pick)
    hist = history(list(reversed(months[idx: idx + 6])), **kw)
    st.dataframe(hist, use_container_width=True, height=38 + 35 * len(hist))
with t2:
    tc = a["top_customers"].reset_index()
    tc.columns = ["Customer", "Sales ₹"]
    tc["Share %"] = (tc["Sales ₹"] / a["revenue"] * 100).round(1)
    st.dataframe(tc, hide_index=True, use_container_width=True,
                 column_config={"Sales ₹": st.column_config.NumberColumn(format="%.0f")})
    st.caption("Companies under one management should be grouped on the *Customer_Groups* tab of the audit sheet. "
               "Counter sales and service charges are left out.")
with t3:
    st.dataframe(gz[["group", "name", "display", "status", "rule", "source", "note"]], hide_index=True,
                 use_container_width=True)
    download(gz, f"sunlit_health_audit_{pick:%Y_%m}")
