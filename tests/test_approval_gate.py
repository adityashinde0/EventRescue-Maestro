"""
Unit Tests for Approval Gate, Cryptographic Hash Lock, and Version Integrity
"""

import unittest

from src.approval_gate import ApprovalGate


class TestApprovalGate(unittest.TestCase):
    def setUp(self):
        self.gate = ApprovalGate()
        self.candidate_option = {
            "option_id": "OPT-1",
            "title": "Move Headliner Indoors to Pavilion Hall A",
            "rationale": "Severe rain threatens open amphitheater.",
            "tradeoffs": ["Slightly smaller standing room"],
            "assumptions": ["Hall A power is live"],
            "actions": [
                {
                    "action_id": "ACT-1",
                    "action_type": "CONFIRM_ZONE_STATUS",
                    "target_id": "ZONE-HALL-A",
                    "description": "Confirm Hall A readiness",
                    "proposed_payload": {"zone_id": "ZONE-HALL-A"},
                    "depends_on": [],
                    "evidence_refs": ["WEATHER-01"],
                    "risk_flags": ["CAPACITY_CHECK"],
                }
            ],
        }

    def test_valid_approval(self):
        payload_hash = self.gate.compute_payload_hash(self.candidate_option)
        decision = {
            "approval_id": "APP-2026-001",
            "case_id": "CASE-SUMMERFEST-001",
            "plan_version": 1,
            "selected_option_id": "OPT-1",
            "reviewer_role": "EVENT_LEAD",
            "reviewer_name": "Priya Sharma",
            "decision": "APPROVE",
            "approved_action_ids": ["ACT-1"],
            "payload_hash": payload_hash,
            "comments": "Approved after weather check.",
            "decided_at": "2026-11-21T14:15:00+05:30",
        }
        is_valid, err = self.gate.verify_approval(decision, self.candidate_option, current_plan_version=1)
        self.assertTrue(is_valid)
        self.assertIsNone(err)

    def test_stale_plan_version_rejected(self):
        payload_hash = self.gate.compute_payload_hash(self.candidate_option)
        decision = {
            "approval_id": "APP-2026-001",
            "case_id": "CASE-SUMMERFEST-001",
            "plan_version": 1,  # Version 1 approved
            "selected_option_id": "OPT-1",
            "reviewer_role": "EVENT_LEAD",
            "reviewer_name": "Priya Sharma",
            "decision": "APPROVE",
            "approved_action_ids": ["ACT-1"],
            "payload_hash": payload_hash,
            "comments": "Approved v1",
            "decided_at": "2026-11-21T14:15:00+05:30",
        }
        # But system has incremented to plan_version 2!
        is_valid, err = self.gate.verify_approval(decision, self.candidate_option, current_plan_version=2)
        self.assertFalse(is_valid)
        self.assertIn("Stale approval version", err)

    def test_payload_tampering_hash_mismatch_e09(self):
        # Human approves option with original title
        original_hash = self.gate.compute_payload_hash(self.candidate_option)
        decision = {
            "approval_id": "APP-2026-001",
            "case_id": "CASE-SUMMERFEST-001",
            "plan_version": 1,
            "selected_option_id": "OPT-1",
            "reviewer_role": "EVENT_LEAD",
            "reviewer_name": "Priya Sharma",
            "decision": "APPROVE",
            "approved_action_ids": ["ACT-1"],
            "payload_hash": original_hash,
            "comments": "Approved",
            "decided_at": "2026-11-21T14:15:00+05:30",
        }

        # Malicious or accidental modification to payload after approval
        tampered_option = dict(self.candidate_option)
        tampered_option["title"] = "Tampered Option Without Re-approval"

        is_valid, err = self.gate.verify_approval(decision, tampered_option, current_plan_version=1)
        self.assertFalse(is_valid)
        self.assertIn("Security hash mismatch", err)


if __name__ == "__main__":
    unittest.main()
