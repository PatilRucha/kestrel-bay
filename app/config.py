"""
config.py - every business number in ONE place.

Half of what Dana knows lives in her head (Walt said so on the call).
This file is where that knowledge gets written down. To change a rule,
change it here; nothing else in the code needs to move.
"""
import pandas as pd

# "Today" for the whole app. The assignment says to treat Monday Nov 16, 2026
# as today, so we never call the computer's clock.
TODAY = pd.Timestamp("2026-11-16")

# --- Which stock counts -------------------------------------------------
# These two "pretend locations" show up as on hand but cannot be sold.
NOT_SELLABLE_LOCATIONS = {"QA-HOLD", "DAMAGED"}
HARBOR = "HCS"  # Harbor Cold Storage: charged by the pallet, so it costs money

# --- Real lead times in days (Dana's numbers, not BlueTide's) -----------
# Vietnam: "ten to twelve weeks" -> 11 weeks (middle). BlueTide still says 8.
# Chile: "about six weeks" (BlueTide has nothing). Canada: "about two weeks".
# ASP (Alaska) and OCN: no new info from Dana, so we keep BlueTide's number.
# DLC (Maine lobster): BlueTide says "2-3 wks", we take the longer end.
# BBD (day boats): fresh, out of scope.
LEAD_TIME_DAYS = {
    "BXE": 77,
    "AFS": 42,
    "MNP": 14,
    "ASP": 28,
    "DLC": 21,
    "OCN": 45,
    "BBD": 1,
}

# Extra stock Dana likes on top, "because ships slip".
# Imports ~2 weeks, Canada "less" (we assume 1 week), domestic 1 week.
SAFETY_DAYS = {"BXE": 14, "AFS": 14, "OCN": 14, "MNP": 7, "ASP": 7, "DLC": 7}
DEFAULT_SAFETY_DAYS = 7

# --- Demand and status rules -------------------------------------------
RECENT_DEMAND_DAYS = 56   # "what we are selling now" = the last 8 weeks
WATCH_EXTRA_DAYS = 14     # amber if cover is within 2 weeks of the red line
REVIEW_DAYS = 7           # suggested order covers one extra week (next Monday)
STALE_DAYS = 90           # no real sale for this long = "maybe we stopped buying it"
GAP_TOLERANCE_DAYS = 7    # ignore stock-out gaps shorter than a week (PO dates are rough)

# --- Shelf life ---------------------------------------------------------
# Customers won't take frozen product with less than 6 months left.
EXPIRY_LINE_MONTHS = 6
# Harbor stock that would take longer than this to sell is flagged "slow".
HARBOR_SLOW_DAYS = 90
