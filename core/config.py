"""
Sunlit BI — central configuration.

Everything a non-programmer may need to change lives here:
  * which Google Sheet / tab feeds each module
  * alert thresholds
  * who owns each alert (Data -> Risk -> Alert -> OWNER -> Action)
"""

# ---------------------------------------------------------------------------
# 1. DATA SOURCES  (Google Sheet ID = the long code in the sheet's URL)
# ---------------------------------------------------------------------------
SHEETS = {
    # Sales invoice lines (Tally sales register, item-wise, with Purchase Rate & Margin)
    "sales": {
        "sheet_id": "1NsMIx-aL_eD6di06Q_0eM5lRRnLhoaiXzjzDwf1RfPM",   # Sunlit_Sales_Intelligence
        "tab": "Dealer_Sales",
        "header_hint": "Voucher Number",
    },
    # Dealer master -> executive mapping
    "customers": {
        "sheet_id": "1NsMIx-aL_eD6di06Q_0eM5lRRnLhoaiXzjzDwf1RfPM",
        "tab": "SI_Customer_Master",
        "header_hint": "Dealer Code",
    },
    # Monthly executive targets
    "exec_targets": {
        "sheet_id": "1NsMIx-aL_eD6di06Q_0eM5lRRnLhoaiXzjzDwf1RfPM",
        "tab": "SI_Executive_Performance",
        "header_hint": "Executive",
    },
    # Raw-material stock position, coverage, reorder status
    "rm_stock": {
        "sheet_id": "1jZ1julwHS8jbt8CQAALabhmWusQLLhD0H-Nx3mSCFnQ",   # Inventory Purchase Management Ver2.1
        "tab": "RM_Purch",
        "header_hint": "Item Code",
    },
    # OPTIONAL — Tally Purchase Register (item-wise). Paste the export into this tab.
    "purchases": {
        "sheet_id": "1jZ1julwHS8jbt8CQAALabhmWusQLLhD0H-Nx3mSCFnQ",
        "tab": "Purchase_Register",
        "header_hint": "Date",
        "optional": True,
    },
    # Finished-goods PHYSICAL stock + rate (live FG app stock)
    "fg_stock": {
        "sheet_id": "1E_hFuqEpWCIUZhSiLwJNaY7IOZQ5MV1ex_6F6Szns98",   # FG Inventory Management - Sunlit
        "tab": "FG_Stock",
        "header_hint": "Item Code",
    },
    # Finished-goods SALES history from Tally (14D / 30D / 60D / 90D / 180D / 365D)
    "fg_sales": {
        "sheet_id": "1E_hFuqEpWCIUZhSiLwJNaY7IOZQ5MV1ex_6F6Szns98",   # FG Inventory Management - Sunlit
        "tab": "Sale_in-Days",
        "header_hint": "Code",
    },
    # Dealer outstanding (Tally) with 0-60 / >60 day split
    "outstanding": {
        "sheet_id": "1xNglpPFKWeClLISdnQ_fQcL5QoYt_xksZAfrcPvbFso",   # Dealer Discounts Management Ver4
        "tab": "Outstanding@Tally",
        "header_hint": "Dealer Code",
    },
    # Collections received (bank + cash, combined)
    "collections": {
        "sheet_id": "1xNglpPFKWeClLISdnQ_fQcL5QoYt_xksZAfrcPvbFso",
        "tab": "Combined",
        "header_hint": "Dealer Code",
    },
    # Monthly Health Audit — ALL Tally sales (dealers, projects, service), "Tally Uploads (Order Management)".
    #   FY 2024-25 is in the "Copy of ..." tab, FY 2025-26 onwards in "Sales_2025-26".
    #   Share that sheet with the service account (Viewer).
    "sales_all_old": {
        "sheet_id": "1B9Uh7ZhzotAnMVWSgtVqce4sbVK-BeD8hE8j1LYj8WU",   # Tally Uploads (Order Management)
        "tab": "Copy of Sales_2025-26",
        "header_hint": "Voucher Number",
        "optional": True,
    },
    "sales_all": {
        "sheet_id": "1B9Uh7ZhzotAnMVWSgtVqce4sbVK-BeD8hE8j1LYj8WU",
        "tab": "Sales_2025-26",
        "header_hint": "Voucher Number",
        "optional": True,
    },
    # Monthly Health Audit — project & industry receivables (Tally group summary, "Grand Total" row)
    "os_project": {
        "sheet_id": "1B9Uh7ZhzotAnMVWSgtVqce4sbVK-BeD8hE8j1LYj8WU",   # Tally Uploads (Order Management)
        "tab": "OS Project",
        "header_hint": "Particulars",
        "optional": True,
    },
    # Monthly Health Audit — numbers entered by Finance / Robin sir each month (one row per Sunlit month)
    "health_inputs": {
        "sheet_id": "1hBJjDO5IJQGlvP6ABahARW19XlkzmX63j6x1LZil9AQ",   # Monthly Health Audit – Sunlit
        "tab": "Inputs",
        "header_hint": "Month (26th–25th)",
        "optional": True,
    },
    "health_groups": {
        "sheet_id": "1hBJjDO5IJQGlvP6ABahARW19XlkzmX63j6x1LZil9AQ",
        "tab": "Customer_Groups",
        "header_hint": "Party name contains",
        "optional": True,
    },
    # Phase 2 — Alert Action Tracker (Apps Script raises alerts; owners log actions in its web form)
    #   Share this sheet with the service account (Viewer) so the BI can read it.
    "alert_log": {
        "sheet_id": "1o20aFD-aYqr1wrWdYGh3-tmNhBJudfqrkFsb2X0hCMs",   # Sunlit Alert Tracker
        "tab": "Alert_Log",
        "header_hint": "Alert ID",
        "optional": True,
    },
}

