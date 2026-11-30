import argparse
import sys
from pathlib import Path

# make `import app` work when running this file directly
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd

from app import config
from app.calc import explain_item, order_board, stuck_lots
from app.cleaning import load_clean

pd.set_option("display.width", 250)
pd.set_option("display.max_columns", 40)
pd.set_option("display.max_rows", 200)


def d(x):
    """short date, blank if missing"""
    return "" if pd.isna(x) else pd.Timestamp(x).strftime("%b %d %Y")


def title(text):
    print("\n" + "=" * 100 + f"\n{text}\n" + "=" * 100)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--item", help="explain one item, e.g. SHR-1620")
    ap.add_argument("--all", action="store_true", help="show OK items too")
    args = ap.parse_args()

    root = Path(__file__).resolve().parents[1]
    c = load_clean(root / "data" / "raw")
    board = order_board(c)
    stuck = stuck_lots(c, board)

    title(f"DATA REPORT - what we fixed or removed   (today = {config.TODAY.date()})")
    for line in c.report:
        print(" -", line)

    # ---- 1. running out
    counts = board["status"].value_counts().to_dict()
    title(f"1. RUNNING OUT   {counts}")
    show = board if args.all else board[board["status"].isin(["ORDER NOW", "PO TOO LATE", "WATCH"])]
    t = pd.DataFrame(
        {
            "status": show["status"],
            "item": show.index,
            "vendor": show["vendor_code"],
            "uom": show["uom"],
            "sellable": show["sellable_on_hand"].round(0),
            "booked": show["booked"].round(0),
            "on order": show["open_po"].round(0),
            "rate/day": show["rate"].round(1),
            "cover now": show["cover_now_days"].round(0),
            "cover+PO": show["cover_with_po_days"].round(0),
            "need": show["need_days"].round(0),
            "run out": show["runout_date"].map(d),
            "suggest": show["suggested_order"],
            "notes": show.apply(
                lambda r: (f"dry {r['gap_days']:.0f}d before PO lands; " if r["gap_before_po"] else "")
                + (f"PO overdue {r['po_overdue_days']:.0f}d" if r["po_overdue_days"] > 0 else "")
                + ("oversold; " if r["usable_now"] < 0 else ""),
                axis=1,
            ),
        }
    )
    print(t.to_string(index=False))

    stale = board[board["status"] == "NO RECENT SALES"]
    if len(stale):
        print("\n No real sales in 90+ days (maybe stopped buying; not suggested for ordering):", ", ".join(stale.index))

    # ---- 2. stuck with
    title(f"2. STUCK WITH   {stuck['status'].value_counts().to_dict()}   total at risk: ${stuck['at_risk_value'].sum():,.0f}")
    t2 = pd.DataFrame(
        {
            "status": stuck["status"],
            "item": stuck["item_code"],
            "lot": stuck["lot_no"],
            "where": stuck["location"],
            "qty": stuck["qty"].round(0),
            "uom": stuck["uom"],
            "expires": stuck["expiry_date"].map(d),
            "mo left": stuck["months_left"].round(1),
            "6-mo date": stuck["six_month_date"].map(d),
            "at risk": stuck["at_risk_qty"].round(0),
            "$ at risk": stuck["at_risk_value"].round(0),
            "sells out": stuck["sell_out_date"].map(d),
            "unsold at expiry": stuck["unsold_at_expiry"].round(0),
        }
    )
    print(t2.to_string(index=False))
    harbor = stuck[stuck["at_harbor"]]
    print(f"\n At Harbor: {len(harbor)} flagged lots, ${harbor['at_risk_value'].sum():,.0f} at risk")

    # ---- 3. one item in detail
    if args.item:
        e = explain_item(c, board, args.item)
        n = e["numbers"]
        title(f"3. WHY?  {n['item_code']}  {n['description']}   ({n['uom']})")
        print(e["sentence"], "\n")
        print(f"  Sellable on hand        {n['sellable_on_hand']:>10,.0f}")
        print(f"  - Booked, not shipped   {n['booked']:>10,.0f}")
        print(f"  + Open POs              {n['open_po']:>10,.0f}")
        print(f"  = Position              {n['position']:>10,.0f}")
        print(f"  Demand per day          {n['rate']:>10,.1f}   (recent {n['recent_rate']:.1f}, last year same weeks {n['last_year_rate']:.1f})")
        print(f"  Cover with POs          {n['cover_with_po_days']:>10,.0f} days   vs need {n['need_days']:.0f}")
        print(f"  Not counted: hold {n['on_hold']:.0f}, damaged {n['damaged']:.0f}, expired {n['expired']:.0f}")
        print("\n  Lots:\n", e["lots"].to_string(index=False))
        print("\n  Open POs:\n", e["open_pos"].to_string(index=False))
        print("\n  Demand excluded (count / units):\n", e["excluded_demand"].to_string())
        print("\n  Monthly real demand:\n", e["monthly_demand"].round(0).to_string())


if __name__ == "__main__":
    main()
