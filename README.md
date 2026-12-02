# Kestrel Bay: Monday Order Board

A small web app for Dana, VP Purchasing at Kestrel Bay Seafood. One screen answers her two Monday questions:

1. **What will run out** before a new order could arrive?
2. **What are we stuck with?** Expired stock, stock inside 6 months of expiry, and slow stock sitting at Harbor Cold Storage.

She can click any item to see how its numbers were worked out, and mark an item as "handled". The app treats Monday, Nov 16, 2026 as today.

**Live app:** https://kestrel-bay.onrender.com/

## What I built and why

- **The board.** Items that need action come first. Each one has a one-sentence answer, a small bar, and the suggested order. Items that are fine are folded away. A table lists the stuck stock with the dollars at risk. Dana asked for one screen on Monday.
- **The "why" page for each item.** It shows the sum step by step, every lot (and why a lot is not counted), open POs, booked orders, and sales month by month. Dana said she goes back to Excel when she cannot see why.
- **List or Chart.** A switch at the top of the board shows both sections as bar charts: days of cover against the days a new order takes, and dollars at risk per stuck lot. Click a bar to open the item. The browser remembers the choice.
- **Plain words, three colors, works on a phone.** Dana is not technical, does not want training, and sometimes uses her phone. Red means act, amber means soon, green means fine.
- **Light and dark mode.** A button in the top bar. The status colors never change with the mode, so red always means the same thing.
- **Hover highlight.** On a computer, cards, rows and bars lift a little under the mouse or keyboard focus. It is off for people who ask their computer for less motion.
- **An optional assistant.** A small chat that answers questions using only the board's own numbers (see below).

| Part | Choice |
|---|---|
| Language | Python 3.11+ |
| Web | FastAPI with Jinja2 templates, one plain CSS file, a little plain JavaScript |
| Data | pandas. The CSVs are cleaned in memory when the server starts |
| Saved data | A small SQLite file, only for the "handled" marks |
| Assistant (optional) | OpenAI API. The board goes into the prompt as a short text summary |
| Tests | pytest, 23 tests |

## How the numbers work

> **Days of cover** = (sellable stock on hand − booked orders + open POs) ÷ daily demand
>
> **Order now** if days of cover is less than lead time + safety days.

- **Daily demand** is the higher of two numbers: the last 8 weeks, and the same weeks last year. October is slow and December is not, so last year's season catches the holidays and Lent.
- **Suggested order** = daily demand × (lead time + safety days + 7 days) − what we will have. The extra 7 days last until next Monday's review.

| Status | Color | Meaning |
|---|---|---|
| Order now | Red | Stock and open POs run out before a new order could arrive |
| PO too late | Red | Stock runs dry more than a week before the open PO lands. Ordering more will not help; speed up the PO |
| Watch | Amber | Within 2 weeks of the "order now" line |
| OK | Green | Covered |
| No recent sales | Grey | No real sale in 90+ days. Never suggested for ordering |

