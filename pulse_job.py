"""
Monday Cash Pulse freeze — runs every Monday at 1:30 PM IST (after the morning Tally upload and
Dhaya's 12:00 cash flow run). Appends last week's pulse (Mon–Sat) to the 'Cash_Pulse_Weekly' tab
of the "Daily report on cash flow" sheet. A week already frozen is never overwritten, so the
Monday figure stays as reported; the BI page shows how much late entries moved it since.

Usage:
    python pulse_job.py              # freeze last week (skips if already frozen)
    python pulse_job.py --backfill   # freeze every completed week not yet in the tab (first run)
    python pulse_job.py --dry-run    # print only

Needs the BI service account as EDITOR on the "Daily report on cash flow" sheet.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from brief_job import local_secrets            # noqa: E402
from core.cashpulse import (FROZEN_COLS, parse_frozen, pulse_history,  # noqa: E402
                            to_frozen_row, week_start)
from core.config import CASH_PULSE, CASHFLOW   # noqa: E402
from core.data import SheetReader, load_all    # noqa: E402

IST = "Asia/Kolkata"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--backfill", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    now = pd.Timestamp.now(tz=IST).tz_localize(None)
    secrets = local_secrets()
    b = load_all(secrets)
    cf = b.get("cashflow")
    if cf.empty:
        sys.exit("No cash flow data — check the 'cashflow' data source.")

    this_monday = week_start(now)
    hist = pulse_history(cf, upto=this_monday - pd.Timedelta(days=1))
    if hist.empty:
        sys.exit("No completed week found.")
    frozen = b.get("cash_pulse_frozen")
    done = set(frozen["week_start"]) if not frozen.empty else set()
    todo = hist[~hist["week_start"].isin(done)]
    if not args.backfill:
        todo = todo[todo["week_start"] == this_monday - pd.Timedelta(days=7)]
    if todo.empty:
        print("Nothing to freeze (already frozen or no data for last week).")
        return

    rows = [to_frozen_row(p, now) for p in todo.to_dict("records")]
    for r in rows:
        print(dict(zip(FROZEN_COLS, r)))
    if args.dry_run or b.test_mode:
        print("(dry run — nothing written)")
        return

    import gspread
    book = SheetReader(secrets)._gc.open_by_key(CASHFLOW["sheet_id"])
    try:
        ws = book.worksheet(CASH_PULSE["freeze_tab"])
    except gspread.WorksheetNotFound:
        ws = book.add_worksheet(CASH_PULSE["freeze_tab"], rows=500, cols=len(FROZEN_COLS))
        ws.append_row(FROZEN_COLS, value_input_option="RAW")
        ws.freeze(rows=1)
    ws.append_rows(rows, value_input_option="RAW")   # RAW: dates stay dd-mm-yyyy text
    print(f"Frozen {len(rows)} week(s) into '{CASH_PULSE['freeze_tab']}'.")


if __name__ == "__main__":
    main()
