"""
calc.py - the business logic. No web, no database: just numbers.

Two questions for Dana's Monday screen:

  1. RUNNING OUT  ->  order_board()
       days of cover = (sellable stock - booked orders + open POs) / daily demand
       ORDER NOW     if cover < lead time + safety days
       PO TOO LATE   if we run dry before the open PO is due to land
       NO RECENT SALES  if nothing has really sold in 90 days (maybe we stopped buying it)

  2. STUCK WITH   ->  stuck_lots()
       lots that are expired, inside the 6-month line, or will be before they sell,
       plus slow-moving stock sitting at Harbor

  3. WHY?         ->  explain_item()
       every number behind one item, so Dana can check it against her spreadsheet

All quantities are in the item's own unit (cases for most, pounds for salmon sides,
pollock blocks), already converted by cleaning.py.
"""
# Used by: main.py (board at startup, item page per click). Tests: test_logic.py.
import math

import numpy as np
import pandas as pd

from app import config
from app.cleaning import Cleaned


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
# Adds up a quantity per item. An empty table gives an empty result instead of an error.
def _sum_by_item(df: pd.DataFrame, col: str = "qty_base") -> pd.Series:
    return df.groupby("item_code")[col].sum() if len(df) else pd.Series(dtype=float)


def _demand_rows(c: Cleaned) -> pd.DataFrame:
    """Only real demand: no transfers, samples, returns, cancelled or one-off lines."""
    s = c.sales
    return s[(s["kind"] == "demand") & s["in_scope"]]


def _rate_in_window(demand: pd.DataFrame, code: str, start, end) -> float:
    """Average units per day for one item between start (included) and end (excluded)."""
    days = (end - start).days
    if days <= 0:
        return 0.0
    d = demand[(demand["item_code"] == code) & (demand["ship_dt"] >= start) & (demand["ship_dt"] < end)]
    return float(d["qty_base"].sum()) / days


