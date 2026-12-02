"""
handled.py - Dana's "I've handled this" marks.

This is the only thing the app saves. It lives in a tiny SQLite file (handled.db).
Everything else is worked out from the CSVs each time the server starts.
"""
# Used by: main.py (the handled button and both pages). Tests: test_logic.py, test_api.py.
import os
import sqlite3
from pathlib import Path

import pandas as pd

from app import config

# HANDLED_DB can point the app at another file. By default it is handled.db in the project folder.
DB = Path(os.environ.get("HANDLED_DB", Path(__file__).resolve().parents[1] / "handled.db"))


# Opens the file, runs one SQL statement, saves at once, and closes.
# So a mark is on disk as soon as the call returns.
def _run(sql, args=()):
    db = sqlite3.connect(DB)
    try:
        rows = db.execute(sql, args).fetchall()
        db.commit()
        return rows
    finally:
        db.close()


def init():
    _run("create table if not exists handled (item_code text primary key, handled_on text)")


def mark(code):
    # uses the app's "today" (Nov 16), not the computer clock, like everything else
    _run("insert or replace into handled values (?, ?)", (code, config.TODAY.date().isoformat()))


def unmark(code):
    _run("delete from handled where item_code = ?", (code,))


def still_handled(handled_on, po_order_dates) -> bool:
    """Dana's rule: keep the mark until a PO shows up in BlueTide, or 14 days, whichever comes first."""
    too_old = (config.TODAY - handled_on).days >= config.HANDLED_DAYS
    po_showed_up = any(d >= handled_on for d in po_order_dates)   # a PO placed on/after she marked it
    return not too_old and not po_showed_up


def active(open_pos: pd.DataFrame) -> set:
    """Item codes that are still marked as handled."""
    out = set()
    for code, on in _run("select item_code, handled_on from handled"):
        dates = open_pos.loc[open_pos["item_code"] == code, "order_date"]
        if still_handled(pd.Timestamp(on), dates):
            out.add(code)
    return out
