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
import json
from pathlib import Path
import sys
import threading
import time
import urllib.parse
import webbrowser
from typing import Any, Dict, Optional

ROOT_DIR = Path(__file__).resolve().parent.parent
WEB_DIR = ROOT_DIR / "web"
SCENARIOS_PATH = ROOT_DIR / "evaluations" / "scenarios.json"

# Add project root to sys.path so src imports resolve cleanly
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.case_manager import CaseManager
from src.approval_gate import ApprovalGate

GLOBAL_MANAGER = CaseManager()


class SecurityHTTPRequestHandler(http.server.SimpleHTTPRequestHandler):
    """SimpleHTTPRequestHandler with hardened security headers and live REST API support."""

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
            "script-src 'self' 'unsafe-inline'; "
            "connect-src 'self'; "
            "frame-ancestors 'none';",
        )
        super().end_headers()

    def _send_json(self, data: Any, status: int = 200):
        body = json.dumps(data, default=str, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path.startswith("/api/"):
            return self._handle_api_get(parsed)
        return super().do_GET()

    def do_POST(self):
        path = getattr(self, "path", None)
        if path and path.startswith("/api/"):
            parsed = urllib.parse.urlparse(path)
            return self._handle_api_post(parsed)
        self.send_error(405, "Method Not Allowed")

    def do_PUT(self):
        self.send_error(405, "Method Not Allowed")

    def do_DELETE(self):
        self.send_error(405, "Method Not Allowed")

    def _read_json_body(self) -> Dict[str, Any]:
        content_length = int(self.headers.get("Content-Length", 0))
        if content_length > 0:
            raw = self.rfile.read(content_length)
            return json.loads(raw.decode("utf-8"))
        return {}

    def _handle_api_get(self, parsed: urllib.parse.ParseResult):
        path = parsed.path.rstrip("/")
        if path == "/api/health":
            return self._send_json({"status": "healthy", "service": "EventRescue Maestro Live Console API"})

        if path == "/api/scenarios":
            if SCENARIOS_PATH.exists():
                with open(SCENARIOS_PATH, "r", encoding="utf-8") as f:
                    scenarios = json.load(f)
                return self._send_json(scenarios)
            return self._send_json({}, status=404)

        if path.startswith("/api/cases/"):
            case_id = path[len("/api/cases/"):]
            case = GLOBAL_MANAGER.cases.get(case_id)
            if not case:
                return self._send_json({"error": f"Case '{case_id}' not found"}, status=404)
            return self._send_json({
                "case_id": case.case_id,
                "correlation_id": case.correlation_id,
                "state": case.state,
                "plan_version": case.plan_version,
                "evidence_summary": case.evidence_summary,
                "active_plan": case.active_plan,
                "stale_evidence": case.stale_evidence,
                "feasibility_violations": case.feasibility_violations,
                "execution_results": case.execution_results,
                "audit_trail": case.audit_logger.get_trail(),
            })

        if path == "/api/cases":
            cases_summary = [
                {
                    "case_id": c.case_id,
                    "state": c.state,
                    "category": c.submission.get("incident_category"),
                    "headline": c.submission.get("headline"),
                }
                for c in GLOBAL_MANAGER.cases.values()
            ]
            return self._send_json(cases_summary)

        return self._send_json({"error": f"Unknown endpoint: {path}"}, status=404)

    def _handle_api_post(self, parsed: urllib.parse.ParseResult):
        path = parsed.path.rstrip("/")
        try:
            body = self._read_json_body()
        except Exception as e:
            return self._send_json({"error": f"Malformed JSON: {e}"}, status=400)

        # POST /api/scenarios/{id}/run
        if path.startswith("/api/scenarios/") and path.endswith("/run"):
            parts = path.split("/")
            scenario_id = parts[3].upper() if len(parts) >= 4 else "E-01"

            if not SCENARIOS_PATH.exists():
                return self._send_json({"error": "scenarios.json not found"}, status=500)

            with open(SCENARIOS_PATH, "r", encoding="utf-8") as f:
                raw_scenarios = json.load(f)

            if isinstance(raw_scenarios, list):
                scenarios = {s["scenario_id"]: s for s in raw_scenarios if "scenario_id" in s}
            else:
                scenarios = raw_scenarios

            if scenario_id not in scenarios:
                return self._send_json({"error": f"Scenario '{scenario_id}' not found"}, status=404)

            spec = scenarios[scenario_id]
            submission = spec.get("input_submission") or scenarios["E-01"]["input_submission"]

            # Run pipeline through CaseManager
            ok_ingest, case, err_ingest = GLOBAL_MANAGER.ingest_incident(submission)
            if not ok_ingest:
                return self._send_json({"success": False, "step": "ingest", "error": err_ingest}, status=400)

            ok_val, err_val = GLOBAL_MANAGER.enrich_and_validate(case)
            if case.stale_evidence or case.state == "NeedsInformation":
                return self._send_json({
                    "success": True,
                    "case_id": case.case_id,
                    "state": case.state,
                    "stale_evidence": case.stale_evidence,
                    "audit_trail": case.audit_logger.get_trail(),
                })

            ok_sum, summary, err_sum = GLOBAL_MANAGER.run_evidence_summarizer(case)
            if not ok_sum:
                return self._send_json({
                    "success": False,
                    "step": "summarize",
                    "case_id": case.case_id,
                    "error": err_sum,
                    "audit_trail": case.audit_logger.get_trail(),
                })

            ok_plan, plan, err_plan = GLOBAL_MANAGER.run_recovery_planner(case)
            if not ok_plan:
                return self._send_json({
                    "success": True,
                    "step": "plan_feasibility_blocked",
                    "case_id": case.case_id,
                    "state": case.state,
                    "violations": case.feasibility_violations,
                    "active_plan": case.active_plan,
                    "audit_trail": case.audit_logger.get_trail(),
                })

            return self._send_json({
                "success": True,
                "case_id": case.case_id,
                "state": case.state,
                "plan_version": case.plan_version,
                "active_plan": case.active_plan,
                "audit_trail": case.audit_logger.get_trail(),
            })

        # POST /api/cases/{id}/decision
        if "/cases/" in path and path.endswith("/decision"):
            parts = path.split("/")
            case_id = parts[3]
            case = GLOBAL_MANAGER.cases.get(case_id)
            if not case:
                return self._send_json({"error": f"Case '{case_id}' not found"}, status=404)

            decision_type = body.get("decision", "APPROVE")
            if decision_type == "REJECT":
                ok, err = GLOBAL_MANAGER.reject_case(case, reason=body.get("comments", "Rejected by reviewer"))
                return self._send_json({"success": ok, "state": case.state, "error": err})

            if decision_type == "REQUEST_INFORMATION":
                ok, err = GLOBAL_MANAGER.request_information(case, missing_fields=body.get("missing_fields", []))
                return self._send_json({"success": ok, "state": case.state, "error": err})

            if decision_type == "ESCALATE":
                ok, err = GLOBAL_MANAGER.escalate_case_manually(case, reason=body.get("comments", "Escalated by reviewer"))
                return self._send_json({"success": ok, "state": case.state, "error": err})

            if decision_type == "APPROVE":
                ok, err = GLOBAL_MANAGER.authorize_and_approve(case, body)
                if not ok:
                    return self._send_json({"success": False, "error": err}, status=400)
                exec_ok, results = GLOBAL_MANAGER.execute_plan(case)
                return self._send_json({
                    "success": exec_ok,
                    "state": case.state,
                    "results": results,
                    "audit_trail": case.audit_logger.get_trail(),
                })

        # POST /api/cases/{id}/edit
        if "/cases/" in path and path.endswith("/edit"):
            parts = path.split("/")
            case_id = parts[3]
            case = GLOBAL_MANAGER.cases.get(case_id)
            if not case:
                return self._send_json({"error": f"Case '{case_id}' not found"}, status=404)

            new_plan = body.get("plan", {})
            ok, err = GLOBAL_MANAGER.edit_and_resubmit_plan(case, new_plan)
            return self._send_json({
                "success": ok,
                "case_id": case.case_id,
                "state": case.state,
                "plan_version": case.plan_version,
                "error": err,
            })

        return self._send_json({"error": f"Unknown endpoint: {path}"}, status=404)


class _ReusableThreadingHTTPServer(http.server.ThreadingHTTPServer):
    allow_reuse_address = True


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

    for port in candidates:
        try:
            httpd = _ReusableThreadingHTTPServer((host, port), handler)
            return httpd, port
        except (OSError, PermissionError):
            continue

    # Fallback: bind to port 0 (OS allocates any available ephemeral port)
    try:
        httpd = _ReusableThreadingHTTPServer((host, 0), handler)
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


if __name__ == "__main__":
    main()
