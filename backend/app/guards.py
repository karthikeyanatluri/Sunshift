"""Local-only writes, bounded request bodies and optimistic revisions."""
import hashlib
import ipaddress
import json
import math
import os
from starlette.responses import PlainTextResponse

MAX_BODY = 16 * 1024 * 1024
MAX_NUMBER = 10**12  # numerical guard, not an equipment assumption
MAX_CSV_BYTES = 2 * 1024 * 1024
MAX_CSV_ROWS = 10000
MAX_READINGS = 100000
READ_ONLY_POST = {"/api/simulate", "/api/building/simulate", "/api/building/drawing/extract"}

def local_client(host):
    if host == "testclient":  # synthetic ASGI TestClient address, never a network IP
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False

def revision(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, separators=(",", ":"), default=str).encode()).hexdigest()

def validate_numbers(obj):
    for k, v in obj.model_dump().items():
        if isinstance(v, (float, int)) and not isinstance(v, bool) and (abs(v)>MAX_NUMBER or not math.isfinite(v)):
            raise ValueError(f"{k}: value exceeds supported numerical range")
    return obj

class RequestGuard:
    def __init__(self, app): self.app = app
    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not scope["path"].startswith("/api/"):
            return await self.app(scope, receive, send)
        method, path = scope["method"], scope["path"].rstrip("/")
        headers = {k.lower(): v for k,v in scope["headers"]}
        if method in ("POST", "PUT", "PATCH", "DELETE"):
            if os.environ.get("SUNSHIFT_PUBLIC_DEMO") == "1" and not (method == "POST" and path in ("/api/simulate","/api/building/simulate")):
                return await PlainTextResponse("Public demonstration is read-only. No shared records can be changed.",403)(scope,receive,send)
            if path not in READ_ONLY_POST and not local_client((scope.get("client") or ("",))[0]):
                return await PlainTextResponse("Read-only over the network. Edit settings and readings on the server computer.",403)(scope,receive,send)
            hostname=headers.get(b"host",b"").decode("ascii",errors="ignore")
            hostname=hostname[1:].split("]",1)[0] if hostname.startswith("[") else hostname.split(":",1)[0]
            if path not in READ_ONLY_POST and hostname not in ("localhost","127.0.0.1","::1") and not ((scope.get("client") or ("",))[0]=="testclient" and hostname=="testserver"):
                return await PlainTextResponse("Use the local SunShift address to edit records.",403)(scope,receive,send)
            # Browser cross-site requests may not mutate the local server.
            origin=headers.get(b"origin")
            host=headers.get(b"host",b"")
            if origin and origin not in (b"http://"+host,b"https://"+host):
                return await PlainTextResponse("Cross-origin requests are blocked.",403)(scope,receive,send)
            if headers.get(b"sec-fetch-site") == b"cross-site":
                return await PlainTextResponse("Cross-site requests are blocked.",403)(scope,receive,send)
            if method=="PUT" and path in ("/api/settings","/api/building/settings") and b"sec-fetch-site" in headers and b"if-match" not in headers:
                return await PlainTextResponse("Reload the settings form before saving (revision required).",409)(scope,receive,send)
            try: length=int(headers.get(b"content-length",b"0"))
            except ValueError: length=MAX_BODY+1
            if length>MAX_BODY:
                return await PlainTextResponse("Request exceeds 16 MiB.",413)(scope,receive,send)
            chunks=[];total=0
            while True:
                message=await receive()
                if message["type"]=="http.disconnect":return
                chunk=message.get("body",b"");total+=len(chunk)
                if total>MAX_BODY:
                    return await PlainTextResponse("Request exceeds 16 MiB.",413)(scope,receive,send)
                chunks.append(chunk)
                if not message.get("more_body"):break
            delivered=False
            async def replay():
                nonlocal delivered
                if not delivered:
                    delivered=True
                    return {"type":"http.request","body":b"".join(chunks),"more_body":False}
                return await receive()
            return await self.app(scope,replay,send)
        return await self.app(scope,receive,send)
