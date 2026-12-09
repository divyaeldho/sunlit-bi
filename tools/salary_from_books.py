"""
Salary + benefits paid per Sunlit month (26th–25th), from the Tally bank & cash books in
"Tally Uploads (Order Management)" — salary, EPF, ESI, director's remuneration, bonus.
Prints a table; used to fill the Monthly Health Audit Inputs tab.
"""
import re
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from brief_job import local_secrets                # noqa: E402
from core.cashflow import month_label, sunlit_month  # noqa: E402
from core.config import HEALTH                      # noqa: E402
from core.data import SheetReader, grid_to_df, pick, to_date, to_num  # noqa: E402

BOOKS = ["FED_2026", "SBI_2026", "HDFC_2026", "Cash_2026"]
book = SheetReader(local_secrets())._gc.open_by_key("1B9Uh7ZhzotAnMVWSgtVqce4sbVK-BeD8hE8j1LYj8WU")
pat = re.compile(HEALTH["team_cost_parties"], re.I)
frames = []
for tab in BOOKS:
    d = grid_to_df(book.worksheet(tab).get_all_values(), "Particulars")
    f = pd.DataFrame({"date": to_date(d[pick(d, "Date")]), "party": d[pick(d, "Particulars")].astype(str),
                      "vtype": d[pick(d, "Vch Type")].astype(str),
                      "dep": to_num(d[pick(d, "Deposit", "Debit")]).fillna(0), "wd": to_num(d[pick(d, "Withdrawal", "Credit")]).fillna(0)})
    f = f.dropna(subset=["date"])
    f = f[f["party"].str.contains(pat) & ~f["vtype"].str.contains("contra", case=False)]
    f["book"] = tab
    print(f"{tab}: {f['date'].min()} .. {f['date'].max()}, {len(f)} salary-type lines")
    frames.append(f)
a = pd.concat(frames)
a["net"] = a["wd"] - a["dep"]
a["month_end"] = a["date"].map(lambda x: sunlit_month(x)[1])
print("\nBy party (all months):")
print(a.groupby("party")["net"].agg(["count", "sum"]).sort_values("sum", ascending=False).head(25).to_string())
m = a.groupby("month_end")["net"].sum()
print("\nSalary + benefits paid per Sunlit month:")
for me, v in m.items():
    print(f"{month_label(sunlit_month(me)[0], me)}\t{v:,.0f}")
