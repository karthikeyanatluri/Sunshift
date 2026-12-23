"""Run before distributing a release; local development remains available."""
from backend.app.building import get_settings
state=get_settings()
if not state["release_ready"]:
    raise SystemExit("Release blocked: "+", ".join(state["release_missing"]))
print("Legal metadata complete")
