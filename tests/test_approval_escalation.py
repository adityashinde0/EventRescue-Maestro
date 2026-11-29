"""
Unit and Integration Tests for Human Approval, Escalation Briefing, and Reporting
"""

import json
from pathlib import Path
import tempfile
import unittest

from src.case_manager import CaseManager
from src.escalation import EscalationManager, EscalationReason

ROOT_DIR = Path(__file__).resolve().parent.parent


class TestApprovalEscalation(unittest.TestCase):
    def setUp(self):
        self.manager = CaseManager()
        with open(ROOT_DIR / "evaluations" / "scenarios.json", "r", encoding="utf-8") as f:
            scenarios = {s["scenario_id"]: s for s in json.load(f)}
        self.submission = scenarios["E-01"]["input_submission"]

    def _setup_active_case(self):
        ok, case, _ = self.manager.ingest_incident(self.submission)
        self.manager.enrich_and_validate(case)
        self.manager.run_evidence_summarizer(case)
        self.manager.run_recovery_planner(case)
        return case

    def test_render_review_screen(self):
        case = self._setup_active_case()
        md = self.manager.render_review_screen(case)
        self.assertIn("Recovery Plan Review", md)
        self.assertIn("Evidence Synthesis", md)
        self.assertIn("Proposed Recovery Options", md)
        self.assertIn("Human Decision Controls", md)
        self.assertIn("APPROVE", md)

    def test_escalation_manager_create_brief(self):
        brief = EscalationManager.create_brief(
            case_id="CASE-TEST-001",
            correlation_id="CORR-TEST-001",
            reason=EscalationReason.APPROVAL_TIMEOUT,
            severity="HIGH",
            failed_step="HUMAN_APPROVAL_GATE",
            details={"wait_time": "900s"},
        )
        self.assertEqual(brief["reason"], "APPROVAL_TIMEOUT")
        self.assertGreater(len(brief["recommended_human_actions"]), 0)
        md = EscalationManager.render_markdown(brief)
        self.assertIn("OPERATIONAL ESCALATION BRIEF", md)
        self.assertIn("Required Human Operator Actions", md)

    def test_handle_approval_timeout(self):
        case = self._setup_active_case()
        brief = self.manager.handle_approval_timeout(case, timeout_seconds=900)
        self.assertEqual(case.state, "Escalated")
        self.assertIsNotNone(case.escalation_brief)
        self.assertEqual(brief["reason"], EscalationReason.APPROVAL_TIMEOUT)

    def test_edit_and_resubmit_plan(self):
        case = self._setup_active_case()
        self.assertEqual(case.plan_version, 1)

        # Clone and edit plan
        edited_plan = json.loads(json.dumps(case.active_plan))
        edited_plan["options"][0]["title"] = "Updated Plan with Special Sound Permit"

        ok, err = self.manager.edit_and_resubmit_plan(case, edited_plan)
        self.assertTrue(ok)
        self.assertIsNone(err)
        self.assertEqual(case.plan_version, 2)
        self.assertIsNone(case.approval_decision)
        self.assertEqual(case.state, "PlanReady")

    def test_export_post_mortem_report(self):
        case = self._setup_active_case()
        # Approve and execute
        opt = case.active_plan["options"][0]
        from src.approval_gate import ApprovalGate
        hash_val = ApprovalGate.compute_payload_hash(opt)
        decision = {
            "approval_id": f"APP-{case.case_id[-8:]}",
            "case_id": case.case_id,
            "plan_version": 1,
            "selected_option_id": opt["option_id"],
            "reviewer_role": "EVENT_LEAD",
            "reviewer_name": "Priya Sharma",
            "decision": "APPROVE",
            "approved_action_ids": [a["action_id"] for a in opt["actions"]],
            "payload_hash": hash_val,
            "comments": "Approved",
            "decided_at": "2026-11-21T14:15:00+05:30",
        }
        self.manager.authorize_and_approve(case, decision)
        self.manager.execute_plan(case)

        with tempfile.TemporaryDirectory() as tmp_dir:
            report_file = self.manager.export_post_mortem_artifact(case, target_dir=Path(tmp_dir))
            self.assertTrue(report_file.exists())
            self.assertTrue(report_file.resolve().is_relative_to(Path(tmp_dir).resolve()))
            content = report_file.read_text(encoding="utf-8")
            self.assertIn("Incident Recovery Post-Mortem", content)
            self.assertIn("Action Execution Audit Matrix", content)
            self.assertIn("Timeline of Audit Events", content)

    def test_hmac_non_repudiation_verification(self):
        from src.approval_gate import ApprovalGate
        gate = ApprovalGate()
        case = self._setup_active_case()
        opt = case.active_plan["options"][0]
        hash_val = ApprovalGate.compute_payload_hash(opt)
        valid_sig = ApprovalGate.compute_hmac_signature(hash_val, "Priya Sharma")

        decision = {
            "approval_id": f"APP-{case.case_id[-8:]}",
            "case_id": case.case_id,
            "plan_version": 1,
            "selected_option_id": opt["option_id"],
            "reviewer_role": "EVENT_LEAD",
            "reviewer_name": "Priya Sharma",
            "decision": "APPROVE",
            "approved_action_ids": [a["action_id"] for a in opt["actions"]],
            "payload_hash": hash_val,
            "hmac_signature": valid_sig,
            "comments": "Signed with HMAC non-repudiation key",
            "decided_at": "2026-11-21T14:15:00+05:30",
        }
        ok, err = gate.verify_approval(decision, opt, 1)
        self.assertTrue(ok)
        self.assertIsNone(err)

        # Tampered signature should fail
        tampered_dec = dict(decision)
        tampered_dec["hmac_signature"] = "a" * 64
        ok_bad, err_bad = gate.verify_approval(tampered_dec, opt, 1)
        self.assertFalse(ok_bad)
        self.assertIn("Non-repudiation HMAC mismatch", err_bad)


if __name__ == "__main__":
    unittest.main()
