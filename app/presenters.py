"""
presenters.py - turn calc.py's tables into plain dictionaries the pages can show.

Why this file exists: calc.py does maths, the HTML templates draw things.
This is the thin layer in between that writes the plain-English sentences,
so neither the maths nor the templates get cluttered.
"""
# Used by: main.py (board_view, item_view) and chat.py (labels and pretty_name).
import re

import pandas as pd

from app import config

UNIT_WORD = {"CS": "cases", "LB": "lb"}
LOCATION_NAME = {"NB": "New Bedford", "PVD": "Providence", "HCS": "Harbor", "QA-HOLD": "QA hold", "DAMAGED": "Damaged"}

STATUS_LABEL = {
    "ORDER NOW": "Order now",
    "PO TOO LATE": "PO too late",
    "WATCH": "Watch",
    "OK": "OK",
    "NO RECENT SALES": "No recent sales",
}
STATUS_CLASS = {"ORDER NOW": "red", "PO TOO LATE": "red", "WATCH": "amber", "OK": "green", "NO RECENT SALES": "grey"}

STUCK_LABEL = {
    "EXPIRED": "Expired",
    "INSIDE 6 MO": "Under 6 months",
    "WILL HIT 6 MO": "Will go under 6 months",
    "SLOW AT HARBOR": "Slow at Harbor",
}
STUCK_CLASS = {"EXPIRED": "red", "INSIDE 6 MO": "red", "WILL HIT 6 MO": "amber", "SLOW AT HARBOR": "amber"}

EXCLUDED_LABEL = {
    "transfer": "transfers between buildings",
    "sample": "$0 samples",
    "return": "returns and credits",
    "one_off": "one-off cruise line order",
    "cancelled": "cancelled orders",
}

BAR_SCALE_DAYS = 130  # bars are drawn on a 0-130 day scale; longer ones are cut at the end


def _pct(days) -> float:
    """Days -> % of the bar width, kept between 0 and 100."""
    return round(min(max(days, 0) / BAR_SCALE_DAYS, 1) * 100, 1)


def _d(ts) -> str:
    """Timestamp -> 'Dec 20' (or '' if missing). Day is built by hand because the
    no-leading-zero strftime code only works on Mac/Linux, not Windows."""
    if ts is None or pd.isna(ts):
        return ""
    ts = pd.Timestamp(ts)
    return f"{ts.strftime('%b')} {ts.day}"


def _long(ts) -> str:
    """Timestamp -> 'Monday, November 16, 2026'."""
    ts = pd.Timestamp(ts)
    return f"{ts.strftime('%A, %B')} {ts.day}, {ts.year}"


# BlueTide descriptions are ALL CAPS. These stay capitalised because they are real abbreviations.
_KEEP_UPPER = {"EZ", "IQF", "PBO", "CW", "CK", "PUD", "P&D", "T/OFF", "T/ON", "SKLS", "D", "E"}


def pretty_name(text: str) -> str:
    """'WHITE SHRIMP 16/20 EZ PEEL 10X2LB' -> 'White Shrimp 16/20 EZ Peel 10x2lb'."""
    words = []
    for w in str(text).split():
        if w.upper() == "ATL":
            words.append("Atlantic")
        elif w.upper() in _KEEP_UPPER:
            words.append(w.upper())
        elif any(ch.isdigit() for ch in w):
            w = w.lower()
            words.append(w[0].upper() + w[1:] if re.match(r"u\d", w) else w)  # keep U12/15, U10
        else:
            words.append(w.capitalize())
    return " ".join(words)


# A number with thousands commas: 1234.5 -> '1,235'.
def _n(x, digits=0) -> str:
    return f"{x:,.{digits}f}"


# A number plus its unit word: '1,350 cases'.
def _units(x, uom) -> str:
    return f"{_n(x)} {UNIT_WORD.get(uom, uom.lower())}"


