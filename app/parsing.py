"""
parsing.py - small functions that turn messy BlueTide text into clean values.

Each function does ONE thing and has no side effects, so each is easy to test
(we do that in Phase 5).
"""
# Used by: cleaning.py. Tests: test_parsing.py.
import re

import numpy as np
import pandas as pd

LB_PER_KG = 2.20462


def clean_code(series: pd.Series) -> pd.Series:
    """' shr-1620 ' -> 'SHR-1620'. Item codes come with stray spaces and mixed case."""
    return series.astype("string").str.strip().str.upper()


def parse_dates(series: pd.Series) -> pd.Series:
    """
    BlueTide mixes two date styles in the same column:
      '2026-11-15'  (year first)
      '01/04/2026'  (US style month/day/year)
    We checked the data: in the slash dates the first number never goes above 4
    and the second goes up to 31, so they are month/day/year, not day/month.
    """
    s = series.astype("string").str.strip()
    iso = pd.to_datetime(s, format="%Y-%m-%d", errors="coerce")
    us = pd.to_datetime(s, format="%m/%d/%Y", errors="coerce")
    return iso.fillna(us)


def parse_pack_lb(text) -> float | None:
    """
    How many pounds are in one case? Pack size is whatever someone typed:
      '10 lb cs' -> 10      '4x2.5lb' -> 10      '10/2#' -> 20
      '5kg' -> 11.02        '10#' -> 10          '5 x 2 lb' -> 10
    'per lb' and 'catch wt' are sold by the pound, so there is no case size (None).
    """
    if text is None or pd.isna(text):
        return None
    t = str(text).strip().lower()
    if "catch" in t or t.startswith("per"):
        return None
    # optional "count x" or "count /", then a size, then a unit (lb, # or kg)
    m = re.search(r"(?:(\d+(?:\.\d+)?)\s*[x/]\s*)?(\d+(?:\.\d+)?)\s*(lb|#|kg)", t)
    if not m:
        return None
    count = float(m.group(1)) if m.group(1) else 1.0
    size = float(m.group(2))
    if m.group(3) == "kg":
        size *= LB_PER_KG
    return round(count * size, 2)


def parse_lead_time_days(value) -> float | None:
    """
    BlueTide vendor lead times: '56', '14', '1', '2-3 wks', or blank.
    '2-3 wks' -> 21 (we take the longer end: running out hurts more than overstock).
    """
    if value is None or pd.isna(value):
        return None
    t = str(value).strip().lower()
    nums = [float(n) for n in re.findall(r"\d+(?:\.\d+)?", t)]
    if not nums:
        return None
    n = max(nums)
    return n * 7 if "wk" in t or "week" in t else n


def normalize_status(value) -> str:
    """'A', 'active', 'Active' -> ACTIVE.  'DISC', 'Discontinued' -> DISCONTINUED.  Blank -> UNKNOWN."""
    if value is None or pd.isna(value):
        return "UNKNOWN"
    t = str(value).strip().lower()
    if t in ("a", "active"):
        return "ACTIVE"
    if t in ("disc", "discontinued"):
        return "DISCONTINUED"
    return "UNKNOWN"


def uom_factor(from_uom: pd.Series, to_uom: pd.Series, lb_per_case: pd.Series) -> np.ndarray:
    """
    Multiplier to convert a quantity from one unit to another.
      CS -> LB : multiply by pounds per case
      LB -> CS : divide by pounds per case
    Same unit -> 1. If we don't know the case size the result is NaN (visible, not hidden).
    """
    f = from_uom.to_numpy(dtype=object)
    t = to_uom.to_numpy(dtype=object)
    lb = lb_per_case.to_numpy(dtype=float)
    return np.select(
        [f == t, (f == "CS") & (t == "LB"), (f == "LB") & (t == "CS")],
        [1.0, lb, 1.0 / lb],
        default=np.nan,
    )
