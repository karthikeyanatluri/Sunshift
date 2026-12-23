import pytest
from fastapi.testclient import TestClient
from backend.app.main import app
def test_static_legal_and_favicon():
    c=TestClient(app)
    for path in ["/privacy","/terms","/favicon.svg"]:
        r=c.get(path)
        assert r.status_code==200
        assert "Set-Cookie" not in r.headers
    assert "svg" in c.get("/favicon.svg").headers["content-type"]
