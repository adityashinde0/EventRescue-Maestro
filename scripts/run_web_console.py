#!/usr/bin/env python3
"""
EventRescue Maestro — Web Console Launcher
Serves the web/ dashboard via a resilient local HTTP server and opens it in the default browser.
Serving over localhost HTTP is required for Web Crypto API (SHA-256 subtle digest)
and to avoid local file:// CORS and security sandbox restrictions.
"""

import argparse
import functools
import http.server
import os
from pathlib import Path
import socket
import sys
import threading
import time
import webbrowser

ROOT_DIR = Path(__file__).resolve().parent.parent
WEB_DIR = ROOT_DIR / "web"


class SecurityHTTPRequestHandler(http.server.SimpleHTTPRequestHandler):
    """SimpleHTTPRequestHandler with hardened security headers and safe method enforcement."""

    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; "
            "img-src 'self' data: https:; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
            "font-src 'self' https://fonts.gstatic.com; "
            "script-src 'self'; "
            "connect-src 'self'; "
            "frame-ancestors 'none';"
        )
        super().end_headers()

    def do_POST(self):
        self.send_error(405, "Method Not Allowed")

    def do_PUT(self):
        self.send_error(405, "Method Not Allowed")

    def do_DELETE(self):
        self.send_error(405, "Method Not Allowed")


def find_bindable_server(preferred_ports=(8000, 8080, 8081, 8888, 3000, 5000), host="127.0.0.1", handler=None):
    """
    Finds the first port that can actually be bound without PermissionError or AddressAlreadyInUse.
    Returns the initialized (httpd, port).
    """
    # Build list of candidate ports
    candidates = list(preferred_ports)
    for p in range(8001, 8025):
        if p not in candidates:
            candidates.append(p)

    last_error = None
    for port in candidates:
        try:
            http.server.ThreadingHTTPServer.allow_reuse_address = True
            httpd = http.server.ThreadingHTTPServer((host, port), handler)
            return httpd, port
        except (OSError, PermissionError) as err:
            last_error = err
            continue

    # Fallback: bind to port 0 (OS allocates any available ephemeral port)
    try:
        http.server.ThreadingHTTPServer.allow_reuse_address = True
        httpd = http.server.ThreadingHTTPServer((host, 0), handler)
        port = httpd.server_address[1]
        return httpd, port
    except Exception as err:
        print(f"[-] Fatal error: Could not bind HTTP server to any port: {err}", file=sys.stderr, flush=True)
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(description="EventRescue Maestro Web Console Server")
    parser.add_argument("--port", type=int, default=None, help="Specific port to bind (default: auto-detect from 8000)")
    parser.add_argument("--no-browser", action="store_true", help="Do not automatically launch the browser")
    parser.add_argument("--host", type=str, default="127.0.0.1", help="Host interface to bind to (default: 127.0.0.1)")
    args = parser.parse_args()

    if not WEB_DIR.exists():
        print(f"[-] Error: Web directory not found at {WEB_DIR}", file=sys.stderr, flush=True)
        sys.exit(1)

    handler = functools.partial(SecurityHTTPRequestHandler, directory=str(WEB_DIR))

    if args.port:
        preferred = (args.port,)
    else:
        preferred = (8000, 8080, 8081, 8888, 3000, 5000)

    httpd, port = find_bindable_server(preferred_ports=preferred, host=args.host, handler=handler)

    url_localhost = f"http://localhost:{port}/index.html"
    url_ip = f"http://{args.host}:{port}/index.html"

    print("=" * 68, flush=True)
    print("  EVENTRESCUE MAESTRO — FESTIVAL COMMAND WEB CONSOLE", flush=True)
    print("=" * 68, flush=True)
    print(f"[*] Serving web dashboard from: {WEB_DIR}", flush=True)
    print(f"[+] Server Active: {url_localhost}", flush=True)
    print(f"    (Direct IP):   {url_ip}", flush=True)
    print("[-] Note: Serving over HTTP is required for Web Crypto SHA-256 signing.", flush=True)
    print("[*] Press Ctrl+C in this terminal to shut down the console server.", flush=True)
    print("=" * 68, flush=True)

    if not args.no_browser:
        def open_browser():
            time.sleep(0.5)
            try:
                print(f"[*] Opening browser to {url_localhost} ...", flush=True)
                webbrowser.open(url_localhost)
            except Exception as err:
                print(f"[-] Note: Could not auto-launch browser ({err}). Please open {url_localhost} manually.", flush=True)

        threading.Thread(target=open_browser, daemon=True).start()

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n[*] Shutting down EventRescue Web Console server. Goodbye!", flush=True)
    finally:
        httpd.server_close()
        sys.exit(0)


if __name__ == "__main__":
    main()
