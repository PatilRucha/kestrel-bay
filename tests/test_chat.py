"""The assistant. No test here calls the real OpenAI API."""
# Used by: pytest. Runs with no API key, so it costs nothing.
from app import chat


def test_summary_has_item_codes_and_stuck_lots(client):   # client: starts the app with a throwaway database
    from app.main import summary   # built once at startup from the same data as the board
    assert "SHR-1620" in summary and "PO too late" in summary
    assert "lot L260706-02 at Harbor" in summary
    assert "STUCK LOTS" in summary and "DATA NOTES" in summary


def test_no_key_gives_the_friendly_message(client, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    r = client.post("/api/chat", json={"messages": [{"role": "user", "content": "Hi"}]})
    assert r.status_code == 200 and r.json() == {"reply": chat.OFF}


def test_bad_input_is_rejected(client):
    hi = {"role": "user", "content": "Hi"}
    assert client.post("/api/chat", json={"messages": [hi] * 11}).status_code == 422            # too many messages
    assert client.post("/api/chat", json={"messages": [{"role": "user", "content": "x" * 1001}]}).status_code == 422  # too long
    assert client.post("/api/chat", json={"messages": []}).status_code == 422                     # empty
    assert client.post("/api/chat", json={"messages": [{"role": "system", "content": "Hi"}]}).status_code == 422  # no system role


def test_rate_limit_per_ip():
    ip = "203.0.113.9"
    assert all(chat.allowed(ip) for _ in range(chat.MAX_PER_HOUR))
    assert not chat.allowed(ip)
