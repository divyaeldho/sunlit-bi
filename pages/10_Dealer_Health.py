"""
Dealer Health & Risk Score — every active dealer scored on order recency, sales trend,
overdue share and payment delay; Healthy / Watch / At Risk with a suggested action.
"""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core.analytics import inr
from core.config import DEALER_HEALTH as DH
from core.dealer_health import (BAND_ICON, HEALTHY, PART_NAME, PARTS, RISK, WATCH, band_counts,
                                dealer_history, score_dealers)
from core.ui import SERIES, STATUS, download, get_data, money_axis, page_setup, show, sidebar

page_setup("Dealer Health", "🩹", key="dealer_health")
b, _alerts = get_data()
sidebar(b)

st.title("🩹 Dealer Health & Risk Score")
sales = b.get("sales")
if sales.empty:
    st.warning("Dealer sales not connected — see *Data sources* in the sidebar.")
    st.stop()


@st.cache_data(ttl=1800, show_spinner="Scoring dealers…")
def _score(stamp):
    return score_dealers(b.get("sales"), b.get("customers"), b.get("outstanding"), b.get("collections"), today=b.as_of)


sc = _score(b.loaded_at)
if sc.empty:
    st.info("No active dealers found.")
    st.stop()
st.caption(f"{len(sc)} active dealers (ordered in the last {DH['active_days']} days, ₹{DH['min_sales_12m']:,} + billing) · "
           f"scored on **{b.as_of:%d %b %Y}** · Healthy {DH['healthy_min']}+ · Watch {DH['watch_min']}–{DH['healthy_min'] - 1} · "
           f"At Risk below {DH['watch_min']} (or ₹{DH['at_risk_above60'] / 1e5:.0f} L+ above 60 days)")

f1, f2, f3 = st.columns([2, 2, 3])
execs = sorted(sc["executive"].unique())
ex = f1.multiselect("Executive", execs, placeholder="All executives")
bands = f2.multiselect("Band", [RISK, WATCH, HEALTHY], default=[RISK, WATCH])
q = f3.text_input("Search dealer", placeholder="name or code")
v = sc.copy()
if ex:
    v = v[v["executive"].isin(ex)]
if bands:
    v = v[v["band"].isin(bands)]
if q:
    v = v[v["dealer"].str.contains(q, case=False, na=False) | v["dealer_code"].str.contains(q)]

cnt = band_counts(sc if not ex else sc[sc["executive"].isin(ex)])
c = st.columns(4)
c[0].metric("🔴 At Risk", cnt.get(RISK, 0))
c[1].metric("🟡 Watch", cnt.get(WATCH, 0))
c[2].metric("🟢 Healthy", cnt.get(HEALTHY, 0))
risk = sc[(sc["band"] == RISK) & (sc["executive"].isin(ex) if ex else True)]
c[3].metric("Dues of At-Risk dealers", inr(risk["outstanding"].clip(lower=0).sum()),
            f"{inr(risk['above60'].clip(lower=0).sum())} above 60 days", delta_color="off", delta_arrow="off")

# by executive
by_ex = sc.pivot_table(index="executive", columns="band", values="dealer_code", aggfunc="count", fill_value=0)
by_ex = by_ex.reindex(columns=[RISK, WATCH, HEALTHY], fill_value=0)
fig = go.Figure()
for bnd, colr in ((RISK, STATUS["Critical"]), (WATCH, STATUS["Medium"]), (HEALTHY, STATUS["Good"])):
    fig.add_bar(y=by_ex.index, x=by_ex[bnd], name=bnd, orientation="h", marker_color=colr,
                hovertemplate="%{y}: %{x} dealers<extra>" + bnd + "</extra>")
fig.update_layout(barmode="stack", title="Dealers by executive")
show(fig, 60 + 34 * len(by_ex))

st.subheader(f"Dealers ({len(v)})")
view = v.assign(band=v["band"].map(lambda x: f"{BAND_ICON[x]} {x}"))
st.dataframe(view[["band", "score", "dealer", "dealer_code", "executive", "reason", "action", "days_since",
                   "trend_pct", "outstanding", "above60", "unpaid_age", "sales_12m"]],
             hide_index=True, use_container_width=True, height=min(600, 38 + 35 * len(view)),
             column_config={
                 "band": "Band", "score": st.column_config.ProgressColumn("Score", min_value=0, max_value=100, format="%d"),
                 "dealer": "Dealer", "dealer_code": "Code", "executive": "Executive", "reason": "Why",
                 "action": "Suggested action", "days_since": st.column_config.NumberColumn("Days since order", format="%d"),
                 "trend_pct": st.column_config.NumberColumn("3-month trend", format="%+.0f%%"),
                 "outstanding": st.column_config.NumberColumn("Outstanding ₹", format="%.0f"),
                 "above60": st.column_config.NumberColumn(">60 days ₹", format="%.0f"),
                 "unpaid_age": st.column_config.NumberColumn("Unpaid age (days)", format="%.0f"),
                 "sales_12m": st.column_config.NumberColumn("12-month sales ₹", format="%.0f")})
