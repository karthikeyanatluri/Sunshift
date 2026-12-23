"""Launch the current SunShift backend without reusing a conflicting port."""
import argparse
import socket
import threading
import time
import webbrowser

import uvicorn


def reserve_port(host, preferred=8000, attempts=11):
    last_error = None
    for port in range(preferred, min(preferred + attempts, 65536)):
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            # Do not share a listening port with an older service on Windows.
            if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            sock.bind((host, port))
            sock.listen(socket.SOMAXCONN)
            return sock, port
        except OSError as exc:
            last_error = exc
            sock.close()
    raise OSError(f"Cannot reserve a SunShift port from {preferred}. Stop an old server and retry.") from last_error


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", choices=("127.0.0.1", "0.0.0.0"), default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--open-browser", action="store_true")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("Port must be from 1 to 65535")
    with reserve_port(args.host, args.port)[0] as sock:
        port = sock.getsockname()[1]
        url = f"http://127.0.0.1:{port}/"
        if port != args.port:
            print(f"Port {args.port} is occupied or unavailable. Starting the current SunShift on {port} instead.", flush=True)
        print(f"SunShift: {url}", flush=True)
        if args.host == "0.0.0.0":
            print(f"On a trusted local network, use http://YOUR-WIFI-IP:{port}/. Use ipconfig to find it.", flush=True)
        print("Keep this window open; Ctrl+C stops SunShift.", flush=True)
        server = uvicorn.Server(uvicorn.Config("backend.app.main:app", host=args.host, port=port, proxy_headers=False))
        if args.open_browser:
            def open_after_start():
                while not server.started and not server.should_exit:
                    time.sleep(0.1)
                if server.started:
                    try:
                        webbrowser.open(url, new=2)
                    except Exception as exc:
                        print(f"Open {url} manually: {exc}", flush=True)
            threading.Thread(target=open_after_start, daemon=True).start()
        server.run(sockets=[sock])


if __name__ == "__main__":
    main()
