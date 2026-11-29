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

    def test_case_manager_non_overlapping_schedule_slots_do_not_collide(self):
        """SLOT-01 (10:00-11:00) and SLOT-04 (15:00-17:30) in ZONE-HALL-A must NOT collide."""
        from src.approval_gate import ApprovalGate
        from src.case_manager import CaseManager

        cm = CaseManager()

        def build_and_plan(sub_id, slot_id, audience, use_new_zone_key=False):
            sub = {
                "submission_id": sub_id,
                "event_id": "EVT-SUMMERFEST-2026",
                "incident_category": "WEATHER_DISRUPTION",
                "severity": "HIGH",
                "headline": f"Move {slot_id} to Hall A",
                "description": f"Relocate {slot_id} into Pavilion Hall A",
                "reported_by": {"role": "OPERATIONS_COORDINATOR", "name": "Lead"},
                "reported_at": "2026-11-21T14:00:00+05:30",
                "evidence_refs": ["WEATHER-01"],
            }
            ok, case, err = cm.ingest_incident(sub)
            self.assertTrue(ok, err)
            ok, err = cm.enrich_and_validate(case)
            self.assertTrue(ok, err)
            zone_key = "new_zone_id" if use_new_zone_key else "to_zone_id"
            plan = {
                "case_id": case.case_id,
                "plan_version": 1,
                "options": [
                    {
                        "option_id": "OPT-1",
                        "title": f"Move {slot_id} to Hall A",
                        "rationale": "Indoor stage relocation avoids storm risk.",
                        "tradeoffs": ["Indoor acoustics"],
                        "assumptions": ["Hall A ready"],
                        "actions": [
                            {
                                "action_id": "ACT-1",
                                "action_type": "MOVE_SCHEDULE_ITEM",
                                "target_id": slot_id,
                                "description": f"Relocate {slot_id} to Hall A",
                                "proposed_payload": {
                                    zone_key: "ZONE-HALL-A",
                                    "audience_estimate": audience,
                                },
                                "depends_on": [],
                                "evidence_refs": ["WEATHER-01"],
                                "risk_flags": ["CAPACITY_CHECK"],
                            }
                        ],
                    }
                ],
                "recommended_option_id": "OPT-1",
                "requires_human_review": True,
                "reason_for_review": "Schedule relocation requires lead approval.",
            }
            passed, violations = cm.check_plan_feasibility(case, plan)
            self.assertTrue(passed, violations)
            opt = case.active_plan["options"][0]
            dec = {
                "approval_id": f"APP-{case.case_id[-6:]}",
                "case_id": case.case_id,
                "plan_version": 1,
                "selected_option_id": "OPT-1",
                "reviewer_role": "EVENT_LEAD",
                "reviewer_name": "Priya Sharma",
                "decision": "APPROVE",
                "approved_action_ids": ["ACT-1"],
                "payload_hash": ApprovalGate.compute_payload_hash(opt),
                "comments": "Approved",
                "decided_at": "2026-11-21T14:15:00+05:30",
            }
            return case, dec

        # Case 1 locks SLOT-01 (10:00-11:00) in ZONE-HALL-A
        case1, dec1 = build_and_plan("SUB-NONOVERLAP-01", "SLOT-01", 320, use_new_zone_key=False)
        ok1, err1 = cm.authorize_and_approve(case1, dec1)
        self.assertTrue(ok1, err1)

        # Case 2 locks SLOT-04 (15:00-17:30) in ZONE-HALL-A using new_zone_id + target_id
        case2, dec2 = build_and_plan("SUB-NONOVERLAP-04", "SLOT-04", 450, use_new_zone_key=True)
        ok2, err2 = cm.authorize_and_approve(case2, dec2)
        self.assertTrue(ok2, f"Non-overlapping slots should not collide, got: {err2}")

        locks = cm.lock_manager.get_active_locks()["zones"]["ZONE-HALL-A"]
        self.assertEqual(len(locks), 2)
        self.assertEqual({l["slot_id"] for l in locks}, {"SLOT-01", "SLOT-04"})

    def test_case_manager_overlapping_morning_slots_collide(self):
        """Two distinct slots overlapping at 10:00-11:00 vs 10:30-11:30 must collide even outside 15:00-17:30."""
        from src.approval_gate import ApprovalGate
        from src.case_manager import CaseManager

        cm = CaseManager()

        def approve_morning_slot(sub_id, slot_id, start_at, end_at):
            sub = {
                "submission_id": sub_id,
                "event_id": "EVT-SUMMERFEST-2026",
                "incident_category": "WEATHER_DISRUPTION",
                "severity": "HIGH",
                "headline": f"Morning slot {slot_id}",
                "description": "Relocate morning performance to Hall A",
                "reported_by": {"role": "OPERATIONS_COORDINATOR", "name": "Lead"},
                "reported_at": "2026-11-21T09:30:00+05:30",
                "evidence_refs": ["WEATHER-01"],
            }
            _, case, _ = cm.ingest_incident(sub)
            cm.enrich_and_validate(case)
            case.event_context["schedule"][slot_id] = {
                "schedule_item_id": slot_id,
                "title": f"Morning {slot_id}",
                "zone_id": "ZONE-AMPHI-01",
                "start_at": start_at,
                "end_at": end_at,
                "audience_estimate": 150,
            }
            plan = {
                "case_id": case.case_id,
                "plan_version": 1,
                "options": [
                    {
                        "option_id": "OPT-1",
                        "title": f"Move {slot_id}",
                        "rationale": "Indoor morning move.",
                        "tradeoffs": ["None"],
                        "assumptions": ["Hall A open"],
                        "actions": [
                            {
                                "action_id": "ACT-1",
                                "action_type": "MOVE_SCHEDULE_ITEM",
                                "target_id": slot_id,
                                "description": f"Move {slot_id} indoors",
                                "proposed_payload": {
                                    "schedule_item_id": slot_id,
                                    "to_zone_id": "ZONE-HALL-A",
                                    "audience_estimate": 150,
                                },
                                "depends_on": [],
                                "evidence_refs": ["WEATHER-01"],
                                "risk_flags": ["CAPACITY_CHECK"],
                            }
                        ],
                    }
                ],
                "recommended_option_id": "OPT-1",
                "requires_human_review": True,
                "reason_for_review": "Morning relocation check.",
            }
            cm.check_plan_feasibility(case, plan)
            opt = case.active_plan["options"][0]
            dec = {
                "approval_id": f"APP-{case.case_id[-6:]}",
                "case_id": case.case_id,
                "plan_version": 1,
                "selected_option_id": "OPT-1",
                "reviewer_role": "EVENT_LEAD",
                "reviewer_name": "Priya Sharma",
                "decision": "APPROVE",
                "approved_action_ids": ["ACT-1"],
                "payload_hash": ApprovalGate.compute_payload_hash(opt),
                "comments": "Approve morning slot",
                "decided_at": "2026-11-21T09:45:00+05:30",
            }
            return cm.authorize_and_approve(case, dec)

        ok1, err1 = approve_morning_slot("SUB-AM-1", "SLOT-AM-1", "2026-11-21T10:00:00+05:30", "2026-11-21T11:00:00+05:30")
        self.assertTrue(ok1, err1)
        ok2, err2 = approve_morning_slot("SUB-AM-2", "SLOT-AM-2", "2026-11-21T10:30:00+05:30", "2026-11-21T11:30:00+05:30")
        self.assertFalse(ok2)
        self.assertIn("Resource Contention", err2)

    def test_edit_and_resubmit_failed_feasibility_and_governance_branches(self):
        """Verify failed edit does not falsely log PlanReady, releases prior locks, and supports REJECT/REQUEST_INFORMATION/PartiallyResolved."""
        from src.approval_gate import ApprovalGate
        from src.case_manager import CaseManager

        cm = CaseManager()
        sub = {
            "submission_id": "SUB-GOV-01",
            "event_id": "EVT-SUMMERFEST-2026",
            "incident_category": "WEATHER_DISRUPTION",
            "severity": "HIGH",
            "headline": "Governance test",
            "description": "Verify edit feasibility failure, lock release, and review branches",
            "reported_by": {"role": "OPERATIONS_COORDINATOR", "name": "Lead"},
            "reported_at": "2026-11-21T14:00:00+05:30",
            "evidence_refs": ["WEATHER-01"],
        }
        _, case, _ = cm.ingest_incident(sub)
        cm.enrich_and_validate(case)
        cm.run_evidence_summarizer(case)
        cm.run_recovery_planner(case)

        opt = case.active_plan["options"][0]
        dec = {
            "approval_id": f"APP-{case.case_id[-6:]}",
            "case_id": case.case_id,
            "plan_version": 1,
            "selected_option_id": opt["option_id"],
            "reviewer_role": "EVENT_LEAD",
            "reviewer_name": "Priya",
            "decision": "APPROVE",
            "approved_action_ids": [a["action_id"] for a in opt["actions"]],
            "payload_hash": ApprovalGate.compute_payload_hash(opt),
            "comments": "Approved v1",
            "decided_at": "2026-11-21T14:15:00+05:30",
        }
        ok_app, _ = cm.authorize_and_approve(case, dec)
        self.assertTrue(ok_app)
        self.assertIn("ZONE-HALL-A", cm.lock_manager.get_active_locks()["zones"])

        # Edit to an infeasible plan (capacity violation in ZONE-HALL-B)
        import copy
        bad_plan = copy.deepcopy(case.active_plan)
        for act in bad_plan["options"][0]["actions"]:
            if act["action_type"] == "MOVE_SCHEDULE_ITEM":
                act["proposed_payload"]["to_zone_id"] = "ZONE-HALL-B"
                act["proposed_payload"]["audience_estimate"] = 450

        events_before = len(case.audit_logger.get_events())
        ok_edit, err_edit = cm.edit_and_resubmit_plan(case, bad_plan)
        self.assertFalse(ok_edit)
        self.assertIn("failed feasibility", err_edit)
        self.assertEqual(case.state, "Analyzed")
        # Locks held from v1 approval must have been released
        self.assertEqual(len(cm.lock_manager.get_active_locks()["zones"]), 0)
        # New audit events must NOT contain to_state="PlanReady"
        new_events = case.audit_logger.get_events()[events_before:]
        self.assertFalse(any(e["to_state"] == "PlanReady" for e in new_events))

        # REQUEST_INFORMATION & REJECT branches
        ok_req, _ = cm.request_information(case, reviewer_name="Priya Sharma")
        self.assertTrue(ok_req)
        self.assertEqual(case.state, "NeedsInformation")
        ok_rej, _ = cm.reject_case(case, reviewer_name="Priya Sharma")
        self.assertTrue(ok_rej)
        self.assertEqual(case.state, "Rejected")

    def test_partially_resolved_logs_audit_event(self):
        from src.approval_gate import ApprovalGate
        from src.case_manager import CaseManager

        cm = CaseManager()
        sub = {
            "submission_id": "SUB-PARTIAL-01",
            "event_id": "EVT-SUMMERFEST-2026",
            "incident_category": "TECHNICAL_OUTAGE",
            "severity": "MEDIUM",
            "headline": "Partial resolution audit test",
            "description": "Simulate cyclic/unsatisfied dependency producing PartiallyResolved",
            "reported_by": {"role": "SYSTEM_MONITOR", "name": "Monitor"},
            "reported_at": "2026-11-21T14:00:00+05:30",
            "evidence_refs": ["CHECKIN-ALERT-01"],
        }
        _, case, _ = cm.ingest_incident(sub)
        cm.enrich_and_validate(case)
        plan = {
            "case_id": case.case_id,
            "plan_version": 1,
            "options": [
                {
                    "option_id": "OPT-1",
                    "title": "Single offline checkin switch",
                    "rationale": "Switch checkin mode",
                    "tradeoffs": ["Manual sync later"],
                    "assumptions": ["Cache present"],
                    "actions": [
                        {
                            "action_id": "ACT-1",
                            "action_type": "SWITCH_CHECKIN_MODE",
                            "target_id": "ZONE-CONCOURSE-EAST",
                            "description": "Switch mode",
                            "proposed_payload": {"zone_id": "ZONE-CONCOURSE-EAST", "mode": "OFFLINE_CACHED_QR"},
                            "depends_on": [],
                            "evidence_refs": ["CHECKIN-ALERT-01"],
                            "risk_flags": ["HIGH_CONSEQUENCE"],
                        }
                    ],
                }
            ],
            "recommended_option_id": "OPT-1",
            "requires_human_review": True,
            "reason_for_review": "Checkin switch",
        }
        cm.check_plan_feasibility(case, plan)
        opt = case.active_plan["options"][0]
        dec = {
            "approval_id": "APP-PARTIAL-01",
            "case_id": case.case_id,
            "plan_version": 1,
            "selected_option_id": "OPT-1",
            "reviewer_role": "EVENT_LEAD",
            "reviewer_name": "Priya",
            "decision": "APPROVE",
            "approved_action_ids": ["ACT-1"],
            "payload_hash": ApprovalGate.compute_payload_hash(opt),
            "comments": "Approved",
            "decided_at": "2026-11-21T14:15:00+05:30",
        }
        cm.authorize_and_approve(case, dec)

        # Force action_engine.execute_plan to return partial skipped result without PERMANENT_FAILURE
        from unittest.mock import patch
        partial_res = [{
            "execution_id": "EXEC-PARTIAL001",
            "action_id": "ACT-1",
            "case_id": case.case_id,
            "plan_version": 1,
            "idempotency_key": f"IDEM-{case.case_id}-ACT-1-V1",
            "status": "SKIPPED_UPSTREAM_FAILED",
            "attempt_number": 0,
            "max_retries": 2,
            "dispatched_at": "2026-11-21T14:16:00+05:30",
            "completed_at": "2026-11-21T14:16:00+05:30",
            "mock_adapter_name": "MOCK_CHECKIN_MANAGER",
        }]
        with patch.object(cm.action_engine, "execute_plan", return_value=(False, partial_res)):
            all_ok, _ = cm.execute_plan(case)
        self.assertFalse(all_ok)
        self.assertEqual(case.state, "PartiallyResolved")
        event_types = [e["event_type"] for e in case.audit_logger.get_events()]
        self.assertIn("ACTION_DISPATCHED", event_types)
        self.assertIn("CASE_PARTIALLY_RESOLVED", event_types)

    def test_inverted_and_zero_duration_intervals_rejected(self):
        """Inverted (start_at > end_at) and zero-duration (start_at == end_at) windows must fail closed."""
        # Inverted interval
        ok_inv, err_inv = self.lock_mgr.acquire_zone_lock(
            case_id="CASE-INV",
            zone_id="ZONE-HALL-A",
            slot_id="SLOT-INV",
            start_at="2026-11-21T17:00:00+05:30",
            end_at="2026-11-21T15:00:00+05:30",
        )
        self.assertFalse(ok_inv)
        self.assertIn("Invalid reservation window", err_inv)
        self.assertEqual(self.lock_mgr.get_active_locks()["zones"], {})

        # Zero-duration interval (identical timestamps)
        ok_zero, err_zero = self.lock_mgr.acquire_zone_lock(
            case_id="CASE-ZERO",
            zone_id="ZONE-HALL-A",
            slot_id="SLOT-ZERO",
            start_at="2026-11-21T15:00:00+05:30",
            end_at="2026-11-21T15:00:00+05:30",
        )
        self.assertFalse(ok_zero)
        self.assertIn("Invalid reservation window", err_zero)
        self.assertEqual(self.lock_mgr.get_active_locks()["zones"], {})

        # Zero-duration across different timezone offsets (10:00Z == 15:30+05:30)
        ok_tz_zero, err_tz_zero = self.lock_mgr.acquire_zone_lock(
            case_id="CASE-TZ-ZERO",
            zone_id="ZONE-HALL-A",
            slot_id="SLOT-TZ-ZERO",
            start_at="2026-11-21T10:00:00Z",
            end_at="2026-11-21T15:30:00+05:30",
        )
        self.assertFalse(ok_tz_zero)
        self.assertIn("Invalid reservation window", err_tz_zero)
        self.assertEqual(self.lock_mgr.get_active_locks()["zones"], {})

        # Subsequent valid reservation succeeds cleanly
        ok_valid, err_valid = self.lock_mgr.acquire_zone_lock(
            case_id="CASE-VALID",
            zone_id="ZONE-HALL-A",
            slot_id="SLOT-VALID",
            start_at="2026-11-21T15:30:00+05:30",
            end_at="2026-11-21T16:30:00+05:30",
        )
        self.assertTrue(ok_valid, err_valid)
        self.assertEqual(len(self.lock_mgr.get_active_locks()["zones"]["ZONE-HALL-A"]), 1)


if __name__ == "__main__":
    unittest.main()
