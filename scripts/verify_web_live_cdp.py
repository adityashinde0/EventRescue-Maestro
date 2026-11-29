"""
Live Server and Asset Verification Script
Tests all web assets, endpoints, security headers, and content integrity over HTTP.
Supports --self-test using an ephemeral local SecurityHTTPRequestHandler server.
"""
import argparse
import functools
import http.server
from pathlib import Path
import sys
import threading
import urllib.request

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))


class _ReusableThreadingHTTPServer(http.server.ThreadingHTTPServer):
    allow_reuse_address = True


def test_web_endpoints(base_url: str = "http://localhost:8000", check_security_headers: bool = False):
    print("=" * 60)
    print(f"TESTING LIVE WEB SERVER ENDPOINTS ({base_url})")
    print("=" * 60)

    endpoints = [
        ("/", 200, ("text/html",)),
        ("/index.html", 200, ("text/html",)),
        ("/styles.css", 200, ("text/css",)),
        ("/app.js", 200, ("text/javascript", "application/javascript")),
        ("/assets/diorama-artwork-clean.jpg", 200, ("image/jpeg",)),
        ("/favicon.svg", 200, ("image/svg+xml",)),
        ("/favicon.ico", 200, ("image/x-icon", "image/vnd.microsoft.icon", "image/ico")),
        ("/api/health", 200, ("application/json",)),
    ]

    proxy_handler = urllib.request.ProxyHandler({})
    opener = urllib.request.build_opener(proxy_handler)

    for path, expected_status, expected_ctypes in endpoints:
        url = base_url.rstrip("/") + path
        try:
            with opener.open(url, timeout=3) as res:
                status = res.status
                body = res.read()
                length = len(body)
                content_type = res.headers.get("Content-Type", "")
                assert status == expected_status, f"Expected {expected_status}, got {status}"
                assert length > 0, f"Empty response body for {path}"
                assert any(ct in content_type.lower() for ct in expected_ctypes), (
                    f"Unexpected Content-Type '{content_type}' for {path}; expected one of {expected_ctypes}"
                )
                if check_security_headers:
                    assert res.headers.get("X-Content-Type-Options") == "nosniff", (
                        f"Missing X-Content-Type-Options: nosniff on {path}"
                    )
                    assert res.headers.get("X-Frame-Options") == "DENY", (
                        f"Missing X-Frame-Options: DENY on {path}"
                    )
                print(f"  [OK] {path.ljust(35)} -> HTTP {status} ({length:,} bytes, {content_type})")
        except Exception as e:
            print(f"  [FAIL] {path} -> {e}")
            raise

    print(f"\n  [PASS] All {len(endpoints)} core web endpoints responding with HTTP 200 OK!\n")


def run_self_test():
    from scripts.run_web_console import SecurityHTTPRequestHandler, WEB_DIR

    handler = functools.partial(SecurityHTTPRequestHandler, directory=str(WEB_DIR))
    httpd = _ReusableThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        test_web_endpoints(base_url=f"http://127.0.0.1:{port}", check_security_headers=True)
    finally:
        httpd.shutdown()
        httpd.server_close()


def main():
    parser = argparse.ArgumentParser(description="Verify EventRescue Maestro web console endpoints")
    parser.add_argument("--url", default="http://localhost:8000", help="Target live web console base URL")
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Start an ephemeral local SecurityHTTPRequestHandler server on an open port for offline verification",
    )
    args = parser.parse_args()

    try:
        if args.self_test:
            run_self_test()
        else:
            test_web_endpoints(base_url=args.url)
    except Exception as exc:
        if args.self_test:
            print(f"\n[ERROR] Self-test failed: {exc}", file=sys.stderr)
        else:
            print(
                f"\n[ERROR] Could not verify live server at {args.url}: {exc}\n"
                "Start the console via `python3 scripts/run_web_console.py --no-browser` or pass `--self-test`.",
                file=sys.stderr,
            )
        sys.exit(1)


if __name__ == "__main__":
    main()
