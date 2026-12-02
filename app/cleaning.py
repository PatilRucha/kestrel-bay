"""
cleaning.py - read the raw BlueTide CSVs and apply the rules from the kickoff call.

Output is a `Cleaned` bundle of tidy tables plus a `report`: a plain-English
list of everything we dropped or fixed. That report is shown to Dana so she can
see (and trust) what was excluded.

Nothing here does forecasting. That is calc.py's job.
"""
# Used by: main.py at startup (load_clean). Tests: test_logic.py.
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from app import config
from app.parsing import (
    clean_code,
    normalize_status,
    parse_dates,
    parse_lead_time_days,
    parse_pack_lb,
    uom_factor,
)


@dataclass
class Cleaned:
    items: pd.DataFrame
    vendors: pd.DataFrame
    lots: pd.DataFrame      # on-hand stock, latest snapshot only, one row per lot
    pos: pd.DataFrame       # open purchase order lines only
    sales: pd.DataFrame     # every sales line, each tagged with a `kind`
    report: list = field(default_factory=list)  # plain-English notes


# Every column is read as text, so pandas guesses nothing. Each column is converted on purpose later.
def _read(data_dir: Path, name: str) -> pd.DataFrame:
    return pd.read_csv(data_dir / name, dtype=str)


def _to_base(df, items_idx, qty_col="qty", uom_col="uom"):
    """
    Add `base_uom` (the item's own unit: CS or LB) and `qty_base`
    (the quantity converted into that unit). This is the "converting in my head" step.
    """
    df = df.copy()
    df["base_uom"] = df["item_code"].map(items_idx["base_uom"])
    lb = df["item_code"].map(items_idx["lb_per_case"])
    df["qty"] = pd.to_numeric(df[qty_col], errors="coerce")
    df["qty_base"] = df["qty"] * uom_factor(df[uom_col], df["base_uom"], lb)
    df["converted"] = df[uom_col] != df["base_uom"]
    return df


# ---------------------------------------------------------------------------
# Tidies item codes and statuses, merges duplicate items, and marks which items are in scope.
def clean_items(raw: pd.DataFrame, report: list) -> pd.DataFrame:
    df = raw.copy()
    df["raw_code"] = df["item_code"]
    df["item_code"] = clean_code(df["item_code"])
    df["status"] = df["status"].map(normalize_status)

    # Some items appear twice with different capitalisation (SHR-1620 / shr-1620).
    # Keep the row with the proper code and the most filled-in fields.
    df["_score"] = (df["raw_code"] == df["item_code"]).astype(int) * 10 + df.notna().sum(axis=1)
    dupes = df["item_code"].duplicated(keep=False)
    if dupes.any():
        names = sorted(df.loc[dupes, "item_code"].unique())
        report.append(f"Items: merged {len(names)} duplicate item codes ({', '.join(names)}).")
    df = df.sort_values("_score", ascending=False).drop_duplicates("item_code").sort_values("item_code")

    df["base_uom"] = df["sell_uom"].str.strip().str.upper()
    df["lb_per_case"] = df["pack_size"].map(parse_pack_lb)
    df["is_dead"] = df["item_code"].str.startswith("ZZ")
    df["is_fresh"] = df["storage"].str.upper().eq("FRESH")
    # In scope = a real frozen item we actually order.
    df["in_scope"] = ~df["is_dead"] & ~df["is_fresh"] & (df["status"] != "DISCONTINUED")

    report.append(
        f"Items: {len(df)} unique items. Out of scope: {int(df['is_dead'].sum())} old 'ZZ' items, "
        f"{int(df['is_fresh'].sum())} fresh items. {int((df['status'] == 'UNKNOWN').sum())} had a blank "
        f"status and are treated as active."
    )
    return df.set_index("item_code", drop=False)


