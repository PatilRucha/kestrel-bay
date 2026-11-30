"""
build_preview.py - Phase 2: draw the pages from the real Phase 1 numbers.

It writes plain .html files into a `preview/` folder. Double-click
preview/index.html to open the Monday board in your browser. No server needed.

Usage (from the project root):
    python scripts/build_preview.py
"""
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.calc import explain_item, order_board, stuck_lots
from app.cleaning import load_clean
from app.presenters import board_view, item_view
from app.templating import FileUrls, make_env


def main():
    root = Path(__file__).resolve().parents[1]
    out = root / "preview"
    if out.exists():
        shutil.rmtree(out)
    (out / "item").mkdir(parents=True)
    shutil.copytree(root / "app" / "static", out / "static")

    c = load_clean(root / "data" / "raw")
    board = order_board(c)
    stuck = stuck_lots(c, board)
    env = make_env()

    # the Monday board
    html = env.get_template("board.html").render(v=board_view(c, board, stuck), urls=FileUrls(""))
    (out / "index.html").write_text(html, encoding="utf-8")

    # one page per item
    page = env.get_template("item.html")
    for code in board.index:
        v = item_view(c, board, explain_item(c, board, code))
        (out / "item" / f"{code}.html").write_text(page.render(v=v, urls=FileUrls("../")), encoding="utf-8")

    print(f"Built {len(board) + 1} pages. Open this file in your browser:\n  {out / 'index.html'}")


if __name__ == "__main__":
    main()
