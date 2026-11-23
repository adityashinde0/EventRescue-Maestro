"""
Unit Tests for Resource Lock and Concurrency Manager
"""

import unittest

from src.resource_lock_manager import ResourceLockManager


class TestResourceLockManager(unittest.TestCase):
    def setUp(self):
        self.lock_mgr = ResourceLockManager()

    def test_acquire_and_release_zone_lock(self):
        ok, err = self.lock_mgr.acquire_zone_lock(
            case_id="CASE-001",
            zone_id="ZONE-HALL-A",
            slot_id="SLOT-04",
            start_at="2026-11-21T15:00:00+05:30",
            end_at="2026-11-21T17:30:00+05:30",
        )
        self.assertTrue(ok)
        self.assertIsNone(err)

        # Release
        self.lock_mgr.release_case_locks("CASE-001")
        self.assertEqual(len(self.lock_mgr.get_active_locks()["zones"]), 0)

    def test_conflicting_zone_reservation_blocked(self):
        # Case 1 locks Hall A
        ok1, _ = self.lock_mgr.acquire_zone_lock(
            case_id="CASE-001",
            zone_id="ZONE-HALL-A",
            slot_id="SLOT-04",
            start_at="2026-11-21T15:00:00+05:30",
            end_at="2026-11-21T17:30:00+05:30",
        )
        self.assertTrue(ok1)

        # Case 2 attempts to lock Hall A during overlapping window
        ok2, err2 = self.lock_mgr.acquire_zone_lock(
            case_id="CASE-002",
            zone_id="ZONE-HALL-A",
            slot_id="SLOT-09",
            start_at="2026-11-21T16:00:00+05:30",
            end_at="2026-11-21T18:00:00+05:30",
        )
        self.assertFalse(ok2)
        self.assertIn("Resource Contention", err2)
        self.assertIn("already reserved by Case 'CASE-001'", err2)

    def test_case_manager_resource_lock_integration(self):
        from src.approval_gate import ApprovalGate
        from src.case_manager import CaseManager
        cm = CaseManager()

        sub1 = {
            "submission_id": "SUB-TEST-LOCK-01",
            "event_id": "EVT-SUMMERFEST-2026",
            "incident_category": "WEATHER_DISRUPTION",
            "severity": "HIGH",
            "headline": "Incident 1 - amphitheater rain",
            "description": "Amphitheater rain requires hall A relocation",
            "reported_by": {"role": "OPERATIONS_COORDINATOR", "name": "Lead 1"},
            "reported_at": "2026-11-21T14:00:00+05:30",
            "evidence_refs": ["WEATHER-01"],
        }
        ok1, case1, _ = cm.ingest_incident(sub1)
        cm.enrich_and_validate(case1)
        cm.run_evidence_summarizer(case1)
        cm.run_recovery_planner(case1)

        opt1 = case1.active_plan["options"][0]
        hash1 = ApprovalGate.compute_payload_hash(opt1)
        dec1 = {
            "approval_id": f"APP-{case1.case_id[-6:]}",
            "case_id": case1.case_id,
            "plan_version": 1,
            "selected_option_id": opt1["option_id"],
            "reviewer_role": "EVENT_LEAD",
            "reviewer_name": "Priya Sharma",
            "decision": "APPROVE",
            "approved_action_ids": [a["action_id"] for a in opt1["actions"]],
            "payload_hash": hash1,
            "comments": "Approved 1",
            "decided_at": "2026-11-21T14:15:00+05:30",
        }
        ok_app1, err_app1 = cm.authorize_and_approve(case1, dec1)
        self.assertTrue(ok_app1)
        self.assertIsNone(err_app1)

        # Case 2 attempts to approve same zone while Case 1 is active
        sub2 = {
            "submission_id": "SUB-TEST-LOCK-02",
            "event_id": "EVT-SUMMERFEST-2026",
            "incident_category": "WEATHER_DISRUPTION",
            "severity": "HIGH",
            "headline": "Incident 2 - second rain alert",
            "description": "Another act attempting to claim Hall A",
            "reported_by": {"role": "OPERATIONS_COORDINATOR", "name": "Lead 2"},
            "reported_at": "2026-11-21T14:05:00+05:30",
            "evidence_refs": ["WEATHER-01"],
        }
        ok2, case2, _ = cm.ingest_incident(sub2)
        cm.enrich_and_validate(case2)
        cm.run_evidence_summarizer(case2)
        cm.run_recovery_planner(case2)

        opt2 = case2.active_plan["options"][0]
        hash2 = ApprovalGate.compute_payload_hash(opt2)
        dec2 = {
            "approval_id": f"APP-{case2.case_id[-6:]}",
            "case_id": case2.case_id,
            "plan_version": 1,
            "selected_option_id": opt2["option_id"],
            "reviewer_role": "EVENT_LEAD",
            "reviewer_name": "Marcus Vance",
            "decision": "APPROVE",
            "approved_action_ids": [a["action_id"] for a in opt2["actions"]],
            "payload_hash": hash2,
            "comments": "Approved 2",
            "decided_at": "2026-11-21T14:16:00+05:30",
        }
        ok_app2, err_app2 = cm.authorize_and_approve(case2, dec2)
        self.assertFalse(ok_app2)
        self.assertIn("Resource Contention", err_app2)

        # Execute Case 1 to resolution -> locks released
        cm.execute_plan(case1)
        self.assertEqual(case1.state, "Resolved")
        self.assertEqual(len(cm.lock_manager.get_active_locks()["zones"]), 0)

        # Now Case 2 can be approved
        ok_app2_retry, _ = cm.authorize_and_approve(case2, dec2)
        self.assertTrue(ok_app2_retry)

    def test_case_manager_fsm_transition_guard(self):
        from src.case_manager import CaseManager
        cm = CaseManager()
        sub = {
            "submission_id": "SUB-TEST-FSM-01",
            "event_id": "EVT-SUMMERFEST-2026",
            "incident_category": "WEATHER_DISRUPTION",
            "severity": "HIGH",
            "headline": "FSM Guard Test",
            "description": "Test FSM transitions",
            "reported_by": {"role": "OPERATIONS_COORDINATOR", "name": "Lead"},
            "reported_at": "2026-11-21T14:00:00+05:30",
            "evidence_refs": ["WEATHER-01"],
        }
        ok, case, _ = cm.ingest_incident(sub)
        cm.enrich_and_validate(case)
        cm.run_evidence_summarizer(case)
        cm.run_recovery_planner(case)

        # Force state to Escalated
        case.state = "Escalated"
        dec = {
            "approval_id": "APP-TEST",
            "case_id": case.case_id,
            "plan_version": 1,
            "selected_option_id": "OPT-1",
            "reviewer_role": "EVENT_LEAD",
            "reviewer_name": "Priya",
            "decision": "APPROVE",
            "approved_action_ids": ["ACT-1"],
            "payload_hash": "dummy",
            "comments": "Late approve",
            "decided_at": "2026-11-21T14:30:00+05:30",
        }
        ok_app, err_app = cm.authorize_and_approve(case, dec)
        self.assertFalse(ok_app)
        self.assertIn("Invalid state transition", err_app)

    def test_case_manager_dag_closure_guard(self):
        from src.approval_gate import ApprovalGate
        from src.case_manager import CaseManager
        cm = CaseManager()
        sub = {
            "submission_id": "SUB-TEST-DAG-01",
            "event_id": "EVT-SUMMERFEST-2026",
            "incident_category": "WEATHER_DISRUPTION",
            "severity": "HIGH",
            "headline": "DAG Closure Test",
            "description": "Test partial approval missing dependencies",
            "reported_by": {"role": "OPERATIONS_COORDINATOR", "name": "Lead"},
            "reported_at": "2026-11-21T14:00:00+05:30",
            "evidence_refs": ["WEATHER-01"],
        }
        ok, case, _ = cm.ingest_incident(sub)
        cm.enrich_and_validate(case)
        cm.run_evidence_summarizer(case)
        cm.run_recovery_planner(case)

        opt = case.active_plan["options"][0]
        hash_val = ApprovalGate.compute_payload_hash(opt)
        # Only approve ACT-2 which depends on ACT-1 (ACT-1 left unapproved)
        dec = {
            "approval_id": f"APP-{case.case_id[-6:]}",
            "case_id": case.case_id,
            "plan_version": 1,
            "selected_option_id": opt["option_id"],
            "reviewer_role": "EVENT_LEAD",
            "reviewer_name": "Priya",
            "decision": "APPROVE",
            "approved_action_ids": ["ACT-2"],
            "payload_hash": hash_val,
            "comments": "Partial",
            "decided_at": "2026-11-21T14:15:00+05:30",
        }
        ok_app, _ = cm.authorize_and_approve(case, dec)
        self.assertTrue(ok_app)

        with self.assertRaises(ValueError) as ctx:
            cm.execute_plan(case)
        self.assertIn("DAG dependency closure violation", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
