"""
main.py - the web app. Start it with:   uvicorn app.main:app --reload

The CSVs are cleaned ONCE when the server starts. Each page request then just
draws the numbers. Pages and JSON endpoints use the same functions.
"""
# Used by: uvicorn (the start command) and the tests, through conftest.py.
import json
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app import chat, handled
from app.calc import explain_item, order_board, stuck_lots
from app.cleaning import load_clean
from app.presenters import board_view, item_view
from app.templating import WebUrls, make_env

ROOT = Path(__file__).resolve().parents[1]
env, urls = make_env(), WebUrls()

# Work out everything once, at startup.
data = load_clean(ROOT / "data" / "raw")
board = order_board(data)
stuck = stuck_lots(data, board)
handled.init()
summary = chat.build_summary(board, stuck, data.report)   # the assistant's only source of facts

app = FastAPI(title="Kestrel Bay Monday Order Board")
app.mount("/static", StaticFiles(directory=ROOT / "app" / "static"), name="static")


# Turns ' shr-1620 ' into 'SHR-1620', or answers 404 if there is no such item.
def item_code(code: str) -> str:
    code = code.strip().upper()
    if code not in board.index:
        raise HTTPException(404, "No such item")
    return code


def as_json(df):
    """DataFrame -> list of plain dicts (NaN and infinity become null)."""
    return json.loads(df.to_json(orient="records", date_format="iso"))


# ---- pages -----------------------------------------------------------------
# We keep our own Jinja environment (money filter, urls helper) and return HTMLResponse,
# instead of FastAPI's Jinja2Templates, so the templates work exactly as before.
@app.get("/", response_class=HTMLResponse)
async def home():
    v = board_view(data, board, stuck, handled.active(data.pos))
    return HTMLResponse(env.get_template("board.html").render(v=v, urls=urls))


@app.get("/item/{code}", response_class=HTMLResponse)
async def item_page(code: str):
    code = item_code(code)
    v = item_view(data, board, explain_item(data, board, code))
    v["handled"] = code in handled.active(data.pos)
    return HTMLResponse(env.get_template("item.html").render(v=v, urls=urls))


# ---- JSON API --------------------------------------------------------------
@app.get("/api/board")
async def api_board():
    marks = handled.active(data.pos)
    return JSONResponse(as_json(board.assign(handled=board.index.isin(list(marks)))))


@app.get("/api/items/{code}")
async def api_item(code: str):
    code = item_code(code)
    row = as_json(board.loc[[code]])[0]
    row["handled"] = code in handled.active(data.pos)
    return JSONResponse(row)


@app.post("/api/items/{code}/handled")
async def mark_handled(code: str):
    code = item_code(code)
    handled.mark(code)
    return JSONResponse({"item": code, "handled": True})


@app.delete("/api/items/{code}/handled")
async def unmark_handled(code: str):
    code = item_code(code)
    handled.unmark(code)
    return JSONResponse({"item": code, "handled": False})


# ---- assistant (optional) --------------------------------------------------
# A plain `def` (not async): FastAPI runs it in a worker thread, so a slow
# OpenAI call does not hold up other pages.
@app.post("/api/chat")
def api_chat(body: chat.ChatRequest, request: Request):
    if not chat.allowed(request.client.host):
        return JSONResponse({"reply": chat.TOO_MANY}, status_code=429)
    return JSONResponse({"reply": chat.answer(body.messages, summary)})