# ---------------------------------------------------------------------------
# board page
# ---------------------------------------------------------------------------
def _sentence(r) -> str:
    """One plain-English answer per item. This is the line Dana reads."""
    s = r["status"]
    if s == "ORDER NOW":
        if r["usable_now"] < 0:
            return f"Booked orders already exceed what is on hand, and nothing is on order. A new order takes {r['need_days']:.0f} days to arrive."
        return (
            f"Stock and open POs cover {r['cover_with_po_days']:.0f} days, but a new order takes "
            f"{r['need_days']:.0f} days to arrive ({r['lead_days']:.0f} lead time + {r['safety_days']:.0f} safety)."
        )
    if s == "PO TOO LATE":
        return (
            f"Runs out {_d(r['runout_date'])}, but the open PO is not due until about "
            f"{_d(config.TODAY + pd.Timedelta(days=r['next_po_in_days']))}. That is about {r['gap_days']:.0f} days with no stock. "
            f"A new order would arrive even later."
        )
    if s == "WATCH":
        return f"Covered for {r['cover_with_po_days']:.0f} days; a new order takes {r['need_days']:.0f}. Fine today, but order soon."
    if s == "NO RECENT SALES":
        return "Nothing has really sold in 90+ days. We do not suggest ordering it."
    return f"Covered for {r['cover_with_po_days']:.0f} days; a new order takes {r['need_days']:.0f}."


def _bar(r) -> dict:
    """The little bar: how long stock lasts vs the line it has to beat."""
    if r["status"] == "PO TOO LATE":
        fill, marker = r["cover_now_days"], r["next_po_in_days"]
        caption = f"Stock lasts {r['cover_now_days']:.0f} days. PO lands in about {r['next_po_in_days']:.0f}."
    else:
        fill, marker = r["cover_with_po_days"], r["need_days"]
        caption = f"Stock and POs last {r['cover_with_po_days']:.0f} days. New order takes {r['need_days']:.0f}."
    return {"fill": _pct(fill), "marker": _pct(marker), "caption": caption}


# The small facts beside each board card: run-out date, order time, and the order or next step.
def _facts(r) -> list:
    u = r["uom"]
    out_date = _d(r["runout_date"]) if pd.notna(r["runout_date"]) else "-"
    if r["usable_now"] <= 0:
        out_date = "Now"
    facts = [("Runs out", out_date), ("New order takes", f"{r['need_days']:.0f} days")]
    if r["status"] == "PO TOO LATE":
        facts.append(("Next step", "Speed up the PO"))
    elif r["suggested_order"] > 0:
        facts.append(("Suggested order", _units(r["suggested_order"], u)))
    return facts


# Everything the board shows for one item, already written as display text.
def _row(r) -> dict:
    facts = _facts(r)
    return {
        "code": r["item_code"],
        "description": pretty_name(r["description"]),
        "vendor": f"{r['vendor_code']} ({r['country']})",
        "status": r["status"],
        "label": STATUS_LABEL[r["status"]],
        "cls": STATUS_CLASS[r["status"]],
        "sentence": _sentence(r),
        "bar": _bar(r),
        "facts": facts,
        "cover": r["cover_with_po_days"],
        # board chart view: one bar per item, the same scale for every status
        "chart": {
            "fill": _pct(r["cover_with_po_days"]),
            "marker": _pct(r["need_days"]),
            "tip": f"Runs out {facts[0][1]}. With open POs: {_d(r['runout_date_with_po']) or '-'}.",
        },
        "notes": "PO is %d days past our estimate" % r["po_overdue_days"] if r["po_overdue_days"] > 0 else "",
    }


# One stuck lot as display text, with a plain sentence on what it means.
def _stuck_row(r) -> dict:
    u = UNIT_WORD.get(r["uom"], r["uom"].lower())
    qty = f"{_n(r['qty'])} {u}"
    if r["status"] == "EXPIRED":
        why = f"Expired {_d(r['expiry_date'])}. Cannot be sold; write it off."
    elif r["status"] == "INSIDE 6 MO":
        why = f"{r['months_left']:.1f} months left. Discount it or dump it. It is not counted as stock when ordering."
    elif r["status"] == "WILL HIT 6 MO":
        why = f"Goes under 6 months on {_d(r['six_month_date'])}. At today's pace about {_n(r['at_risk_qty'])} {u} will still be unsold."
    else:
        why = "Sits at Harbor and would take over 90 days to sell."
    return {
        "code": r["item_code"],
        "description": pretty_name(r["description"]),
        "lot": r["lot_no"],
        "where": LOCATION_NAME.get(r["location"], r["location"]),
        "harbor": bool(r["at_harbor"]),
        "qty": qty,
        "expires": _d(r["expiry_date"]) + f", {pd.Timestamp(r['expiry_date']).year}",
        "value": r["at_risk_value"],
        "label": STUCK_LABEL[r["status"]],
        "cls": STUCK_CLASS[r["status"]],
        "why": why,
    }


