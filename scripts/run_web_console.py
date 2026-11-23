#!/usr/bin/env python3
"""
EventRescue Maestro — Web Console Launcher
Serves the web/ dashboard via a local HTTP server and opens it in the default browser.
Serving over localhost HTTP is required for Web Crypto API (SHA-256 subtle digest)
and to avoid local file:// CORS and security sandbox restrictions.
"""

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


def find_free_port(start_port: int = 8000, max_attempts: int = 20) -> int:
    """Find the first available TCP port starting from start_port."""
    for port in range(start_port, start_port + max_attempts):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex(("127.0.0.1", port)) != 0:
                return port
    return start_port


def main():
    if not WEB_DIR.exists():
        print(f"[-] Error: Web directory not found at {WEB_DIR}", file=sys.stderr)
        sys.exit(1)

    port = find_free_port(8000)
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(WEB_DIR))

    print("=" * 68)
    print("  EVENTRESCUE MAESTRO — FESTIVAL COMMAND WEB CONSOLE")
    print("=" * 68)
    print(f"[*] Serving web dashboard from: {WEB_DIR}")
    print(f"[*] Local URL: http://localhost:{port}/index.html")
    print("[-] Note: Serving over localhost is required for Web Crypto SHA-256 signing.")
    print("[*] Press Ctrl+C in this terminal to shut down the console server.")
    print("=" * 68)

    url = f"http://localhost:{port}/index.html"

    # Open browser in a separate thread after 0.5s
    def open_browser():
        time.sleep(0.5)
        webbrowser.open(url)

    threading.Thread(target=open_browser, daemon=True).start()

    try:
        with http.server.ThreadingHTTPServer(("127.0.0.1", port), handler) as httpd:
            httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n[*] Shutting down EventRescue Web Console server. Goodbye!")
        sys.exit(0)


if __name__ == "__main__":
    main()
