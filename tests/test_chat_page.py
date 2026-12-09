import re

from fastapi.testclient import TestClient

from app.main import app


def test_chat_page_served_and_has_no_embedded_key():
    response = TestClient(app).get("/chat")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "X-API-Key" in response.text
    assert not re.search(r"ska_[A-Za-z0-9_-]{30,}", response.text)
    assert ".innerHTML" not in response.text
