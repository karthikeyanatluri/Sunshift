import socket
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.serve import reserve_port


def test_current_api_health():
    c = TestClient(app)
    assert c.get("/api/health").json() == {"service": "SunShift", "api_revision": 2, "ready": True}
    assert c.get("/api/settings").status_code == 200
    assert c.get("/api/building/settings").status_code == 200


def test_launch_avoids_conflicting_port():
    with socket.socket() as old:
        old.bind(("127.0.0.1", 0))
        old.listen()
        preferred = old.getsockname()[1]
        listener, selected = reserve_port("127.0.0.1", preferred, 11)
        with listener:
            assert selected != preferred
            assert listener.getsockname()[1] == selected
