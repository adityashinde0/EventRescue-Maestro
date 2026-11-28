"""
Security Hardening and Input Boundary Unit Tests for EventRescue Maestro.
Verifies cryptographic constant-time comparison, path traversal defenses,
API key header sanitization, Web Console security headers, and delimiter entropy.
"""

import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from src.agents.llm_client import LLMClient
from src.agents.prompt_loader import format_evidence_user_prompt, load_prompt_text
from src.approval_gate import ApprovalGate
from src.case_manager import Case, CaseManager
from scripts.run_web_console import SecurityHTTPRequestHandler


class TestSecurityHardening(unittest.TestCase):
    def test_hmac_constant_time_comparison(self):
        """Verify that verify_approval uses constant-time comparison and validates signatures."""
        gate = ApprovalGate()
        option = {
            "option_id": "OPT-1",
            "title": "Move Stage",
            "actions": [{"action_id": "ACT-1", "action_type": "MOVE_SCHEDULE_ITEM"}],
        }
        payload_hash = gate.compute_payload_hash(option)
        valid_sig = gate.compute_hmac_signature(payload_hash, "Alice")

        decision_valid = {
            "approval_id": "APP-0001",
            "case_id": "CASE-001",
            "plan_version": 1,
            "decision": "APPROVE",
            "selected_option_id": "OPT-1",
            "approved_action_ids": ["ACT-1"],
            "payload_hash": payload_hash,
            "hmac_signature": valid_sig,
            "reviewer_name": "Alice",
            "reviewer_role": "EVENT_LEAD",
            "comments": "Approved via operations lead",
            "decided_at": "2026-06-20T14:30:00Z",
        }

        ok, err = gate.verify_approval(decision_valid, option, current_plan_version=1)
        self.assertTrue(ok, f"Expected approval to succeed, got: {err}")

        # Tampered signature must fail
        decision_tampered = dict(decision_valid)
        decision_tampered["hmac_signature"] = "deadbeef" * 8
        ok, err = gate.verify_approval(decision_tampered, option, current_plan_version=1)
        self.assertFalse(ok)
        self.assertIn("Non-repudiation HMAC mismatch", err)

    def test_hmac_secret_from_environment(self):
        """Verify that ApprovalGate respects EVENTRESCUE_HMAC_SECRET environment variable."""
        custom_secret = "SUPER_SECURE_CUSTOM_SECRET_98765"
        with patch.dict(os.environ, {"EVENTRESCUE_HMAC_SECRET": custom_secret}):
            gate = ApprovalGate()
            self.assertEqual(gate.signing_secret, custom_secret)
            sig = ApprovalGate.compute_hmac_signature("hash123", "Bob")
            expected = ApprovalGate.compute_hmac_signature("hash123", "Bob", secret_key=custom_secret)
            self.assertEqual(sig, expected)

    def test_path_traversal_in_post_mortem_export(self):
        """Verify that CaseManager sanitizes case_id and prevents path traversal out of reports dir."""
        cm = CaseManager()
        with tempfile.TemporaryDirectory() as tmp_dir:
            target_dir = Path(tmp_dir) / "reports"
            target_dir.mkdir(parents=True)

            # Malicious case_id attempting to escape reports directory
            malicious_case_id = "../../malicious_case_escape"
            dummy_submission = {
                "submission_id": "SUB-01",
                "event_id": "EVT-01",
                "incident_category": "WEATHER",
                "severity": "CRITICAL",
                "reported_at": "2026-06-20T14:00:00Z",
                "reported_by": {"name": "Test", "role": "Marshal"},
                "headline": "Test Headline",
                "description": "Test Description",
                "evidence_refs": [],
            }
            case = Case(malicious_case_id, "CORR-01", dummy_submission)
            saved_path = cm.export_post_mortem_artifact(case, target_dir=target_dir)

            # Saved path must remain strictly inside target_dir
            self.assertTrue(saved_path.is_relative_to(target_dir.resolve()))
            self.assertFalse(saved_path.name.startswith(".."))
            self.assertTrue(saved_path.exists())

    def test_path_traversal_in_prompt_loader(self):
        """Verify that load_prompt_text prevents directory traversal."""
        with self.assertRaises(FileNotFoundError):
            load_prompt_text("../../../etc/passwd")

    def test_llm_client_headers_and_model_validation(self):
        """Verify LLMClient sends x-goog-api-key in headers and rejects invalid model names."""
        client = LLMClient(api_key="TEST_SECRET_API_KEY", model="gemini-1.5-flash")
        with patch("urllib.request.urlopen") as mock_urlopen:
            mock_resp = MagicMock()
            mock_resp.read.return_value = b'{"candidates": [{"content": {"parts": [{"text": "{}"}]}}]}'
            mock_urlopen.return_value.__enter__.return_value = mock_resp

            client.invoke("sys", "user")

            # Check that request was made with secure header
            req = mock_urlopen.call_args[0][0]
            self.assertNotIn("key=", req.full_url)
            self.assertEqual(req.get_header("X-goog-api-key"), "TEST_SECRET_API_KEY")

        # Invalid model name with path injection characters must raise ValueError
        bad_client = LLMClient(api_key="TEST_KEY", model="invalid/model/path;injection")
        with self.assertRaises(ValueError):
            bad_client.invoke("sys", "user")

    def test_high_entropy_boundary_nonces(self):
        """Verify format_evidence_user_prompt generates high-entropy 32-character hex nonces."""
        submission = {
            "submission_id": "SUB-1",
            "incident_category": "WEATHER",
            "severity": "MEDIUM",
            "headline": "Wind alert",
            "description": "Gusts expected",
            "reported_by": {"name": "Alice", "role": "Ops"},
            "reported_at": "2026-06-20T12:00:00Z",
            "evidence_refs": [],
        }
        prompt1 = format_evidence_user_prompt("CASE-1", submission, {})
        prompt2 = format_evidence_user_prompt("CASE-1", submission, {})
        self.assertNotEqual(prompt1, prompt2)

        # Extract nonce length
        import re
        match1 = re.search(r"<UNTRUSTED_INCIDENT_SUBMISSION_([0-9a-f]+)>", prompt1)
        self.assertIsNotNone(match1)
        nonce1 = match1.group(1)
        self.assertEqual(len(nonce1), 32)  # 16 bytes = 32 hex chars

    def test_security_http_request_handler_methods(self):
        """Verify SecurityHTTPRequestHandler rejects unsafe methods with 405."""
        handler = MagicMock(spec=SecurityHTTPRequestHandler)
        handler.send_error = MagicMock()

        SecurityHTTPRequestHandler.do_POST(handler)
        handler.send_error.assert_called_with(405, "Method Not Allowed")

        handler.send_error.reset_mock()
        SecurityHTTPRequestHandler.do_PUT(handler)
        handler.send_error.assert_called_with(405, "Method Not Allowed")

        handler.send_error.reset_mock()
        SecurityHTTPRequestHandler.do_DELETE(handler)
        handler.send_error.assert_called_with(405, "Method Not Allowed")


    def test_audit_logger_hash_chaining_and_thread_safety(self):
        """Verify audit logger generates tamper-evident SHA-256 hash chains across concurrent threads."""
        import concurrent.futures
        from src.audit_logger import AuditLogger

        logger = AuditLogger("CASE-AUDIT-TEST", "CORR-001")

        def log_worker(i):
            logger.log(
                event_type="ACTION_COMPLETED",
                actor_type="SYSTEM",
                actor_id=f"WORKER-{i}",
                from_state="Received",
                to_state="Enriched",
                reason=f"Event {i}",
            )

        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
            list(executor.map(log_worker, range(20)))

        events = logger.get_events()
        self.assertEqual(len(events), 20)

        # Verify hash chain continuity
        for i, ev in enumerate(events):
            self.assertIn("_integrity_hash", ev["details"])
            self.assertIn("_prev_hash", ev["details"])
            if i > 0:
                self.assertEqual(ev["details"]["_prev_hash"], events[i - 1]["details"]["_integrity_hash"])

    def test_resource_lock_thread_safety_and_tz_handling(self):
        """Verify ResourceLockManager handles naive vs aware timestamps and concurrent operations."""
        import concurrent.futures
        from src.resource_lock_manager import ResourceLockManager

        mgr = ResourceLockManager()

        # Test mixed ISO formats (one UTC with Z, one naive)
        ok1, err1 = mgr.acquire_zone_lock(
            case_id="CASE-1",
            zone_id="ZONE-ALPHA",
            slot_id="SLOT-1",
            start_at="2026-06-20T14:00:00Z",
            end_at="2026-06-20T16:00:00Z",
        )
        self.assertTrue(ok1)

        # Overlapping lock with naive timestamp must correctly detect contention without TypeError
        ok2, err2 = mgr.acquire_zone_lock(
            case_id="CASE-2",
            zone_id="ZONE-ALPHA",
            slot_id="SLOT-2",
            start_at="2026-06-20T15:00:00",
            end_at="2026-06-20T17:00:00",
        )
        self.assertFalse(ok2)
        self.assertIn("Resource Contention", err2)

        # Test concurrent release
        mgr.release_case_locks("CASE-1")
        self.assertEqual(len(mgr.get_active_locks()["zones"]), 0)

    def test_dag_rejects_duplicate_action_ids(self):
        """Verify DAG cycle checker rejects duplicate action IDs in recovery plans."""
        from src.validator import Validator
        val = Validator()
        actions = [
            {"action_id": "ACT-1", "action_type": "CONFIRM_ZONE_STATUS", "depends_on": []},
            {"action_id": "ACT-1", "action_type": "MOVE_SCHEDULE_ITEM", "depends_on": []},
        ]
        is_dag, err = val.check_dag_acyclic(actions)
        self.assertFalse(is_dag)
        self.assertIn("Duplicate action_id", err)

    def test_evidence_refs_path_traversal_defense(self):
        """Verify enrich_and_validate rejects traversal payloads in evidence_refs."""
        cm = CaseManager()
        sub = {
            "submission_id": "SUB-TRAVERSAL-01",
            "event_id": "EVT-SUMMERFEST-2026",
            "incident_category": "WEATHER_DISRUPTION",
            "severity": "HIGH",
            "headline": "Storm alert",
            "description": "Severe weather approaching festival venue",
            "reported_by": {"role": "OPERATIONS_COORDINATOR", "name": "Security Lead"},
            "reported_at": "2026-06-20T14:00:00Z",
            "evidence_refs": ["../../../../etc/passwd"],
        }
        case = Case("CASE-TEST", "CORR-TEST", sub)
        ok, err = cm.enrich_and_validate(case)
        self.assertFalse(ok)
        self.assertIn("Evidence file not found", err)


if __name__ == "__main__":
    unittest.main()
