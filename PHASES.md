# Phases

This is a take-home for Nammu: build Dana's Monday inventory app from a kickoff call transcript and 7 CSV exports, treating Nov 16, 2026 as today. I worked in small phases and made sure I understood each one before moving on.

## Phase 0: setup

- **Asked for:** agree on the goal, the stack and the working rules.
- **Changed:** created the project folder and the GitHub repo.
- **Checked:** the plan matched the two questions from the call: what will run out, and what are we stuck with.
- **Decision:** Python, not Next.js. One language for the data cleaning and the app, all business rules in one file, and easier to explain during a live change.

## Phase 1: data and logic

- **Asked for:** clean the CSVs and work out the numbers.
- **Changed:** `parsing.py`, `cleaning.py`, `calc.py` and `config.py`. Data traps found and handled:
  - two date styles in one column (month/day/year, proved from the data)
  - duplicate item rows that differ only in capital letters or spaces
  - two on-hand snapshots in one file (only the latest is used)
  - cases and pounds mixed, with free-text pack sizes
  - exact duplicate PO lines that would double-count incoming stock
  - messy status values
  - wrong or missing vendor lead times (BlueTide says 56 days for Vietnam; Dana said 10 to 12 weeks)
  - items that stopped selling
- **Checked:** SHR-1620 was recomputed from the raw CSVs with separate code, and the numbers matched.
- **Decisions:** every business number lives in `config.py`, so a rule change is a one-line edit. I added a "PO too late" status: SHR-1620 looks fine on totals, but it runs dry Dec 20 and its PO lands about Jan 25.

## Phase 2: pages

- **Asked for:** the board and the "why" page for each item.
- **Changed:** `presenters.py`, `templating.py`, the templates and `app.css`.
- **Checked:** both pages show the real numbers from the CSVs.
- **Decisions:** plain words, three status colors, and a layout that works on a phone. Plain CSS instead of a framework, so there is nothing to build or download.

## Dana's answers

- **Asked for:** I sent Dana 5 questions: pollock and lobster lead times, Vietnam 11 or 12 weeks, lots inside 6 months, booked orders, and how long "handled" lasts.
- **Changed:** Vietnam went from 77 to 84 days. Lots inside 6 months stopped counting as stock. "Handled" lasts 14 days or until the PO shows up.
- **Checked:** Atlantic Salmon 6oz (all 1,350 cases inside 6 months) now shows "Order now".
- **Decision:** I noticed one gap I had not asked about: a lot that crosses the 6-month line before a new order could arrive. I listed it as future scope instead of guessing.

## Phases 3 and 4: storage, web app and API

- **Asked for:** a web app with a JSON API, and a way to save "handled". I asked for FastAPI.
- **Changed:** `main.py` (pages and API), `handled.py` (SQLite) and `app.js` (the handled button).
- **Checked:** marking and unmarking an item through the API.
- **Decision:** the cleaned data is not loaded into a database. It is cleaned in memory at startup, because the brief allows loading the CSVs once. The brief lists a database, so the "handled" marks are saved in a small SQLite file.

## Phase 5: tests

- **Asked for:** tests for the parsing rules and for Dana's rules against the real CSVs, plus API tests.
- **Changed:** `tests/`.
- **Checked:** `pytest` passes.
- **Decision:** the rule tests run on the real CSVs, the same data Dana sees (for example "QA hold is not stock" and "SHR-1620 is PO too late").

## Phase 6: README and deploy

- **Asked for:** a README and the deploy steps.
- **Changed:** `README.md`.

## Final stages (Claude Code)

- **Asked for:** a set of small changes, one at a time:
  - the item sales chart shows 4 months for fine or not-selling items, and 12 months for items needing action
  - light and dark mode
  - a List/Chart switch on the board
  - a hover highlight on cards, rows and bars
  - an optional assistant that answers from the same data as the board
  - a trim of unused code with the Ponytail plugin
  - plain comments in the code
- **Changed:** `presenters.py`, `chat.py`, `main.py`, the templates, `app.css`, `app.js`, `chat.js` and `tests/`.
- **Checked:** `pytest` (23 tests) and the pages opened on the server after every stage. After the comments were added, every Python file was compared before and after, and the code was identical.
- **Decisions:**
  - The assistant gets a summary of the board inside its prompt. The data is small, so no search over documents is needed. The key lives in `.env`, and chat history is not saved on the server.
  - I tried a switch with three accent colors and removed it because it looked bad. One fixed accent is used now.
  - Status colors never change with the theme, so red always means "act".

## How I worked with AI

- **Planning:** Claude in the chat app for planning, data analysis and the first build (phases 0 to 6): the goal, the data problems, the business rules, and the questions for Dana.
- **Final stages:** Claude Code, one small stage at a time.
- **Rules:** `CLAUDE.md` (based on Andrej Karpathy's guidelines) as the working rules: think before coding, keep it simple, change only what is needed, check every step. The Ponytail plugin was used to find and remove unused code.
- **Checking:** I did not take numbers on trust. Key numbers were recomputed from the raw CSVs with separate code, every stage ended with the tests and a look at the pages, and I made each phase understandable to me before moving on.
