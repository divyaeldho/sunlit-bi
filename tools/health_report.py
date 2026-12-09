"""
Print the Monthly Health Audit (12 Key Numbers) for the latest completed Sunlit month — a quick check
that runs without the BI app (GitHub Actions → "Sunlit health audit check").

    python tools/health_report.py            # latest completed month
    python tools/health_report.py 2026-11-25 # a given month-end (25th)
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from brief_job import local_secrets                      # noqa: E402
from core.cashpulse import monthly_rollup                 # noqa: E402
from core.data import load_all                            # noqa: E402
from core.health import ICON, audit, completed_months     # noqa: E402

b = load_all(local_secrets())
for h in b.health:
    if h["source"] in ("sales_all", "sales_all_old", "health_inputs", "health_groups", "outstanding", "cashflow"):
        print(f"{h['source']:15} {h['status']:8} rows={h['rows']} {h['detail']}")
sales, cf = b.get("sales_all"), b.get("cashflow")
cp = b.get("cash_parties")
print(f"cash_parties: {len(cp)} lines" + (f", {cp['date'].min():%d-%b} to {cp['date'].max():%d-%b}" if not cp.empty else ""))
if not cp.empty:
    sal = cp[cp["party"].str.contains("salar|remun|pf|esi", case=False, na=False)]
    print(sal.groupby(["party", "side"])["amount"].agg(["count", "sum"]).head(15).to_string())
if sales.empty:
    sys.exit("No all-sales data — share Tally Uploads (Order Management) with the service account.")
print(f"sales: {sales['date'].min():%d-%b-%Y} to {sales['date'].max():%d-%b-%Y}, {len(sales)} lines")
m = pd.Timestamp(sys.argv[1]) if len(sys.argv) > 1 else completed_months(sales)[0]
a = audit(m, sales=sales, inputs=b.get("health_inputs"), outstanding=b.get("outstanding"),
          cash_monthly=monthly_rollup(cf) if not cf.empty else pd.DataFrame(), cashflow=cf, groups=b.get("health_groups"),
          os_project=b.get("os_project"), cash_parties=b.get("cash_parties"))
print(f"\n{a['label']}: window {a['window'][0]:%d-%b-%Y}..{a['window'][1]:%d-%b-%Y}  greens {a['greens']}/12  rated {a['rated']}")
for _, r in a["gauges"].iterrows():
    print(f"{ICON[r['status']]} {r['group']:6} {r['name']:28} {r['display']:>14}  {r['note']}")
print("\nTop customers:")
print((a["top_customers"] / a["revenue"] * 100).round(1).head(8).to_string())
