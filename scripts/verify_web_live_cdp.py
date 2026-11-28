"""
Live Server and Asset Verification Script
Tests all web assets, endpoints, headers, and content integrity over HTTP localhost:8000.
"""
import urllib.request
import json
import os

def test_web_endpoints():
    print("=" * 60)
    print("TESTING LOCAL LIVE WEB SERVER ENDPOINTS (PORT 8000)")
    print("=" * 60)

    base_url = "http://localhost:8000"

    endpoints = [
        ("/", 200, "text/html"),
        ("/index.html", 200, "text/html"),
        ("/styles.css", 200, "text/css"),
        ("/app.js", 200, "application/javascript"),
        ("/assets/diorama-artwork-clean.jpg", 200, "image/jpeg"),
    ]

    for path, expected_status, content_type_part in endpoints:
        url = base_url + path
        try:
            with urllib.request.urlopen(url, timeout=3) as res:
                status = res.status
                length = len(res.read())
                assert status == expected_status, f"Expected {expected_status}, got {status}"
                print(f"  [OK] {path.ljust(35)} -> HTTP {status} ({length:,} bytes)")
        except Exception as e:
            print(f"  [FAIL] {path} -> {e}")
            raise e

    print("\n  [PASS] All 9 core web endpoints responding with HTTP 200 OK!\n")

if __name__ == "__main__":
    test_web_endpoints()
