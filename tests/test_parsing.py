# Checks the small text parsers in parsing.py: pack sizes, lead times, statuses, dates, item codes.
# Used by: pytest. Each example is a real messy value from the BlueTide exports.
import pandas as pd

from app.parsing import clean_code, normalize_status, parse_dates, parse_lead_time_days, parse_pack_lb


def test_pack_sizes_become_pounds_per_case():
    assert parse_pack_lb("10 lb cs") == 10
    assert parse_pack_lb("4x2.5lb") == 10
    assert parse_pack_lb("10/2#") == 20
    assert parse_pack_lb("5 x 2 lb") == 10
    assert parse_pack_lb("5kg") == 11.02
    assert parse_pack_lb("per lb") is None      # sold by the pound: no case size
    assert parse_pack_lb("catch wt") is None


def test_lead_times():
    assert parse_lead_time_days("56") == 56
    assert parse_lead_time_days("2-3 wks") == 21   # longer end
    assert parse_lead_time_days(None) is None


def test_status_values():
    assert [normalize_status(x) for x in ["A", "active", "Active"]] == ["ACTIVE"] * 3
    assert [normalize_status(x) for x in ["DISC", "Discontinued"]] == ["DISCONTINUED"] * 2
    assert normalize_status(None) == "UNKNOWN"


def test_both_date_styles_read_as_month_day_year():
    d = parse_dates(pd.Series(["2026-11-15", "01/04/2026"]))
    assert d[0] == pd.Timestamp("2026-11-15")
    assert d[1] == pd.Timestamp("2026-01-04")      # Jan 4, not Apr 1


def test_item_codes_are_trimmed_and_uppercased():
    assert clean_code(pd.Series([" shr-1620 "]))[0] == "SHR-1620"