# Puts Dana's real lead times and safety days next to BlueTide's, and notes every difference.
def clean_vendors(raw: pd.DataFrame, report: list) -> pd.DataFrame:
    df = raw.copy()
    df["system_lead_days"] = df["lead_time_days"].map(parse_lead_time_days)
    df["lead_days"] = df["vendor_code"].map(config.LEAD_TIME_DAYS)
    df["safety_days"] = df["vendor_code"].map(config.SAFETY_DAYS).fillna(config.DEFAULT_SAFETY_DAYS)
    for _, v in df.iterrows():
        if pd.notna(v["lead_days"]) and v["system_lead_days"] != v["lead_days"]:
            was = "blank" if pd.isna(v["system_lead_days"]) else f"{v['system_lead_days']:.0f} days"
            report.append(
                f"Vendor {v['vendor_code']} ({v['country']}): BlueTide lead time is {was}; "
                f"we use {v['lead_days']:.0f} days (Dana's number)."
            )
    return df.set_index("vendor_code", drop=False)


# Keeps the latest snapshot, converts units and cost, and decides which lots count as stock.
def clean_lots(raw: pd.DataFrame, items: pd.DataFrame, report: list) -> pd.DataFrame:
    df = raw.copy()
    df["item_code"] = clean_code(df["item_code"])

    # The export sometimes has two nights in it. Only the latest night is "now".
    df["snapshot_date"] = parse_dates(df["snapshot_date"])
    latest = df["snapshot_date"].max()
    older = df["snapshot_date"] < latest
    report.append(
        f"On hand: file has {df['snapshot_date'].nunique()} nightly snapshots; "
        f"using only the latest ({latest.date()}). Ignored {int(older.sum())} older rows."
    )
    df = df[~older].copy()

    df = _to_base(df, items)
    df["unit_cost"] = pd.to_numeric(df["unit_cost"], errors="coerce")
    # cost is per the lot's own unit; convert it to cost per base unit
    df["cost_base"] = df["unit_cost"] / uom_factor(df["uom"], df["base_uom"], df["item_code"].map(items["lb_per_case"]))
    df["expiry_date"] = parse_dates(df["expiry_date"])
    df["pack_date"] = parse_dates(df["pack_date"])
    df["months_left"] = (df["expiry_date"] - config.TODAY).dt.days / 30.44
    df["in_scope"] = df["item_code"].map(items["in_scope"]).fillna(False)

    # A lot is "inside 6 months" once today is past (expiry date - 6 months).
    df["six_month_date"] = df["expiry_date"] - pd.DateOffset(months=config.EXPIRY_LINE_MONTHS)

    # Why can't a lot be counted as stock? (first matching reason wins)
    def reason(r):
        if not r["in_scope"]:
            return "not an active frozen item"
        if r["location"] in config.NOT_SELLABLE_LOCATIONS:
            return f"on {r['location']}"
        if pd.notna(r["expiry_date"]) and r["expiry_date"] <= config.TODAY:
            return "expired"
        # Customers will not take frozen stock with under 6 months left, so it is not stock for ordering.
        if pd.notna(r["six_month_date"]) and r["six_month_date"] <= config.TODAY:
            return "under 6 months left"   # Dana discounts or dumps these
        return ""

    df["not_sellable_reason"] = df.apply(reason, axis=1)
    df["sellable"] = df["not_sellable_reason"] == ""

    n_conv = int(df["converted"].sum())
    report.append(f"On hand: {n_conv} lots were recorded in a different unit than the item's own; converted using pack size.")
    for why, g in df[(df["not_sellable_reason"] != "")].groupby("not_sellable_reason"):
        report.append(f"On hand: excluded {len(g)} lots because {why}.")
    return df


