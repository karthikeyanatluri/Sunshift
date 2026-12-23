from fastapi.testclient import TestClient
from backend.app.main import app

def test_demo_blocks_all_shared_writes_even_loopback(monkeypatch):
    monkeypatch.setenv("SUNSHIFT_PUBLIC_DEMO", "1")
    client=TestClient(app)
    for method,path in [
        ("PUT","/api/settings"),("PUT","/api/building/settings"),
        ("POST","/api/replay/progress"),("POST","/api/jobs/decision"),
        ("POST","/api/current-data/import"),("POST","/api/building/import"),
        ("POST","/api/building/drawing/extract"),("DELETE","/api/current-data/2026-12-23")
    ]:
        result=client.request(method,path,json={})
        assert result.status_code==403,(path,result.text)
    assert client.get("/api/building/settings").json()["public_demo"] is True
    # The schema, not the read-only guard, rejects missing simulation inputs.
    assert client.post("/api/simulate",json={}).status_code==422
    assert client.post("/api/building/simulate",json={}).status_code==422
