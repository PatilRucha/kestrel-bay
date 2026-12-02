"""Checks the web app end to end: pages load, unknown items 404, the handled button saves."""
# Used by: pytest. Runs against the real CSVs in data/raw.


def test_home_page_loads(client):
    r = client.get("/")
    assert r.status_code == 200 and "Kestrel Bay" in r.text


def test_item_page_loads(client):
    r = client.get("/item/SHR-1620")
    assert r.status_code == 200 and "SHR-1620" in r.text


def test_unknown_item_is_404(client):
    assert client.get("/item/NOPE-1").status_code == 404
    assert client.get("/api/items/NOPE-1").status_code == 404


def test_mark_then_unmark_handled(client):
    assert client.post("/api/items/SHR-1620/handled").json() == {"item": "SHR-1620", "handled": True}
    assert client.get("/api/items/SHR-1620").json()["handled"] is True

    assert client.delete("/api/items/SHR-1620/handled").json() == {"item": "SHR-1620", "handled": False}
    assert client.get("/api/items/SHR-1620").json()["handled"] is False
