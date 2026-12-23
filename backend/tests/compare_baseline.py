import hashlib,json,tempfile
from pathlib import Path
from fastapi.testclient import TestClient
import backend.app.settings as store
from backend.app.main import app
from backend.tests.conftest import settings
with tempfile.TemporaryDirectory() as d:
    store.SETTINGS_FILE=Path(d)/"settings.json"
    client=TestClient(app)
    client.put("/api/settings",json=settings.__wrapped__().model_dump())
    for url in ("/api/forecast?date=2019-06-21","/api/plan?date=2019-06-21"):
        response=client.get(url)
        print(url,response.status_code,hashlib.sha256(json.dumps(response.json(),sort_keys=True).encode()).hexdigest())