download(v, "sunlit_dealer_health")

st.divider()
st.subheader("🔎 Dealer drill-down")
opts = v if not v.empty else sc
pick = st.selectbox("Dealer", opts["dealer_code"].tolist(),
                    format_func=lambda c_: f"{opts.set_index('dealer_code').at[c_, 'dealer']} ({c_})")
r = sc.set_index("dealer_code").loc[pick]
a, bb = st.columns([1, 2])
with a:
    st.markdown(f"### {BAND_ICON[r['band']]} {r['dealer']}")
    st.markdown(f"**Score {r['score']:.0f} / 100** · {r['band']} · executive **{r['executive']}**")
    st.markdown(f"**Why:** {r['reason']}  \n**Action:** {r['action']}")
    st.markdown(
        f"- Last order **{r['last_order']:%d %b %Y}** ({r['days_since']:.0f} days; usual gap {r['usual_gap']:.0f})\n"
        f"- Sales last 3 months {inr(r['sales_3m'])} vs {inr(r['sales_prev3m'])} before ({r['trend_pct']:+.0f}%)\n"
        f"- 12-month sales {inr(r['sales_12m'])} in {r['orders_12m']:.0f} orders\n"
        f"- Outstanding {inr(r['outstanding'])}, of which {inr(r['above60'])} above 60 days\n"
        f"- Unpaid bills average {r['unpaid_age']:.0f} days old (oldest {r['oldest_unpaid']:.0f})"
        + (f"\n- Collected last 3 months {inr(r['collected_3m'])}" if pd.notna(r["collected_3m"]) else ""))
with bb:
    parts = go.Figure(go.Bar(x=[PART_NAME[p] for p in PARTS], y=[r[p] for p in PARTS],
                             marker_color=[STATUS["Good"] if r[p] >= 18 else STATUS["Medium"] if r[p] >= 10 else STATUS["Critical"] for p in PARTS],
                             text=[f"{r[p]:.0f} / 25" for p in PARTS], textposition="outside", cliponaxis=False,
                             hovertemplate="%{x}: %{y:.0f} of 25<extra></extra>"))
    parts.update_layout(title="Score parts (25 each)", yaxis_range=[0, 28])
    show(parts, 260, legend=False)
    h = dealer_history(sales, pick)
    fig = go.Figure(go.Bar(x=h["month"], y=h["amount"], marker_color=SERIES[0], hovertemplate="%{x|%b %Y}: ₹%{y:,.0f}<extra></extra>"))
    fig.update_layout(title="Monthly billing (last 12 months)")
    show(money_axis(fig), 260, legend=False)

with st.expander("How the score is worked out"):
    rr = DH["rules"]
    st.markdown(f"""
Four parts, 25 points each, added up to 100:

| Part | Full 25 points | 0 points |
|---|---|---|
| Order recency (days since last order ÷ the dealer's usual reorder gap) | on time ({rr['recency'][0]:g}×) | {rr['recency'][1]:g}× the usual gap |
| Sales trend (last 3 months vs the 3 months before) | flat or up | {rr['trend'][1]}% |
| Overdue share (part of outstanding above 60 days) | 0% | {rr['overdue'][1]}% or more |
| Payment delay (how old the unpaid bills are, amount-weighted) | {rr['delay'][0]} days | {rr['delay'][1]} days or more |

**Healthy** {DH['healthy_min']}+ · **Watch** {DH['watch_min']}–{DH['healthy_min'] - 1} · **At Risk** below {DH['watch_min']}.
Any dealer with ₹{DH['at_risk_above60']:,} or more above 60 days is At Risk regardless of score.
Payment delay matches today's outstanding against the dealer's latest bills (with {round((DH['gst_factor'] - 1) * 100)}% GST added),
newest first — a dealer who pays on time only owes recent bills.
""")
