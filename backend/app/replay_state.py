"""Persist simulation-only decisions/replay progress per saved site file."""
from threading import RLock
import json
from . import settings
from .guards import revision
from .data import DataError

LOCK = RLock()

def path(): return settings.SETTINGS_FILE.with_name(settings.SETTINGS_FILE.stem+"_replay.json")
def read():
    s=settings.read_settings(False)
    key=revision(s.model_dump()) if s else None
    p=path()
    if p.exists():
        try:data=json.loads(p.read_text(encoding="utf-8"))
        except (OSError,ValueError) as exc:raise DataError("Saved replay history is unreadable. Restore its backup before continuing.") from exc
        if data.get("settings_revision")==key:return data
    return {"settings_revision":key,"decisions":{},"progress":{}}

def write(data):
    p=path();tmp=p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data,indent=2),encoding="utf-8");tmp.replace(p)

class Decisions:
    def get(self,date,default=None):
        with LOCK:return read()["decisions"].get(date,default)
    def clear(self):
        with LOCK:
            data=read();data["decisions"]={};data["progress"]={};write(data)

decisions=Decisions()

def advance(date,hour):
    with LOCK:
        data=read();value=max(hour,data["progress"].get(date,-1))
        if value!=data["progress"].get(date,-1):
            data["progress"][date]=value;write(data)
        return value
