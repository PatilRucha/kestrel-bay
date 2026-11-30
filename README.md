# Kestrel Bay: Monday Order Board

An inventory app for Dana (VP Purchasing). One screen answers two questions:

1. **What will run out** before a new order could arrive?
2. **What are we stuck with**: expired stock, stock under 6 months from expiry, and slow stock at Harbor?

Click any item to see exactly how its numbers were worked out. Today is treated as Monday, Nov 16, 2026.

## Tech stack

| Part | Choice |
|---|---|
| Language | Python 3.11 |
| Backend | FastAPI (Phase 4) |
| Pages | Jinja2 templates + one plain CSS file |
| Database | SQLite locally, Postgres when live (Phase 3) |
| Data cleaning | pandas |
| Tests | pytest (Phase 5) |

## Progress

| Phase | What | Status |
|---|---|---|
| 0 | Setup | Done |
| 1 | Data cleaning and logic | Done |
| 2 | Pages and design | Done |
| 3 | Database and backend | Next |
| 4 | API and wiring | |
| 5 | Tests | |
| 6 | Deploy and final README | |

## Run it

```
pip install -r requirements.txt
python scripts/preview.py          # numbers in the terminal
python scripts/build_preview.py    # then open preview/index.html in a browser
```

## How the numbers work

> **Days of cover** = (sellable on hand − booked orders + open POs) ÷ daily demand.
> **Order now** if cover is shorter than lead time + safety days.

| Status | Meaning |
|---|---|
| Order now | Cover is shorter than a new order takes to arrive |
| PO too late | Stock runs dry a week or more before the open PO lands |
| Watch | Within 2 weeks of the order-now line |
| No recent sales | Nothing sold in 90+ days; never suggested for ordering |

## Assumptions

See `NOTES.md` for the full list, plus open questions for Dana.

## Left out of scope, next steps, how I used AI

(Written in Phase 6.)