# Builds the whole board page: headline, item groups, stuck table and stuck chart.
def board_view(c, board: pd.DataFrame, stuck: pd.DataFrame, handled=frozenset()) -> dict:
    rows = [_row(r) for _, r in board.iterrows()]
    for r in rows:
        r["handled"] = r["code"] in handled   # Dana marked it: shown dimmed, not counted in the headline
    urgent = [r for r in rows if r["status"] in ("ORDER NOW", "PO TOO LATE")]
    watch = [r for r in rows if r["status"] == "WATCH"]
    ok = [r for r in rows if r["status"] == "OK"]
    stale = [r for r in rows if r["status"] == "NO RECENT SALES"]

    total = stuck["at_risk_value"].sum()
    harbor = stuck.loc[stuck["at_harbor"], "at_risk_value"].sum()
    n = len([r for r in urgent if not r["handled"]])
    done = len(urgent) - n
    headline = (
        f"{n} item{'s' if n != 1 else ''} need{'' if n != 1 else 's'} an order or a call today. "
        + (f"{done} already handled. " if done else "")
        + f"${total:,.0f} of stock is stuck, ${harbor:,.0f} of it at Harbor."
    )
    snapshot = c.lots["snapshot_date"].max()

    # board chart view for "Stuck with": biggest dollars first, bar length relative to the biggest lot
    stuck_rows = [_stuck_row(r) for _, r in stuck.iterrows()]
    stuck_chart = sorted(stuck_rows, key=lambda r: r["value"], reverse=True)
    top = max([r["value"] for r in stuck_chart] + [1])
    for r in stuck_chart:
        r["pct"] = round(r["value"] / top * 100, 1)
    return {
        "headline": headline,
        "today": _long(config.TODAY),
        "snapshot": f"{snapshot.strftime('%B')} {snapshot.day}",
        "action": urgent + watch,
        "ok": ok,
        "stale": stale,
        "stuck": stuck_rows,
        "stuck_chart": stuck_chart,
        "stuck_total": total,
        "notes": c.report,
    }


# ---------------------------------------------------------------------------
# item page
# ---------------------------------------------------------------------------
# The "What to do" sentence on the item page.
def _next_step(n, pos) -> str:
    s = n["status"]
    if s == "ORDER NOW":
        return f"Place an order for about {_units(n['suggested_order'], n['uom'])}. That covers the {n['need_days']:.0f}-day lead time plus safety stock and one extra week."
    if s == "PO TOO LATE":
        po = pos.iloc[0]["po_no"] if len(pos) else "the open PO"
        return f"Ask the vendor to speed up {po}, or tell Marco which customers to warn. Ordering more will not help: a new order would arrive even later."
    if s == "WATCH":
        return "No action this week, but plan to order soon."
    if s == "NO RECENT SALES":
        last = config.TODAY - pd.Timedelta(days=int(n["days_since_last_sale"])) if pd.notna(n["days_since_last_sale"]) else None
        since = f" The last real sale was {_d(last)}." if last is not None else ""
        return f"Check whether we still sell this item.{since} If not, mark it discontinued in BlueTide."
    return "Nothing to do."


