from fastapi.testclient import TestClient
from backend.app.main import app


def test_dashboard_direct_links():
    client = TestClient(app)
    home = client.get("/")
    assert home.status_code == 200
    for page in ("overview", "forecast", "energy-plan", "buildings", "sandbox", "alerts", "daily-summary", "setup"):
        result = client.get("/" + page)
        assert result.status_code == 200
        assert result.content == home.content
    assert client.get("/api/settings").status_code == 200
    assert client.get("/api/unknown-navigation-test").status_code == 404