# Target: every alert gets an action within this many days (same as Config → ACT_WITHIN_DAYS in the tracker)
ACT_WITHIN_DAYS = 7
ACT_TARGET_PCT = 80          # weekly "acted within 7 days" % the management view treats as on-track

# Finance "Daily report on cash flow" — ONE TAB PER DAY (03.10, 01.10 ...), read by core/cashflow.py
CASHFLOW = {
    "sheet_id": "1MrTfl5knMNEZq6CE6zXhacJ4dWuopnh0womyH6Gf6RA",   # Daily report on cash flow
    # Cash Flow Auto Report — its day tabs are rebuilt with late Tally entries, so they win over the
    # snapshot copies above for the same date. The BI service account needs Viewer on this sheet.
    "auto_sheet_id": "1agWFjpNX-eICBud8bgiSeceSq6OJj9ljxVQmS2lqZvU",
    "max_tabs": 200,          # read only the latest N daily tabs (all in one API call)
}

# Monday Cash Pulse + monthly roll-up (core/cashpulse.py, pulse_job.py)
#   Sunlit month = 26th to 25th. Weeks = Monday to Saturday.
#   targets: (first Sunlit-month start it applies from, ₹ monthly net operating cash flow target).
#   The month tracker on the Cash Flow / Finance pages uses these too — the current month is picked automatically.
CASH_PULSE = {
    "month_start_day": 26,
    "targets": [("2000-01-01", 500000), ("2026-10-26", 1500000)],
    "od_util_alert_pct": 80,          # flag an OD account used above this %
    "freeze_tab": "Cash_Pulse_Weekly",  # written by pulse_job.py in the "Daily report on cash flow" sheet
}

# Monthly Health Audit — 12 Key Numbers (King Maker 21.11.2026). Rolling 12 Sunlit months vs the 12 before.
#   Each gauge: (green rule, amber rule) — anything else is red. See core/health.py.
HEALTH = {
    "green_needed": 8,                    # 8+ greens = strong business
    "flat_band_pct": 1.0,                 # revenue growth within ±1% counts as "unchanged" (amber)
    "opex_months": 3,                     # Cash months: average operating outflow of the last N months
    "count_od_headroom_as_cash": False,   # Cash months: add unused OD limit to cash? (lecture: no)
    "default_staff": 44,                  # used until Staff count is entered on the Inputs tab
    "exclude_parties": ["COUNTER SALE", "CASH", "SERVICE CHARGES"],   # not real customers (concentration / repeat)
    "service_business": False,            # Team cost %: general business thresholds (30 / 45)
    # Team cost % when Salary + benefits is not entered: payments in the daily cash flow report to parties matching this
    "team_cost_parties": r"salary(?!\s*advance)|remuneration|\bepf\b|\bpf\b|provident|\besi\b|bonus|gratuity",
}

# Dealer Health & Risk Score (BI Phase 3) — core/dealer_health.py, dealer_health_job.py
#   rules: (score-25 value, score-0 value) for each part; straight line between.
DEALER_HEALTH = {
    "active_days": 365,           # active = ordered within this many days ...
    "min_sales_12m": 25000,       # ... and billed at least this much in 12 months (₹, before GST)
    "gst_factor": 1.18,           # bills in the sales data are before GST; outstanding includes GST
    "min_gap_days": 7,            # usual reorder gap never taken below this
    "rules": {
        "recency": (1.0, 3.0),    # days since last order ÷ usual gap: on time = 25, 3x late = 0
        "trend":   (0, -50),      # last 3 months vs previous 3 (%): flat or up = 25, -50% = 0
        "overdue": (0, 50),       # % of outstanding above 60 days: 0% = 25, 50%+ = 0
        "delay":   (30, 90),      # amount-weighted age of unpaid bills (days): 30 = 25, 90+ = 0
    },
    "healthy_min": 70,
    "watch_min": 45,
    "at_risk_above60": 100000,    # ₹ above 60 days at or over this = At Risk whatever the score
    "weekly_sheet_id": "1ui5OlkepJxdC5sH1Qd_w3p-KOYHd3-XpfoAmFCRFl0A",   # "Dealer Health – Sunlit" sheet (Weekly_AtRisk tab), written by dealer_health_job.py
}