# Builds the item page: the sum step by step, lots, POs, booked orders and monthly sales.
def item_view(c, board: pd.DataFrame, e: dict) -> dict:
    """`e` is calc.explain_item(...)."""
    n = e["numbers"]
    u = n["uom"]

    # where the sellable stock is, by building
    lots = e["lots"]
    ok_lots = lots[lots["sellable"]]
    by_loc = ok_lots.groupby("location")["qty_base"].sum()
    where = " + ".join(f"{LOCATION_NAME.get(k, k)} {_n(v)}" for k, v in by_loc.items())

    sellable_note = where or "Nothing sellable on hand."
    if n["under_6mo"] > 0:
        sellable_note += f" Not counted: {_units(n['under_6mo'], u)} inside 6 months of expiry (discount or dump)."

    rate_note = (
        f"Last 8 weeks: {n['recent_rate']:.1f} a day. Same weeks last year: {n['last_year_rate']:.1f} a day. "
        f"We use the higher one, because running out hurts more."
    )
    stock_dry = _d(n["runout_date"]) if pd.notna(n["runout_date"]) else "-"
    math = [
        {"op": "", "label": "Sellable on hand", "value": _units(n["sellable_on_hand"], u), "note": sellable_note},
        {"op": "−", "label": "Already booked, not shipped", "value": _units(n["booked"], u), "note": "Promised to customers (open orders)."},
        {"op": "=", "label": "Free to sell today", "value": _units(n["usable_now"], u), "note": "", "strong": True},
        {"op": "+", "label": "On order from vendors", "value": _units(n["open_po"], u), "note": "Open POs, minus anything already received."},
        {"op": "=", "label": "Total we will have", "value": _units(n["position"], u), "note": "", "strong": True},
        {"op": "÷", "label": "We sell per day", "value": f"{n['rate']:.1f} {UNIT_WORD.get(u, u)}", "note": rate_note},
    ]
    results = [
        {
            "label": "Stock on hand lasts",
            "value": f"{n['cover_now_days']:.0f} days",
            "note": f"{_n(max(n['usable_now'], 0))} free ÷ {n['rate']:.1f} a day. Runs out {stock_dry}.",
        },
        {
            "label": "Stock plus open POs lasts",
            "value": f"{n['cover_with_po_days']:.0f} days",
            "note": f"{_n(max(n['position'], 0))} total ÷ {n['rate']:.1f} a day.",
        },
        {
            "label": "A new order takes",
            "value": f"{n['need_days']:.0f} days",
            "note": f"{n['lead_days']:.0f} days lead time + {n['safety_days']:.0f} days safety stock.",
        },
    ]

    lot_rows = []
    for _, r in lots.iterrows():
        recorded = f"{_n(r['qty'], 1 if r['qty'] % 1 else 0)} {r['uom'].lower()}"
        if r["uom"] != u:
            recorded += f" (= {_n(r['qty_base'], 1)} {u.lower()})"
        lot_rows.append(
            {
                "lot": r["lot_no"],
                "where": LOCATION_NAME.get(r["location"], r["location"]),
                "qty": recorded,
                "expires": _d(r["expiry_date"]) + f", {pd.Timestamp(r['expiry_date']).year}",
                "months": f"{r['months_left']:.1f}",
                "counted": bool(r["sellable"]),
                "reason": ("Not counted: " + r["not_sellable_reason"]) if not r["sellable"] else "Counted",
            }
        )

    po_rows = []
    for _, r in e["open_pos"].iterrows():
        po_rows.append(
            {
                "po": r["po_no"],
                "ordered": _d(r["order_date"]),
                "qty": f"{_n(r['qty_ordered'])} ordered, {_n(r['qty_received'])} received",
                "still": f"{_n(r['qty_base'])} {u.lower()}",
                "vendor_date": _d(r["expected_date"]),
                "our_date": _d(r["est_arrival"]),
                "note": f"{r['overdue_days']:.0f} days past our estimate. Probably still on the water; check with the vendor." if r["overdue_days"] > 0 else "",
            }
        )

    booked = [
        {"order": r["order_no"], "customer": r["customer_name"], "ships": _d(r["ship_dt"]), "qty": _units(r["qty_base"], u)}
        for _, r in e["booked_orders"].iterrows()
    ]

    excluded = [
        {"label": EXCLUDED_LABEL.get(k, k), "lines": int(r["count"]), "qty": _units(abs(r["sum"]), u)}
        for k, r in e["excluded_demand"].iterrows()
    ]

    monthly = e["monthly_demand"]
    # Items that need a decision keep the full history (Dana checks the season);
    # fine or stale items only need the recent trend, so show the last 4 months.
    short_chart = n["status"] in ("OK", "NO RECENT SALES")
    if short_chart:
        monthly = monthly.tail(4)
    top = float(monthly.max()) if len(monthly) else 1.0
    this_month = config.TODAY.to_period("M")
    months = [
        {
            "label": p.strftime("%b") + (f" ’{p.strftime('%y')}" if p.month == 1 or i == 0 else ""),
            "value": _n(v),
            "px": max(2, round(float(v) / top * 110)),
            "partial": p == this_month,
        }
        for i, (p, v) in enumerate(monthly.items())
    ]

    return {
        "code": n["item_code"],
        "description": pretty_name(n["description"]),
        "vendor": f"{n['vendor_code']} ({n['country']})",
        "label": STATUS_LABEL[n["status"]],
        "cls": STATUS_CLASS[n["status"]],
        "sentence": _sentence(n),   # same wording as the board, so the two pages never disagree
        "next_step": _next_step(n, e["open_pos"]),
        "math": math,
        "results": results,
        "lots": lot_rows,
        "pos": po_rows,
        "booked": booked,
        "excluded": excluded,
        "months": months,
        "chart_note": "Showing the last 4 months only." if short_chart else "Showing the full year of sales.",
        "uom_word": UNIT_WORD.get(u, u),
    }
