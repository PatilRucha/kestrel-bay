"""
templating.py - sets up the HTML templates and the link helper.

Templates never write a link by hand. They call urls.home(), urls.item(code)
and urls.static(name), so every link lives in one place (WebUrls below).
"""
# Used by: main.py (make_env and WebUrls).
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

TEMPLATE_DIR = Path(__file__).parent / "templates"


# Jinja setup: the templates folder, safe HTML escaping, and a 'money' filter ($1,234).
def make_env() -> Environment:
    env = Environment(
        loader=FileSystemLoader(str(TEMPLATE_DIR)),
        autoescape=select_autoescape(["html"]),
    )
    env.filters["money"] = lambda x: f"${x:,.0f}"
    return env


class WebUrls:
    """Links for the web app."""

    def home(self) -> str:
        return "/"

    def item(self, code: str) -> str:
        return f"/item/{code}"

    def static(self, name: str) -> str:
        return f"/static/{name}"