# Keeps open PO lines only, counts the part not yet received, and estimates the real arrival.
def clean_pos(raw: pd.DataFrame, items: pd.DataFrame, vendors: pd.DataFrame, report: list) -> pd.DataFrame:
    df = raw.copy()
    df["item_code"] = clean_code(df["item_code"])

    # The PO export repeats some lines exactly. Counting them twice would double the incoming stock.
    n_dupe = int(df.duplicated().sum())
    if n_dupe:
        report.append(f"POs: removed {n_dupe} exact duplicate PO lines (would have double-counted incoming stock).")
        df = df.drop_duplicates()

    by_status = df["status"].value_counts().to_dict()
    report.append(f"POs: statuses in file {by_status}. Only 'Open' lines count as incoming.")
    df = df[df["status"] == "Open"].copy()

    df["order_date"] = parse_dates(df["order_date"])
    df["expected_date"] = parse_dates(df["expected_date"])
    df["qty_ordered"] = pd.to_numeric(df["qty_ordered"])
    df["qty_received"] = pd.to_numeric(df["qty_received"]).fillna(0)
    # A partly received PO stays open for the rest, so incoming = ordered - received.
    df["qty_open"] = (df["qty_ordered"] - df["qty_received"]).clip(lower=0)
    # qty_open is in the PO's own unit (CS or LB); qty_base converts it to the item's unit.
    df = _to_base(df, items, qty_col="qty_open")

    # Vendors' "expected_date" is whatever they said on the day and is never updated.
    # We estimate arrival from the order date + the real lead time instead.
    lead = df["vendor_code"].map(vendors["lead_days"])
    df["est_arrival"] = df["order_date"] + pd.to_timedelta(lead, unit="D")
    df["overdue_days"] = (config.TODAY - df["est_arrival"]).dt.days.clip(lower=0)

    partial = int(((df["qty_received"] > 0) & (df["qty_open"] > 0)).sum())
    report.append(f"POs: {len(df)} open lines kept ({partial} partly received, counted for the remainder only).")
    return df


# Tags every sales line with what it really is, so only real customer demand feeds the forecast.
def clean_sales(raw: pd.DataFrame, items: pd.DataFrame, customers: pd.DataFrame, report: list) -> pd.DataFrame:
    df = raw.copy()
    df["item_code"] = clean_code(df["item_code"])
    df["order_dt"] = parse_dates(df["order_date"])
    df["ship_dt"] = parse_dates(df["ship_date"])
    df["unit_price"] = pd.to_numeric(df["unit_price"], errors="coerce")
    df = _to_base(df, items)
    df["customer_type"] = df["customer_code"].map(customers.set_index("customer_code")["customer_type"])

    # Tag every line with what it REALLY is. Only 'demand' feeds the forecast.
    def kind(r):
        if r["status"] == "CANCELLED":
            return "cancelled"
        if r["customer_type"] == "INTERNAL":
            return "transfer"          # BlueTide records building-to-building moves as a sale
        if r["qty"] < 0:
            return "return"            # credit memo
        if r["status"] == "OPEN":
            return "booked"            # promised to a customer, not shipped yet
        if r["customer_type"] == "CRUISE":
            return "one_off"           # the cruise line order: never came back
        if r["unit_price"] == 0:
            return "sample"
        return "demand"

    df["kind"] = df.apply(kind, axis=1)
    df["in_scope"] = df["item_code"].map(items["in_scope"]).fillna(False)

    labels = {
        "demand": "real demand (kept)",
        "booked": "booked, not shipped (subtracted from stock)",
        "transfer": "transfers between buildings (removed)",
        "sample": "$0 samples (removed)",
        "return": "returns / credits (removed)",
        "one_off": "one-off cruise order (removed)",
        "cancelled": "cancelled (removed)",
    }
    counts = df["kind"].value_counts()
    report.append("Sales: " + "; ".join(f"{counts.get(k, 0)} {v}" for k, v in labels.items()))
    return df


# ---------------------------------------------------------------------------
# Reads all the CSVs and runs every cleaning step. Called once when the server starts.
def load_clean(data_dir: str | Path = "data/raw") -> Cleaned:
    data_dir = Path(data_dir)
    report: list = []
    items = clean_items(_read(data_dir, "items.csv"), report)
    vendors = clean_vendors(_read(data_dir, "vendors.csv"), report)
    customers = _read(data_dir, "customers.csv")
    lots = clean_lots(_read(data_dir, "inventory_on_hand.csv"), items, report)
    pos = clean_pos(_read(data_dir, "purchase_orders.csv"), items, vendors, report)
    sales = clean_sales(_read(data_dir, "sales_lines.csv"), items, customers, report)
    return Cleaned(items=items, vendors=vendors, lots=lots, pos=pos, sales=sales, report=report)