# Minutes to cache sheet data before re-reading Google Sheets
CACHE_MINUTES = 30

# ---------------------------------------------------------------------------
# 2. ALERT THRESHOLDS
# ---------------------------------------------------------------------------
THRESHOLDS = {
    # Sales
    "sales_decline_pct": 20,          # category/executive last-30D vs prior-30D drop (%)
    "sales_decline_min_value": 50000, # ignore categories smaller than this in prior 30D (₹)
    "dealer_silent_gap_mult": 1.5,    # key dealer silent > 1.5 x their normal reorder gap
    "dealer_key_min_12m": 200000,     # "key dealer" = last-12M billing above this (₹)
    "low_margin_pct": 15,             # invoice line margin below this % of amount
    "high_discount_pct": 10,          # line discount above this %
    "anomaly_z": 2.5,                 # daily-sales anomaly z-score
    # Inventory
    "fg_stockout_days": 7,            # FG with < N days of stock while still selling
    "fg_slow_days": 180,              # FG with > N days of stock = slow-moving
    "rm_min_value_alert": 0,          # only alert RM shortages above this ₹ (0 = all)
    # Purchase
    "price_variation_pct": 5,         # latest purchase rate vs previous average (%)
    # Receivables
    "overdue_min_value": 25000,       # dealer >60-day dues above this (₹)
    "overdue_critical_value": 100000, # dealer >60-day dues above this = critical
    # Cash flow (Finance KPIs: net cash flow positive every week, operating cash flow >= ₹5 L / week)
    "weekly_net_target": 500000,      # ₹ net cash flow target per week
    "cash_cover_min": 1.5,            # closing funds should be >= 1.5 x next-7-day obligations
    "cash_drop_pct": 25,              # closing funds down more than this % vs ~30 days ago
    "recon_gap_min": 10000,           # opening + in - out vs closing mismatch worth flagging (₹)
    "unplanned_payment_pct": 50,      # actual payments above plan by more than this % (last 30 days)
    "cash_report_stale_days": 2,      # report older than this many days (vs latest sales date)
}

# ---------------------------------------------------------------------------
# 3. ALERT OWNERS  (edit names/emails freely)
# ---------------------------------------------------------------------------
OWNERS = {
    "Purchase":   {"name": "Aneesh", "email": ""},
    "Production": {"name": "Bincy", "email": ""},
    "Sales":      {"name": "Subhin", "email": ""},
    "Finance":    {"name": "Dhaya",  "email": ""},
    "Management": {"name": "Robin",  "email": ""},
}

COMPANY = "Sunlit Electro Controls Pvt. Ltd."

# ---------------------------------------------------------------------------
# 4. PAGES & ROLE-BASED ACCESS
# ---------------------------------------------------------------------------
# Every page in the app: key -> (file, menu label, icon)
PAGES = {
    "exec":        ("Executive_Dashboard.py",               "Executive Dashboard",      "☀️"),
    "finance":     ("pages/7_Finance_Dashboard.py",          "Finance Dashboard",        "🏦"),
    "sales":       ("pages/1_Sales_Intelligence.py",         "Sales Intelligence",       "📈"),
    "purchase":    ("pages/2_Purchase_Intelligence.py",      "Purchase Intelligence",    "🛒"),
    "inventory":   ("pages/3_Inventory_Intelligence.py",     "Inventory Intelligence",   "📦"),
    "receivables": ("pages/4_Receivables_Intelligence.py",   "Receivables Intelligence", "💰"),
    "alerts":      ("pages/5_Alerts_and_AI_Brief.py",        "Alerts & AI Brief",        "🧠"),
    "cashflow":    ("pages/6_Cash_Flow_Monitor.py",          "Cash Flow Monitor",        "💵"),
    "actions":     ("pages/8_Action_Loop.py",                "Alert Action Loop",        "✅"),
    "health":      ("pages/9_Monthly_Health_Audit.py",       "Monthly Health Audit",     "🩺"),
    "dealer_health": ("pages/10_Dealer_Health.py",           "Dealer Health",            "🩹"),
}

# Which pages each role may open (first one = landing page). None = every page.
#   The password for each role is set in secrets:  APP_PASSWORD  = management (all pages)
#                                                  [ROLE_PASSWORDS] finance = "..."
ROLES = {
    "management": None,
    "finance":    ["finance", "cashflow", "receivables"],
}

# Parties that are in the dealer master but ALSO genuine RM suppliers — keep them in supplier spend.
# (Other dealers in the Purchase Register are returns / buy-backs and are excluded.)
DEALERS_ALSO_SUPPLIERS = ["DYMAT LED LIGHTINGS"]   # aluminium profiles