# ---------------------------------------------------------------------------
# 1. RUNNING OUT
# ---------------------------------------------------------------------------
def order_board(c: Cleaned, today: pd.Timestamp = config.TODAY) -> pd.DataFrame:
    """One row per active frozen item, with a status: ORDER NOW / WATCH / OK / NO DEMAND."""
    items = c.items[c.items["in_scope"]]
    demand = _demand_rows(c)

    sellable = _sum_by_item(c.lots[c.lots["sellable"]])
    held = _sum_by_item(c.lots[c.lots["in_scope"] & (c.lots["location"] == "QA-HOLD")])
    damaged = _sum_by_item(c.lots[c.lots["in_scope"] & (c.lots["location"] == "DAMAGED")])
    expired = _sum_by_item(c.lots[c.lots["in_scope"] & (c.lots["not_sellable_reason"] == "expired")])
    under6 = _sum_by_item(c.lots[c.lots["in_scope"] & (c.lots["not_sellable_reason"] == "under 6 months left")])
    booked = _sum_by_item(c.sales[(c.sales["kind"] == "booked") & c.sales["in_scope"]])
    incoming = _sum_by_item(c.pos)
    last_sale = demand.groupby("item_code")["ship_dt"].max()
    first_arrival = c.pos.groupby("item_code")["est_arrival"].min()
    overdue = c.pos.groupby("item_code")["overdue_days"].max()

    rows = []
    for code, it in items.iterrows():
        v = c.vendors.loc[it["vendor_code"]]
        lead, safety = float(v["lead_days"]), float(v["safety_days"])
        need_days = lead + safety

        on_hand = float(sellable.get(code, 0.0))
        book = float(booked.get(code, 0.0))
        inc = float(incoming.get(code, 0.0))
        usable_now = on_hand - book                 # what we could actually promise today
        position = usable_now + inc                 # ...plus what is already on the water

        # Demand. "Recent" = last 8 weeks. "Same season" = what we sold last year
        # over the window we are planning for (this catches Lent and the holidays).
        # We plan with the HIGHER of the two, because running out hurts more.
        recent = _rate_in_window(demand, code, today - pd.Timedelta(days=config.RECENT_DEMAND_DAYS), today)
        ly_start = today - pd.Timedelta(days=365)
        last_year = _rate_in_window(demand, code, ly_start, ly_start + pd.Timedelta(days=need_days))
        rate = max(recent, last_year)

        # never show negative days: if booked orders exceed stock we are already oversold
        if rate > 0:
            cover_now = max(usable_now, 0.0) / rate
            cover_po = max(position, 0.0) / rate
        else:
            cover_now = cover_po = math.inf

        stale_days = (today - last_sale[code]).days if code in last_sale.index else None
        no_recent_sales = stale_days is None or stale_days > config.STALE_DAYS

        # Does stock run dry before the next PO is due to land? (PO dates are rough:
        # we estimate arrival = order date + real lead time, and ignore small gaps.)
        po_in_days = None
        if code in first_arrival.index:
            po_in_days = max(0, (first_arrival[code] - today).days)
        # Why "PO too late" exists: SHR-1620 looks fine on totals (stock + PO), but the stock
        # runs dry weeks before its PO lands. Totals alone would hide that empty stretch.
        gap_days = (po_in_days - cover_now) if (po_in_days is not None and rate > 0) else 0
        gap = gap_days > config.GAP_TOLERANCE_DAYS

        if no_recent_sales:
            status = "NO RECENT SALES"   # do not suggest ordering something that stopped selling
        elif cover_po < need_days:
            status = "ORDER NOW"
        elif gap:
            status = "PO TOO LATE"       # ordering more will not help; expedite or warn Marco
        elif cover_po < need_days + config.WATCH_EXTRA_DAYS:
            status = "WATCH"
        else:
            status = "OK"

        # How much to order so that we are covered for lead time + safety + one review week.
        target = rate * (need_days + config.REVIEW_DAYS)
        suggest = max(0, math.ceil(target - position)) if (rate > 0 and not no_recent_sales) else 0

        rows.append(
            {
                "item_code": code,
                "description": it["description"],
                "category": it["category"],
                "vendor_code": it["vendor_code"],
                "country": v["country"],
                "uom": it["base_uom"],
                # stock
                "sellable_on_hand": on_hand,
                "booked": book,
                "usable_now": usable_now,
                "open_po": inc,
                "position": position,
                "on_hold": float(held.get(code, 0.0)),
                "damaged": float(damaged.get(code, 0.0)),
                "expired": float(expired.get(code, 0.0)),
                "under_6mo": float(under6.get(code, 0.0)),
                # demand
                "recent_rate": recent,
                "last_year_rate": last_year,
                "rate": rate,
                "rate_basis": "last year's same weeks" if last_year > recent else "last 8 weeks",
                # timing
                "lead_days": lead,
                "safety_days": safety,
                "need_days": need_days,
                "cover_now_days": cover_now,
                "cover_with_po_days": cover_po,
                "runout_date": today + pd.Timedelta(days=cover_now) if np.isfinite(cover_now) else pd.NaT,
                "runout_date_with_po": today + pd.Timedelta(days=cover_po) if np.isfinite(cover_po) else pd.NaT,
                "next_po_in_days": po_in_days,
                "po_overdue_days": float(overdue.get(code, 0)),
                "gap_before_po": gap,
                "gap_days": max(gap_days, 0),
                "days_since_last_sale": stale_days,
                # answer
                "status": status,
                "suggested_order": suggest,
            }
        )

    out = pd.DataFrame(rows).set_index("item_code", drop=False)
    order = {"ORDER NOW": 0, "PO TOO LATE": 1, "WATCH": 2, "OK": 3, "NO RECENT SALES": 4}
    out["_o"] = out["status"].map(order)
    return out.sort_values(["_o", "cover_with_po_days"]).drop(columns="_o")


