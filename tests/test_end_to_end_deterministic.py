"""
End-to-End Deterministic Integration Tests for EventRescue Maestro
Tests Scenarios E-01, E-11, and E-12
"""

import json
from pathlib import Path
import unittest

from src.approval_gate import ApprovalGate
from src.case_manager import CaseManager

ROOT_DIR = Path(__file__).resolve().parent.parent


class TestEndToEndDeterministic(unittest.TestCase):
    def setUp(self):
        self.manager = CaseManager()

    def test_e01_cascading_showcase_happy_path(self):
        # 1. Load Scenario E-01 submission
        with open(ROOT_DIR / "evaluations" / "scenarios.json", "r", encoding="utf-8") as f:
            scenarios = {s["scenario_id"]: s for s in json.load(f)}
        e01_spec = scenarios["E-01"]
        submission = e01_spec["input_submission"]

        # 2. Ingest
        ok, case, err = self.manager.ingest_incident(submission)
        self.assertTrue(ok)
        self.assertIsNotNone(case)
        self.assertEqual(case.state, "Received")

        # 3. Enrich & Validate
        ok, err = self.manager.enrich_and_validate(case)
        self.assertTrue(ok)
        self.assertEqual(case.state, "Validated")
        self.assertEqual(len(case.stale_evidence), 0)

        # 4. Propose recovery plan with DAG dependencies
        recovery_plan = {
            "case_id": case.case_id,
            "plan_version": 1,
            "options": [
                {
                    "option_id": "OPT-1",
                    "title": "Cascading Disruption Recovery: Indoor Move & Scanner Offline Switch",
                    "rationale": "Rainstorm threatens amphitheater. Pavilion Hall A can host 450 guests. East Gate switched to offline scanning.",
                    "tradeoffs": ["Indoor acoustics differ slightly from amphitheater"],
                    "assumptions": ["Pavilion Hall A is available"],
                    "actions": [
                        {
                            "action_id": "ACT-1",
                            "action_type": "CONFIRM_ZONE_STATUS",
                            "target_id": "ZONE-HALL-A",
                            "description": "Confirm Pavilion Hall A readiness and power",
                            "proposed_payload": {"zone_id": "ZONE-HALL-A"},
                            "depends_on": [],
                            "evidence_refs": ["WEATHER-01", "ACCESSIBILITY-AUDIT-01"],
                            "risk_flags": ["CAPACITY_CHECK"],
                        },
                        {
                            "action_id": "ACT-2",
                            "action_type": "MOVE_SCHEDULE_ITEM",
                            "target_id": "SLOT-04",
                            "description": "Relocate Headliner Concert to Pavilion Hall A",
                            "proposed_payload": {
                                "schedule_item_id": "SLOT-04",
                                "to_zone_id": "ZONE-HALL-A",
                                "audience_estimate": 450,
                            },
                            "depends_on": ["ACT-1"],
                            "evidence_refs": ["WEATHER-01", "ACCESSIBILITY-AUDIT-01"],
                            "risk_flags": ["CAPACITY_CHECK", "ACCESSIBILITY_REVIEW"],
                        },
                        {
                            "action_id": "ACT-3",
                            "action_type": "RELOCATE_VENDOR",
                            "target_id": "VEND-FOOD-01",
                            "description": "Move flooded food truck to Hall B covered annex",
                            "proposed_payload": {
                                "vendor_id": "VEND-FOOD-01",
                                "to_zone_id": "ZONE-HALL-B",
                            },
                            "depends_on": ["ACT-1"],
                            "evidence_refs": ["VENDOR-MSG-01"],
                            "risk_flags": ["POWER_REQUIREMENT_CHECK"],
                        },
                        {
                            "action_id": "ACT-4",
                            "action_type": "SWITCH_CHECKIN_MODE",
                            "target_id": "ZONE-CONCOURSE-EAST",
                            "description": "Switch East Gate scanners to offline cached QR mode",
                            "proposed_payload": {
                                "zone_id": "ZONE-CONCOURSE-EAST",
                                "mode": "OFFLINE_CACHED_QR",
                            },
                            "depends_on": [],
                            "evidence_refs": ["CHECKIN-ALERT-01"],
                            "risk_flags": ["HIGH_CONSEQUENCE"],
                        },
                        {
                            "action_id": "ACT-5",
                            "action_type": "PUBLISH_ATTENDEE_UPDATE",
                            "target_id": "EVT-SUMMERFEST-2026",
                            "description": "Dispatch SMS and digital signage notice to attendees",
                            "proposed_payload": {
                                "template_id": "TMPL-MOVE",
                                "message": "Weather notice: The Neon Strings concert moved indoors to Pavilion Hall A.",
                            },
                            "depends_on": ["ACT-2", "ACT-3"],
                            "evidence_refs": ["POLICY-COMMS-01"],
                            "risk_flags": ["EXTERNAL_NOTIFICATION", "HIGH_CONSEQUENCE"],
                        },
                    ],
                }
            ],
            "recommended_option_id": "OPT-1",
            "requires_human_review": True,
            "reason_for_review": "Alters concert venue, food vendor pitch, and broadcasts public update.",
        }

        # 5. Feasibility check
        passed, violations = self.manager.check_plan_feasibility(case, recovery_plan)
        self.assertTrue(passed)
        self.assertEqual(len(violations), 0)
        self.assertEqual(case.state, "PlanReady")

        # 6. Human Approval (Event Lead)
        selected_option = recovery_plan["options"][0]
        payload_hash = ApprovalGate.compute_payload_hash(selected_option)
        decision = {
            "approval_id": "APP-2026-SHOWCASE-01",
            "case_id": case.case_id,
            "plan_version": 1,
            "selected_option_id": "OPT-1",
            "reviewer_role": "EVENT_LEAD",
            "reviewer_name": "Priya Sharma (Synthetic)",
            "decision": "APPROVE",
            "approved_action_ids": ["ACT-1", "ACT-2", "ACT-3", "ACT-4", "ACT-5"],
            "payload_hash": payload_hash,
            "comments": "Approved full cascading recovery package.",
            "decided_at": "2026-11-21T14:10:00+05:30",
        }
        ok, err = self.manager.authorize_and_approve(case, decision)
        self.assertTrue(ok)
        self.assertEqual(case.state, "Approved")

        # 7. Execute Approved Plan
        all_success, results = self.manager.execute_plan(case)
        self.assertTrue(all_success)
        self.assertEqual(len(results), 5)
        self.assertEqual(case.state, "Resolved")

        for r in results:
            self.assertEqual(r["status"], "SUCCESS")

        # 8. Incident Summary & Audit Trail
        summary = self.manager.generate_incident_summary(case)
        self.assertEqual(summary["final_state"], "Resolved")
        self.assertEqual(len(summary["completed_actions"]), 5)
        self.assertEqual(len(summary["failed_actions"]), 0)
        self.assertGreater(summary["total_audit_events"], 8)

    def test_e11_submission_deduplication(self):
        submission = {
            "submission_id": "SUB-DEDUP-TEST-99",
            "event_id": "EVT-SUMMERFEST-2026",
            "incident_category": "WEATHER_DISRUPTION",
            "severity": "LOW",
            "headline": "Testing Duplicate Submission Handling",
            "description": "First delivery of incident report.",
            "reported_by": {"role": "OPERATIONS_COORDINATOR", "name": "Devin"},
            "reported_at": "2026-11-21T14:00:00+05:30",
            "evidence_refs": ["WEATHER-01"],
        }
        ok1, case1, _ = self.manager.ingest_incident(submission)
        self.assertTrue(ok1)

        # Second delivery of same submission_id
        ok2, case2, msg2 = self.manager.ingest_incident(submission)
        self.assertTrue(ok2)
        self.assertEqual(case1.case_id, case2.case_id)
        self.assertIn("Duplicate submission detected", msg2)

    def test_e12_checkin_outage_fallback(self):
        submission = {
            "submission_id": "SUB-2026-012",
            "event_id": "EVT-SUMMERFEST-2026",
            "incident_category": "TECHNICAL_OUTAGE",
            "severity": "HIGH",
            "headline": "East Gate scanner failure triggers offline cached mode",
            "description": "East Gate concourse Wi-Fi failure triggers offline barcode scan fallback.",
            "reported_by": {
                "role": "SYSTEM_MONITOR",
                "name": "Devin Torres (Synthetic)"
            },
            "reported_at": "2026-11-21T14:35:00+05:30",
            "evidence_refs": ["CHECKIN-ALERT-01"]
        }
        ok, case, _ = self.manager.ingest_incident(submission)
        self.assertTrue(ok)
        self.assertIsNotNone(case)

        # Enrich and Validate
        val_ok, val_err = self.manager.enrich_and_validate(case)
        self.assertTrue(val_ok)
        self.assertEqual(case.state, "Validated")

        # Plan with SWITCH_CHECKIN_MODE
        recovery_plan = {
            "case_id": case.case_id,
            "plan_version": 1,
            "options": [
                {
                    "option_id": "OPT-1",
                    "title": "East Gate Offline Cached QR Scanning Fallback",
                    "rationale": "Switch East Gate scanners to offline cached QR mode to avoid network packet drop bottleneck.",
                    "tradeoffs": ["Eliminates mesh network reliance", "Requires batch sync post-event"],
                    "assumptions": ["Handheld scanners have local flash cache available"],
                    "actions": [
                        {
                            "action_id": "ACT-12-1",
                            "action_type": "SWITCH_CHECKIN_MODE",
                            "target_id": "ZONE-CONCOURSE-EAST",
                            "description": "Switch East Gate scanners to offline cached QR mode",
                            "proposed_payload": {
                                "zone_id": "ZONE-CONCOURSE-EAST",
                                "mode": "OFFLINE_CACHED_QR",
                            },
                            "depends_on": [],
                            "evidence_refs": ["CHECKIN-ALERT-01"],
                            "risk_flags": ["HIGH_CONSEQUENCE"],
                        }
                    ],
                }
            ],
            "recommended_option_id": "OPT-1",
            "requires_human_review": True,
            "reason_for_review": "Switches gate scanner authentication mode.",
        }

        # Check feasibility
        passed, violations = self.manager.check_plan_feasibility(case, recovery_plan)
        self.assertTrue(passed)
        self.assertEqual(len(violations), 0)
        self.assertEqual(case.state, "PlanReady")

        # Approval
        selected_option = recovery_plan["options"][0]
        payload_hash = ApprovalGate.compute_payload_hash(selected_option)
        decision = {
            "approval_id": "APP-2026-E12-01",
            "case_id": case.case_id,
            "plan_version": 1,
            "selected_option_id": "OPT-1",
            "reviewer_role": "EVENT_LEAD",
            "reviewer_name": "Marcus Vance (Synthetic)",
            "decision": "APPROVE",
            "approved_action_ids": ["ACT-12-1"],
            "payload_hash": payload_hash,
            "comments": "Approved offline QR scanner switch for East Gate.",
            "decided_at": "2026-11-21T14:38:00+05:30",
        }
        auth_ok, auth_err = self.manager.authorize_and_approve(case, decision)
        self.assertTrue(auth_ok)
        self.assertEqual(case.state, "Approved")

        # Execute
        all_success, results = self.manager.execute_plan(case)
        self.assertTrue(all_success)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["action_type"], "SWITCH_CHECKIN_MODE")
        self.assertEqual(results[0]["status"], "SUCCESS")
        self.assertEqual(case.state, "Resolved")


if __name__ == "__main__":
    unittest.main()
