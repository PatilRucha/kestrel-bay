"""
chat.py - the optional assistant. It answers questions from the board's own numbers.

No RAG and no vector database: the whole board is small, so we write it out once as
plain text and put it in the system prompt. The model only sees what the board shows.

The key is read from the environment (or a local .env file). It is never sent to the
browser and never logged. With no key, or if the call fails, the app shows a short
friendly line instead and everything else keeps working.
"""
# Used by: main.py (builds the summary once at startup and answers /api/chat). Tests: test_chat.py.
import os
import time
from collections import defaultdict, deque
from pathlib import Path
from typing import Literal

import pandas as pd
from dotenv import load_dotenv
from openai import OpenAI
from pydantic import BaseModel, Field

from app import config
from app.presenters import LOCATION_NAME, STATUS_LABEL, STUCK_LABEL, _d, pretty_name

load_dotenv(Path(__file__).resolve().parents[1] / ".env")   # does nothing if there is no .env file

MAX_CHARS = 1000        # per message
MAX_MESSAGES = 10       # per request (the browser sends the last 10)
MAX_PER_HOUR = 30       # requests per IP address

OFF = "The assistant is switched off."
UNAVAILABLE = "The assistant is unavailable right now. Please try again later."
TOO_MANY = "Too many questions this hour. Please try again later."

RULES = """You help Dana, a purchasing manager at a frozen seafood distributor. She is not technical.
Rules:
- Answer ONLY from the data below. If the answer is not in it, say "I don't have that".
- Never invent or estimate numbers. Only repeat or add up numbers that are in the data.
- Keep answers short, in plain English. Name the item codes you talk about.
- For "how much" questions about stuck stock, give both the quantity and the dollars at risk,
  list every matching lot (expired lots count as stuck), and use the STUCK TOTALS lines for sums.
- You cannot take actions or place orders. Do not offer to.
"""


# ---- input checks (FastAPI rejects anything else with a 422 before our code runs) ----
class Message(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=MAX_CHARS)


class ChatRequest(BaseModel):
    messages: list[Message] = Field(min_length=1, max_length=MAX_MESSAGES)


# ---- the data, written out as plain text ----
def build_summary(board: pd.DataFrame, stuck: pd.DataFrame, notes: list) -> str:
    """One line per item, then the stuck lots, then the data notes."""
    lines = [f"Today is {_d(config.TODAY)}, {config.TODAY.year}. Quantities are in each item's unit.", "", "ITEMS"]
    for _, r in board.iterrows():
        u = r["uom"].lower()
        line = (
            f"{r['item_code']} {pretty_name(r['description'])}: {STATUS_LABEL[r['status']]}. "
            f"Sellable {r['sellable_on_hand']:,.0f} {u}, booked {r['booked']:,.0f}, on order {r['open_po']:,.0f}. "
            f"Sells {r['rate']:.1f}/day. Stock+POs cover {r['cover_with_po_days']:.0f} days; "
            f"a new order takes {r['need_days']:.0f} days. "
            f"Runs out {_d(r['runout_date']) or '-'} (with open POs {_d(r['runout_date_with_po']) or '-'}). "
            f"Suggested order {r['suggested_order']:,.0f} {u}."
        )
        if r["status"] == "PO TOO LATE":
            line += f" Open PO lands in about {r['next_po_in_days']:.0f} days, a gap of {r['gap_days']:.0f} days with no stock."
        lines.append(line)

    lines += ["", f"STUCK LOTS (total at risk ${stuck['at_risk_value'].sum():,.0f}, "
                  f"of which at Harbor ${stuck.loc[stuck['at_harbor'], 'at_risk_value'].sum():,.0f})"]
    for _, r in stuck.iterrows():
        lines.append(
            f"{r['item_code']} {pretty_name(r['description'])}, lot {r['lot_no']} at "
            f"{LOCATION_NAME.get(r['location'], r['location'])}: {r['qty']:,.0f} {r['uom'].lower()}, "
            f"expires {_d(r['expiry_date'])}, {r['expiry_date'].year}. {STUCK_LABEL[r['status']]}. "
            f"${r['at_risk_value']:,.0f} at risk."
        )

    # ready-made totals per item, so the model never has to add up lots itself
    lines += ["", "STUCK TOTALS BY ITEM"]
    for code, g in stuck.groupby("item_code"):
        u, h = g["uom"].iloc[0].lower(), g[g["at_harbor"]]
        lines.append(
            f"{code} {pretty_name(g['description'].iloc[0])}: {len(g)} lots, {g['qty'].sum():,.0f} {u}, "
            f"${g['at_risk_value'].sum():,.0f} at risk. At Harbor: {len(h)} lots, {h['qty'].sum():,.0f} {u}, "
            f"${h['at_risk_value'].sum():,.0f} at risk."
        )

    lines += ["", "DATA NOTES (what was left out of the numbers)"] + [f"- {n}" for n in notes]
    return "\n".join(lines)


# ---- a simple in-memory limit: at most MAX_PER_HOUR requests per IP ----
_recent = defaultdict(deque)   # ip -> times of its requests in the last hour


# True if this IP asked fewer than MAX_PER_HOUR questions in the last hour.
# It stops one visitor from running up the OpenAI bill.
def allowed(ip: str) -> bool:
    now, times = time.time(), _recent[ip]
    while times and now - times[0] > 3600:
        times.popleft()
    if len(times) >= MAX_PER_HOUR:
        return False
    times.append(now)
    return True


# Sends the rules, the board summary and the chat so far to OpenAI, and returns the reply text.
def answer(messages: list[Message], summary: str) -> str:
    key = os.environ.get("OPENAI_API_KEY")
    if not key:
        return OFF
    try:
        client = OpenAI(api_key=key, timeout=30)
        reply = client.chat.completions.create(
            model=os.environ.get("CHAT_MODEL", "gpt-4o-mini"),
            max_tokens=500,
            messages=[{"role": "system", "content": RULES + "\n" + summary}]
            + [{"role": m.role, "content": m.content} for m in messages],
        )
        return reply.choices[0].message.content.strip()
    except Exception:
        return UNAVAILABLE   # never show the raw error: it could contain request details