# ---------------------------------------------------------------------------
# 2. STUCK WITH
# ---------------------------------------------------------------------------
def stuck_lots(c: Cleaned, board: pd.DataFrame, today: pd.Timestamp = config.TODAY) -> pd.DataFrame:
    """
    Lots Dana is stuck with. Nobody takes frozen product with under 6 months left.

    Status of each lot:
      EXPIRED          past its expiry date (cannot be sold at all)
      INSIDE 6 MO      already inside the 6-month line: discount or dump
      WILL HIT 6 MO    still fine today, but at current sales pace part of it will not
                       be sold before it crosses the 6-month line
      SLOW AT HARBOR   at Harbor (costs money by the pallet) and would take > 90 days to sell

    "Will it sell in time?" assumes the oldest lots sell first (first-expiry-first-out)
    and that booked orders go out first. Lots already inside 6 months are NOT in that
    queue: Dana discounts or dumps them, so they do not count toward future sales.
    """
    lots = c.lots[c.lots["in_scope"] & ~c.lots["location"].isin(config.NOT_SELLABLE_LOCATIONS)]
    rows = []
    for code, g in lots.groupby("item_code"):
        rate = float(board.loc[code, "recent_rate"]) if code in board.index else 0.0
        booked = float(board.loc[code, "booked"]) if code in board.index else 0.0

        # Three groups: expired, inside the 6-month line (discount or dump), and the rest.
        expired = g[g["expiry_date"] <= today]
        live = g[g["expiry_date"] > today].sort_values("expiry_date")
        line_of = live["expiry_date"] - pd.DateOffset(months=config.EXPIRY_LINE_MONTHS)
        inside = live[line_of <= today]
        counted = live[line_of > today]          # still full-price stock: this is the sell-down queue
        ahead = booked + counted["qty_base"].cumsum()   # units that must sell before this lot is gone

        for _, r in expired.iterrows():
            rows.append(_stuck_row(r, "EXPIRED", r["qty_base"], None, None, r["qty_base"], board))

        for _, r in inside.iterrows():
            line = r["expiry_date"] - pd.DateOffset(months=config.EXPIRY_LINE_MONTHS)
            rows.append(_stuck_row(r, "INSIDE 6 MO", r["qty_base"], line, None, r["qty_base"], board))

        for (_, r), cum_end in zip(counted.iterrows(), ahead):
            line = r["expiry_date"] - pd.DateOffset(months=config.EXPIRY_LINE_MONTHS)
            days_to_line = (line - today).days
            sell_out_days = cum_end / rate if rate > 0 else math.inf
            sell_out = today + pd.Timedelta(days=sell_out_days) if np.isfinite(sell_out_days) else pd.NaT

            # units of this lot still unsold on the day it crosses the line
            left = min(max(cum_end - rate * days_to_line, 0.0), r["qty_base"])
            if left > 0:
                status, at_risk = "WILL HIT 6 MO", left
            elif r["location"] == config.HARBOR and sell_out_days > config.HARBOR_SLOW_DAYS:
                status, at_risk = "SLOW AT HARBOR", r["qty_base"]
            else:
                continue
            # units of this lot still unsold on its actual expiry date (a real write-off)
            days_to_exp = (r["expiry_date"] - today).days
            unsold = min(max(cum_end - rate * days_to_exp, 0.0), r["qty_base"])
            rows.append(_stuck_row(r, status, at_risk, line, sell_out, unsold, board))

    cols = [
        "item_code", "description", "lot_no", "location", "qty", "uom", "expiry_date", "months_left",
        "six_month_date", "status", "at_risk_qty", "at_risk_value", "sell_out_date", "unsold_at_expiry", "at_harbor",
    ]
    out = pd.DataFrame(rows, columns=cols)
    rank = {"EXPIRED": 0, "INSIDE 6 MO": 1, "WILL HIT 6 MO": 2, "SLOW AT HARBOR": 3}
    out["_o"] = out["status"].map(rank)
    return out.sort_values(["_o", "at_risk_value"], ascending=[True, False]).drop(columns="_o").reset_index(drop=True)


# One row of the stuck table. Dollars at risk = units at risk x cost per unit.
def _stuck_row(r, status, at_risk, line, sell_out, unsold_at_expiry, board) -> dict:
    cost = r["cost_base"] if pd.notna(r["cost_base"]) else 0.0
    return {
        "item_code": r["item_code"],
        "description": board.loc[r["item_code"], "description"] if r["item_code"] in board.index else "",
        "lot_no": r["lot_no"],
        "location": r["location"],
        "qty": r["qty_base"],
        "uom": r["base_uom"],
        "expiry_date": r["expiry_date"],
        "months_left": r["months_left"],
        "six_month_date": line,
        "status": status,
        "at_risk_qty": float(at_risk),
        "at_risk_value": float(at_risk) * float(cost),
        "sell_out_date": sell_out,
        "unsold_at_expiry": float(unsold_at_expiry),
        "at_harbor": r["location"] == config.HARBOR,
    }


# ---------------------------------------------------------------------------
# 3. WHY?  (the click-in view)
# ---------------------------------------------------------------------------
def explain_item(c: Cleaned, board: pd.DataFrame, code: str, today: pd.Timestamp = config.TODAY) -> dict:
    """Everything behind one item's numbers, so Dana can check them."""
    code = code.strip().upper()
    row = board.loc[code].to_dict()

    lots = c.lots[c.lots["item_code"] == code][
        ["lot_no", "location", "qty", "uom", "qty_base", "expiry_date", "months_left", "sellable", "not_sellable_reason"]
    ].sort_values("expiry_date")
    pos = c.pos[c.pos["item_code"] == code][
        ["po_no", "order_date", "qty_ordered", "qty_received", "qty_open", "uom", "qty_base", "expected_date", "est_arrival", "overdue_days"]
    ]
    s = c.sales[(c.sales["item_code"] == code)]
    booked = s[s["kind"] == "booked"][["order_no", "customer_name", "ship_dt", "qty_base"]].sort_values("ship_dt")
    removed = s[~s["kind"].isin(["demand", "booked"])].groupby("kind")["qty_base"].agg(["count", "sum"])

    d = s[s["kind"] == "demand"]
    monthly = d.groupby(d["ship_dt"].dt.to_period("M"))["qty_base"].sum()

    return {
        "numbers": row,
        "lots": lots,
        "open_pos": pos,
        "booked_orders": booked,
        "excluded_demand": removed,   # transfers, samples, returns, cancelled, cruise
        "monthly_demand": monthly,
    }

