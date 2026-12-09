"""
Weekly At-Risk dealer list — every Monday 1:45 PM IST.

  1. Scores every active dealer (core/dealer_health.py).
  2. Appends this week's At-Risk dealers to the 'Weekly_AtRisk' tab of "Dealer Health – Sunlit"
     (executives fill 'Action taken' / 'Status' there). A week already written is skipped.
  3. Emails the list to DEALER_HEALTH_TO (Subhin, Robin sir) if SMTP_USER / SMTP_APP_PASSWORD are set.

    python dealer_health_job.py             # write + email
    python dealer_health_job.py --dry-run   # print only
"""
from __future__ import annotations

import argparse
import smtplib
import sys
from email.message import EmailMessage
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from brief_job import cfg, local_secrets                    # noqa: E402
from core.cashpulse import week_start                        # noqa: E402
from core.config import DEALER_HEALTH as DH                  # noqa: E402
from core.data import SheetReader, load_all                  # noqa: E402
from core.dealer_health import RISK, WATCH, band_counts, score_dealers  # noqa: E402

TAB = "Weekly_AtRisk"


def rupees(x):
    return f"₹{x:,.0f}"


def html_table(df: pd.DataFrame) -> str:
    rows = "".join(
        f"<tr><td>{r.dealer}</td><td>{r.executive}</td><td style='text-align:right'>{r.score:.0f}</td>"
        f"<td>{r.reason}</td><td>{r.action}</td><td style='text-align:right'>{rupees(r.outstanding)}</td>"
        f"<td style='text-align:right'>{rupees(r.above60)}</td></tr>" for r in df.itertuples())
    return ("<table border='1' cellpadding='5' cellspacing='0' style='border-collapse:collapse;font-family:Arial;font-size:13px'>"
            "<tr style='background:#f2f2f2'><th>Dealer</th><th>Executive</th><th>Score</th><th>Why</th>"
            "<th>Suggested action</th><th>Outstanding</th><th>&gt;60 days</th></tr>" + rows + "</table>")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    secrets = local_secrets()
    b = load_all(secrets)
    sc = score_dealers(b.get("sales"), b.get("customers"), b.get("outstanding"), b.get("collections"), today=b.as_of)
    if sc.empty:
        sys.exit("No dealers scored — check the sales source.")
    wk = week_start(pd.Timestamp.now(tz="Asia/Kolkata").tz_localize(None))
    risk = sc[sc["band"] == RISK].sort_values(["executive", "score"])
    cnt = band_counts(sc)
    print(f"Week {wk:%d-%m-%Y}: {len(sc)} dealers · {cnt}")
    print(risk[["dealer", "executive", "score", "reason", "action"]].to_string(index=False))
    if args.dry_run or b.test_mode:
        print("(dry run — nothing written or sent)")
        return

    # 1. sheet
    sid = DH["weekly_sheet_id"]
    if sid:
        ws = SheetReader(secrets)._gc.open_by_key(sid).worksheet(TAB)
        done = {r[0] for r in ws.get_all_values()[1:] if r}
        if f"{wk:%d-%m-%Y}" in done:
            print("This week is already in the sheet — not appended again.")
        else:
            rows = [[f"{wk:%d-%m-%Y}", r.dealer_code, r.dealer, r.executive, r.band, int(r.score), r.reason, r.action,
                     int(r.days_since), round(float(r.trend_pct)), round(float(r.outstanding)), round(float(r.above60)),
                     round(float(r.unpaid_age)), "", "Open", ""] for r in risk.itertuples()]
            if rows:
                ws.append_rows(rows, value_input_option="RAW")
            print(f"Appended {len(rows)} At-Risk dealers to '{TAB}'.")

    # 2. email
    user, pw, to = cfg(secrets, "SMTP_USER"), cfg(secrets, "SMTP_APP_PASSWORD"), cfg(secrets, "DEALER_HEALTH_TO")
    if not (user and pw and to):
        print("Email skipped — set SMTP_USER, SMTP_APP_PASSWORD and DEALER_HEALTH_TO to send it.")
        return
    url = cfg(secrets, "DASHBOARD_URL")
    msg = EmailMessage()
    msg["Subject"] = f"Sunlit – At-Risk dealers, week of {wk:%d %b %Y} ({len(risk)})"
    msg["From"], msg["To"] = user, to
    body = (f"<p>Dealer Health this week: <b>{cnt.get(RISK, 0)} At Risk</b>, {cnt.get(WATCH, 0)} Watch, "
            f"{cnt.get('Healthy', 0)} Healthy (of {len(sc)} active dealers).</p>"
            f"<p>Please act on the dealers below this week and note the action taken in the "
            f"<a href='https://docs.google.com/spreadsheets/d/{sid}'>Dealer Health sheet</a>.</p>"
            + html_table(risk)
            + (f"<p>Full list and drill-down: <a href='{url}'>Sunlit BI → Dealer Health</a></p>" if url else ""))
    msg.set_content("At-Risk dealer list — open in an HTML mail client.")
    msg.add_alternative(body, subtype="html")
    msg.add_attachment(risk.to_csv(index=False).encode("utf-8"), maintype="text", subtype="csv",
                       filename=f"at_risk_dealers_{wk:%Y%m%d}.csv")
    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as s:
        s.login(user, pw)
        s.send_message(msg)
    print(f"Emailed to {to}.")


if __name__ == "__main__":
    main()
