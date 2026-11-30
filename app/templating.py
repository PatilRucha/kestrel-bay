"""
templating.py - sets up the HTML templates and the link helpers.

The same templates are used in two places:
  * Phase 2: scripts/build_preview.py writes plain .html files you can open by double-click.
  * Phase 4: the FastAPI app serves them as real web pages.

Only the links differ between the two (a file link vs a web address), so templates
never write a link by hand. They call urls.home(), urls.item(code) and urls.static(name).
"""
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

TEMPLATE_DIR = Path(__file__).parent / "templates"


def make_env() -> Environment:
    env = Environment(
        loader=FileSystemLoader(str(TEMPLATE_DIR)),
        autoescape=select_autoescape(["html"]),
    )
    env.filters["money"] = lambda x: f"${x:,.0f}"
    return env


class FileUrls:
    """Links for the static preview (open the .html files straight from disk)."""

    def __init__(self, prefix: str = ""):
        self.prefix = prefix  # "" on the board page, "../" on item pages

    def home(self) -> str:
        return f"{self.prefix}index.html"

    def item(self, code: str) -> str:
        return f"{self.prefix}item/{code}.html"

    def static(self, name: str) -> str:
        return f"{self.prefix}static/{name}"


class WebUrls:
    """Links for the real web app (used in Phase 4)."""

    def home(self) -> str:
        return "/"

    def item(self, code: str) -> str:
        return f"/item/{code}"

    def static(self, name: str) -> str:
        return f"/static/{name}"
