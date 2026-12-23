"""Initialize an empty deployment container, never overwrite local data."""
import json
import os
from pathlib import Path
from backend.app import building, settings

def main():
    if os.environ.get("SUNSHIFT_PUBLIC_DEMO") != "1":
        raise SystemExit("Public demo flag required.")
    if (settings.SETTINGS_FILE.parent / "current_days.json").exists():
        raise SystemExit("Imported data must not be present in a public demo.")
    source = Path(__file__).with_name("demo_site.json")
    site = settings.Settings.model_validate_json(source.read_text(encoding="utf-8"))
    profile = building.Settings(team_name="Team Simharasi",
        contact_email=os.environ.get("SUNSHIFT_CONTACT_EMAIL", ""),
        effective_date="2026-12-23")
    payload = {"settings": profile.model_dump(mode="json"), "readings": [], "decisions": []}
    if building.legal_missing(payload["settings"]):
        raise SystemExit("Public release blocked: complete approved legal metadata.")
    if settings.SETTINGS_FILE.exists() or building.FILE.exists():
        if (settings.SETTINGS_FILE.exists() and building.FILE.exists()
            and settings.read_settings().model_dump() == site.model_dump()
            and building.read() == payload):
            return
        raise SystemExit("Refusing to overwrite existing site or building data.")
    settings.save_settings(site)
    building.write(payload)

if __name__ == "__main__":
    main()