"Stuck with" has four kinds of lots: **Expired**, **Under 6 months** (already inside the line), **Will go under 6 months** (at today's sales pace, part of the lot will still be unsold when it crosses the line), and **Slow at Harbor** (would take more than 90 days to sell). Value at risk = units at risk × the lot's cost.

Every business number (lead times, safety days, thresholds) is in `app/config.py`.

## What Dana told us

I sent Dana five questions after the call. Her answers, and what each one changed:

| Question | Dana's answer | What changed |
|---|---|---|
| Alaska pollock 28 days, Maine lobster 21 days? | Both are about right | Nothing. The app already used those numbers |
| Vietnam: plan on 11 weeks or 12? | Use 12 | Vietnam lead time is now 84 days |
| Lots inside 6 months: count them as stock? | No. Inside 6 months she discounts or dumps them | Those lots no longer count as stock for ordering. They still show under "Stuck with" |
| Booked, unshipped orders: subtract them? | Yes. They are already spoken for, and they are the whole sales team's orders, not only Marco's | Nothing. The app already subtracted every salesperson's booked orders |
| How long should "I've handled this" last? | Until the PO shows up in BlueTide, or two weeks, whichever comes first | The mark clears after 14 days, or when a new open PO for that item appears |

## Key assumptions

**Dates and snapshots**
- Today is Monday, Nov 16, 2026. The app never reads the computer clock. The stock count is from the night of Nov 15.
- Slash dates like 01/04/2026 are month/day/year. I checked the data: in all 102 slash dates the first number is never above 4, and the second goes up to 31.
- The on-hand file holds two nights. Only the latest night is used.

**What counts as stock**
- Not stock: lots on QA-HOLD or DAMAGED, old "ZZ" items, discontinued items, fresh items, expired lots, and lots inside 6 months of expiry.
- Stock in all three buildings (New Bedford, Providence, Harbor) counts the same for ordering. Dana said she moves it around.
- Items listed twice with different capital letters or spaces are merged. The row with the proper code and the most filled-in fields is kept.
- Items with a blank status are treated as active.

**Demand**
- Only real invoiced sales count. Removed: transfers between buildings (sales to internal customers), $0 samples, returns and credits, cancelled lines, and the one-off cruise line order.
- Returns are not taken off demand. Running out hurts more than overstock.
- Booked orders that are not shipped yet (from every salesperson) are taken off stock.

**Purchase orders**
- Only open POs count as incoming, as ordered minus received. Received, closed and cancelled POs are ignored.
- Exact duplicate PO lines are dropped, so incoming stock is not counted twice.
- Vendor expected dates are ignored because nobody updates them. Arrival = order date + the real lead time.

**Units**
- Every quantity is shown in the item's own unit: cases for most items, pounds for salmon sides and pollock blocks.
- Pack sizes are free text ("10 lb cs", "4x2.5lb", "10/2#", "5kg"). The app reads the pounds per case from that text to convert.

**Lead times and safety stock**

| Vendor | Where | Lead time | Safety days | Source |
|---|---|---|---|---|
| BXE | Vietnam | 84 | 14 | Dana: 12 weeks (BlueTide says 56) |
| AFS | Chile | 42 | 14 | Dana: about 6 weeks (blank in BlueTide) |
| MNP | Canada | 14 | 7 | Dana: about 2 weeks. "Less" safety for Canada is my guess of 7 |
| ASP | Alaska | 28 | 7 | Confirmed by Dana |
| DLC | Maine | 21 | 7 | Confirmed by Dana |
| OCN | USA | 45 | 14 | BlueTide's number. No other information |

**Status rules**
- "Watch" means within 14 days of the "order now" line.
- "PO too late" ignores gaps of 7 days or less, because PO arrival is an estimate.
- "No recent sales" means no real sale in 90 days.

**Stuck with**
- Lots sell oldest expiry first, and booked orders go out first.
- "Will go under 6 months" and "Slow at Harbor" use the last 8 weeks of sales.

**Handled**
- A mark lasts 14 days, or until an open PO for that item appears with an order date on or after the day of the mark. It uses the app's "today" (Nov 16).

## Run it

```
pip install -r requirements.txt
uvicorn app.main:app --reload     # then open http://127.0.0.1:8000
pytest                            # 23 tests. None of them calls the OpenAI API
```

JSON is available too: `/api/board` (every item) and `/api/items/<code>` (one item).

## Deploy (Render, free)

1. Push the repo to GitHub. On render.com choose **New > Web Service** and pick the repo.
2. Build command: `pip install -r requirements.txt`
3. Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
4. Free instances sleep when idle, so the first load can take about a minute. Open the link a few minutes before a demo.
5. Free hosting wipes the SQLite file on each redeploy, so "handled" marks reset.

## The assistant (optional)

A round button at the bottom left of every page (or Ctrl/Cmd+K) opens a small chat. It answers from the board's own numbers. The whole board is small, so it goes into the prompt as plain text. There is no search over documents and no database behind it.

- Chat history stays in this browser tab while you move between the board and item pages. Minimize keeps it. Close clears it. Nothing is stored on the server.
- To switch it on locally: copy `.env.example` to `.env` and put your own OpenAI key in it. Never commit `.env`. It is in `.gitignore`.
- `CHAT_MODEL` is optional. The default is `gpt-4o-mini`.
- On Render, add `OPENAI_API_KEY` (and `CHAT_MODEL` if you like) under **Environment**. Never put the key in the repo.
- Without a key the chat still opens and replies "The assistant is switched off." The rest of the app works the same.
- Each IP address can ask up to 30 questions an hour, so one visitor cannot run up the bill.

## Out of scope

- Fresh fish (Dana buys it daily and does not need help).
- Marco's needs: prices, route planning, writing emails ("Dana first").
- Logins, and a live data feed. The CSVs are loaded once at startup, as the brief allows.

## Future scope

In order of priority:

1. **Ask Dana about lots that cross the 6-month line before a new order could arrive.** Salmon 8oz lot L260817-02 (320 cases, New Bedford) goes under 6 months on Nov 30. Today it counts as stock until that day.
2. **A real database and a nightly import** instead of loading the CSVs at startup.
3. **Keep "handled" marks across redeploys.** This needs a hosted database; free hosting wipes the SQLite file.
4. **Safety stock per item** instead of per vendor.
5. **A suggested discount price** for stuck lots.
6. **Harbor storage cost in dollars.** This needs the pallet rate and pallets per lot, which are not in the exports.
7. **Draft the "speed up this PO" email** for "PO too late" items.
8. **A Monday-morning email or Slack alert** with the headline.
9. **Saved chat history per user, and search over documents**, only if the data grows. Today the whole board fits in the prompt, so no search is needed.
10. **Logins and roles.**
11. **More API tests and monitoring.**

## How it was planned and built

- The work went in small phases. Each phase was checked before the next one started.
- Tools: Claude in the chat app for planning, data analysis and the first build (phases 0 to 6). Claude Code for the final stages. The Ponytail plugin to trim code. `CLAUDE.md` (based on Andrej Karpathy's guidelines) as the working rules: think before coding, keep it simple, change only what is needed, check every step.
- Key numbers, such as SHR-1620's, were recomputed straight from the raw CSVs with separate code.

Phase by phase details are in [PHASES.md](PHASES.md).
