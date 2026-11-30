# Project notes

Working notes for the Kestrel Bay take-home. Kept up to date every phase.

## Questions for Dana (ask after all phases are built)

Each has the default the app uses today. Her answer may change it; most are a one-line edit in `app/config.py`.

| # | Question | Default today |
|---|---|---|
| 1 | Realistic lead times for Alaska pollock (ASP), Maine lobster (DLC), and OCN? | ASP 28, DLC 21, OCN 45 days (BlueTide's numbers) |
| 2 | Is 11 weeks right for Vietnam, or should we plan on 12? | 77 days (middle of 10-12 weeks) |
| 3 | Safety stock for Canada ("less" than 2 weeks): is 1 week right? | 7 days (US vendors too) |
| 4 | Busy seasons: plan on last year's same weeks, or only recent sales? | The higher of the last 8 weeks and last year's same weeks |
| 5 | Items we stopped buying but never marked discontinued: hide or flag? | Flagged as "No recent sales" after 90 days; never suggested for ordering |
| 6 | "I've handled this": stay hidden until the PO shows up, or for a set time? | Stays marked until she undoes it |
| 7 | Lots with under 6 months left: count as available stock when ordering, or as lost? | Counted as available (discountable) |
| 8 | Booked orders are subtracted from stock AND are part of normal daily sales. Subtract them or not? | Subtracted (her own method); this may count them twice |
| 9 | Returns/credits: take them off demand, or ignore? | Ignored (conservative: running out hurts more) |
| 10 | Expired lots (2 found): confirm they are written off, not sellable | Excluded from sellable stock, shown under "Stuck with" |

## Assumptions made (go in the README)

- Today is Monday Nov 16, 2026. The on-hand snapshot is Nov 15 (last night's count).
- Slash dates like 01/04/2026 are month/day/year (proved from the data: first number never above 4).
- Only the latest on-hand snapshot is used; the earlier night is ignored.
- QA-HOLD, DAMAGED, ZZ- items, discontinued items, fresh items and expired lots are not sellable stock.
- Demand = invoiced sales only. Removed: transfers (customer type INTERNAL), $0 samples, returns, cancelled lines, the one-off cruise order.
- Only Open POs count as incoming, as ordered minus received. Exact duplicate PO lines are dropped.
- PO expected dates are ignored. Arrival is estimated as order date + real lead time.
- Quantities are shown in each item's own unit (cases, or pounds for salmon sides and pollock blocks). Pack-size text is parsed to convert.
- Status rules: ORDER NOW when stock + open POs cover fewer days than lead time + safety. PO TOO LATE when stock runs dry more than a week before the open PO lands.

## Decisions log

| Phase | Decision | Why |
|---|---|---|
| 1 | All business numbers live in `app/config.py` | Walt: "half of what we know is in Dana's head." One place to write it down; one-line live changes |
| 1 | Added a "PO too late" status | SHR-1620 looks fine on totals but runs dry 29 days before its PO lands, which is last December's problem |
| 1 | Items with no sales in 90+ days are never suggested for ordering | Dana said some items "we just stopped buying" |
| 2 | Plain CSS file instead of Tailwind CDN | No internet needed, nothing to break on deploy, easier to explain |
| 2 | Templates get links from a `urls` helper | Same templates work for the static preview and the real web app (Phase 4) |
| 2 | Dates are formatted by hand, not with `%-d` | `%-d` crashes on Windows |

## For the live review

- Be ready to explain the formula: days of cover = (sellable − booked + open POs) ÷ daily demand; order now if cover < lead time + safety.
- Be ready to explain why SHR-1620 is "PO too late" even though its total cover is 107 days.
- Likely live changes: a new vendor lead time, an extra exclusion (a customer, a location), a different safety buffer, a new status. All are in `config.py` or `calc.py`.
