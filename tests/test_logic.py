"""Checks Dana's rules against the real CSVs."""
# Used by: pytest. Each test is one of Dana's rules, checked on the real data.
import pandas as pd
import pytest

from app import handled
from app.calc import order_board, stuck_lots
from app.cleaning import load_clean


@pytest.fixture(scope="module")
def data():
    return load_clean("data/raw")


@pytest.fixture(scope="module")
def board(data):
    return order_board(data)


def test_old_zz_items_never_appear(board):
    assert not any(code.startswith("ZZ") for code in board.index)


def test_hold_damaged_and_expired_stock_is_not_counted(data):
    bad = data.lots[data.lots["location"].isin(["QA-HOLD", "DAMAGED"]) | (data.lots["not_sellable_reason"] == "expired")]
    assert len(bad) > 0 and not bad["sellable"].any()


def test_lots_inside_six_months_are_not_counted(board):
    assert board.loc["SAL-POR6", "sellable_on_hand"] == 0     # all 1,350 cases are inside 6 months


def test_only_latest_snapshot_is_used(data):
    assert data.lots["snapshot_date"].nunique() == 1


def test_duplicate_po_lines_are_removed(data):
    assert not data.pos.duplicated(["po_no", "line_no"]).any()


def test_transfers_samples_and_returns_are_not_demand(data):
    s = data.sales
    assert (s.loc[s["customer_code"] == "INT01", "kind"] == "transfer").all()
    assert not ((s["kind"] == "demand") & ((s["qty"] < 0) | (s["unit_price"] == 0))).any()


def test_vietnam_lead_time_is_12_weeks(data):
    assert data.vendors.loc["BXE", "lead_days"] == 84


def test_shr_1620_runs_out_before_its_po_lands(board):
    r = board.loc["SHR-1620"]
    assert r["sellable_on_hand"] == 480 and r["booked"] == 201     # the 80 on QA hold are left out
    assert r["status"] == "PO TOO LATE"


def test_stuck_list_has_expired_and_harbor_lots(data, board):
    s = stuck_lots(data, board)
    assert "EXPIRED" in set(s["status"]) and s["at_harbor"].any()


def test_handled_mark_rule():
    day = pd.Timestamp("2026-11-16")
    assert handled.still_handled(day, pd.Series([], dtype="datetime64[ns]"))             # nothing new: keep
    assert not handled.still_handled(day, pd.Series([pd.Timestamp("2026-11-18")]))       # PO showed up: clear
    assert not handled.still_handled(day - pd.Timedelta(days=14), pd.Series([], dtype="datetime64[ns]"))  # 14 days: clear
