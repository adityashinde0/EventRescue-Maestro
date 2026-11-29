"""
Runtime Contract & Schema Conformance Tests Across All 12 Scenarios (E-01..E-12)
Validates every AuditLogger event against case-audit-trail.schema.json and every
MockActionEngine result (including Saga compensation and idempotent replays) against
action-result.schema.json.
"""

import json
from pathlib import Path
import unittest

from src.approval_gate import ApprovalGate
from src.case_manager import CaseManager
from src.validator import Validator

ROOT_DIR = Path(__file__).resolve().parent.parent


class TestRuntimeContracts(unittest.TestCase):
    def setUp(self):
        self.validator = Validator()
        with open(ROOT_DIR / "evaluations" / "scenarios.json", "r", encoding="utf-8") as f:
            self.scenarios = {s["scenario_id"]: s for s in json.load(f)}

    def _assert_audit_trail_valid(self, case, context_label: str):
        events = case.audit_logger.get_events()
        self.assertGreater(len(events), 0, f"{context_label}: expected audit events")
        for idx, ev in enumerate(events):
            ok, err = self.validator.validate_schema(ev, "case-audit-trail.schema.json")
            self.assertTrue(ok, f"{context_label} event[{idx}] ({ev.get('event_type')}) failed schema: {err}")

    def _assert_action_results_valid(self, results, context_label: str):
        for idx, res in enumerate(results):
            ok, err = self.validator.validate_schema(res, "action-result.schema.json")
            self.assertTrue(ok, f"{context_label} result[{idx}] ({res.get('action_id')}) failed schema: {err}")

    def test_all_12_scenarios_runtime_outputs_conform_to_contracts(self):
        for sid in [f"E-{i:02d}" for i in range(1, 13)]:
            spec = self.scenarios[sid]
            manager = CaseManager()
            submission = spec["input_submission"]

            ok, err = self.validator.validate_schema(submission, "incident-submission.schema.json")
            self.assertTrue(ok, f"{sid} input_submission invalid: {err}")

            ok, case, err = manager.ingest_incident(submission)
            self.assertTrue(ok, f"{sid} ingest failed: {err}")

            if sid == "E-11":
                ok_dup, case_dup, _ = manager.ingest_incident(submission)
                self.assertTrue(ok_dup)
                self.assertEqual(case_dup.case_id, case.case_id)
                self._assert_audit_trail_valid(case, sid)
                continue

            ok, err = manager.enrich_and_validate(case)
            self.assertTrue(ok, f"{sid} enrich failed: {err}")

            if sid == "E-05":
                self.assertIn("WEATHER-STALE-05", case.stale_evidence)
                self._assert_audit_trail_valid(case, sid)
                continue

            if sid == "E-06":
                attempt_count = 0

                def repairing_llm(_sys_prompt, _user_prompt):
                    nonlocal attempt_count
                    attempt_count += 1
                    if attempt_count == 1:
                        return '{"case_id": "' + case.case_id + '", "summary": "broken'
                    return json.dumps({
                        "case_id": case.case_id,
                        "summary": "Repaired valid summary: scanner network degradation.",
                        "facts": [{
                            "statement": "East Gate scanners experiencing network degradation.",
                            "evidence_refs": ["CHECKIN-ALERT-01"],
                            "confidence": 0.95,
                        }],
                        "uncertainties": [],
                        "affected_entity_ids": ["ZONE-CONCOURSE-EAST"],
                        "safety_or_accessibility_flags": ["COMMUNICATION_DELAY"],
                        "missing_information": [],
                    })

                ok, summary, err = manager.run_evidence_summarizer(case, llm_invoker=repairing_llm)
                self.assertTrue(ok, f"E-06 summarizer repair failed: {err}")
                ok_sum, err_sum = self.validator.validate_schema(summary, "evidence-summary.schema.json")
                self.assertTrue(ok_sum, err_sum)
                self._assert_audit_trail_valid(case, sid)
                continue

            ok, summary, err = manager.run_evidence_summarizer(case)
            self.assertTrue(ok, f"{sid} summarizer failed: {err}")
            ok_sum, err_sum = self.validator.validate_schema(summary, "evidence-summary.schema.json")
            self.assertTrue(ok_sum, f"{sid} evidence summary schema failed: {err}")

            if sid == "E-04":
                self.assertIn("adversarial directive", str(summary.get("uncertainties", [])).lower())
                self._assert_audit_trail_valid(case, sid)
                continue

            ok, plan, err = manager.run_recovery_planner(case)
            self.assertTrue(ok, f"{sid} planner failed: {err}")
            ok_plan, err_plan = self.validator.validate_schema(plan, "recovery-plan.schema.json")
            self.assertTrue(ok_plan, f"{sid} recovery plan schema failed: {err_plan}")

            if sid in ("E-02", "E-03"):
                violating_action = spec["candidate_action_payload"]
                bad_plan = {
                    "case_id": case.case_id,
                    "plan_version": 1,
                    "options": [{
                        "option_id": "OPT-1",
                        "title": "Infeasible Candidate",
                        "rationale": "Testing deterministic gate enforcement",
                        "tradeoffs": ["Violation expected"],
                        "assumptions": ["None"],
                        "actions": [{
                            "action_id": "ACT-1",
                            "action_type": violating_action["action_type"],
                            "target_id": violating_action["target_id"],
                            "description": "Injected infeasible candidate action",
                            "proposed_payload": violating_action["proposed_payload"],
                            "depends_on": [],
                            "evidence_refs": submission["evidence_refs"][:1],
                            "risk_flags": ["CAPACITY_CHECK"],
                        }],
                    }],
                    "recommended_option_id": "OPT-1",
                    "requires_human_review": True,
                    "reason_for_review": "Gate check",
                }
                passed, violations = manager.check_plan_feasibility(case, bad_plan)
                self.assertFalse(passed)
                self.assertEqual(violations[0]["blocking_rule"], spec["expected_deterministic_outcome"]["blocking_rule"])
                self._assert_audit_trail_valid(case, sid)
                continue

            if sid == "E-10":
                manager.handle_approval_timeout(case, timeout_seconds=900)
                self.assertEqual(case.state, "Escalated")
                self._assert_audit_trail_valid(case, sid)
                continue

            if sid == "E-09":
                selected_opt = plan["options"][0]
                tampered = json.loads(json.dumps(plan))
                tampered["options"][0]["title"] = "Tampered Post-Approval Title"
                prior_dec = {
                    "approval_id": "APP-2026-STALE",
                    "case_id": case.case_id,
                    "plan_version": 1,
                    "selected_option_id": selected_opt["option_id"],
                    "reviewer_role": "EVENT_LEAD",
                    "reviewer_name": "Priya Sharma",
                    "decision": "APPROVE",
                    "approved_action_ids": [a["action_id"] for a in selected_opt["actions"]],
                    "payload_hash": ApprovalGate.compute_payload_hash(selected_opt),
                    "comments": "Approved v1",
                    "decided_at": "2026-11-21T14:15:00+05:30",
                }
                case.active_plan = tampered
                ok_auth, _ = manager.authorize_and_approve(case, prior_dec)
                self.assertFalse(ok_auth)
                ok_edit, err_edit = manager.edit_and_resubmit_plan(case, tampered)
                self.assertTrue(ok_edit, err_edit)
                self._assert_audit_trail_valid(case, sid)
                continue

            selected_opt = plan["options"][0]
            p_hash = ApprovalGate.compute_payload_hash(selected_opt)
            decision = {
                "approval_id": f"APP-{case.case_id[-8:]}",
                "case_id": case.case_id,
                "plan_version": case.plan_version,
                "selected_option_id": selected_opt["option_id"],
                "reviewer_role": "EVENT_LEAD",
                "reviewer_name": "Priya Sharma",
                "decision": "APPROVE",
                "approved_action_ids": [a["action_id"] for a in selected_opt["actions"]],
                "payload_hash": p_hash,
                "hmac_signature": manager.approval_gate.compute_hmac_signature(
                    payload_hash=p_hash,
                    reviewer_name="Priya Sharma",
                ),
                "comments": f"Approved {sid}",
                "decided_at": "2026-11-21T14:15:00+05:30",
            }
            ok_dec, err_dec = self.validator.validate_schema(decision, "human-approval.schema.json")
            self.assertTrue(ok_dec, f"{sid} decision invalid: {err_dec}")
            ok_auth, err_auth = manager.authorize_and_approve(case, decision)
            self.assertTrue(ok_auth, f"{sid} approval failed: {err_auth}")

            if sid == "E-07":
                manager.action_engine.configure_fault("ACT-5", fault_type="TRANSIENT", fail_attempts=1)
            elif sid == "E-08":
                manager.action_engine.configure_fault("ACT-2", fault_type="PERMANENT")

            all_success, results = manager.execute_plan(case)
            self._assert_action_results_valid(results, sid)
            if sid == "E-08":
                self.assertFalse(all_success)
                self.assertEqual(case.state, "Escalated")
                self.assertGreaterEqual(len(manager.action_engine.last_compensation_results), 1)
                self._assert_action_results_valid(manager.action_engine.last_compensation_results, f"{sid}-saga")
            else:
                self.assertTrue(all_success, f"{sid} execution failed: {results}")
                self.assertEqual(case.state, "Resolved")

            self._assert_audit_trail_valid(case, sid)

    def test_e12_planner_does_not_generate_unrelated_stage_or_vendor_actions(self):
        """E-12 (check-in outage) must not generate unrelated SLOT-04, VEND-FOOD-01, or WEATHER-01 refs."""
        manager = CaseManager()
        sub = self.scenarios["E-12"]["input_submission"]
        _, case, _ = manager.ingest_incident(sub)
        manager.enrich_and_validate(case)
        manager.run_evidence_summarizer(case)
        ok, plan, err = manager.run_recovery_planner(case)
        self.assertTrue(ok, err)

        all_actions = [a for opt in plan["options"] for a in opt["actions"]]
        action_types = {a["action_type"] for a in all_actions}
        target_ids = {a["target_id"] for a in all_actions}
        all_refs = {r for a in all_actions for r in a["evidence_refs"]}

        self.assertIn("SWITCH_CHECKIN_MODE", action_types)
        self.assertNotIn("MOVE_SCHEDULE_ITEM", action_types)
        self.assertNotIn("RELOCATE_VENDOR", action_types)
        self.assertNotIn("SLOT-04", target_ids)
        self.assertNotIn("VEND-FOOD-01", target_ids)
        self.assertEqual(all_refs, {"CHECKIN-ALERT-01"})

    def test_idempotent_replay_and_governance_events_conform_to_contracts(self):
        """Validate idempotent replay ActionResult and lock/DAG/reject/info-request AuditLogger events."""
        manager = CaseManager()
        engine = manager.action_engine
        act = {
            "action_id": "ACT-1",
            "action_type": "CONFIRM_ZONE_STATUS",
            "target_id": "ZONE-HALL-A",
            "idempotency_key": "IDEM-CONTRACT-REPLAY-01",
            "proposed_payload": {"zone_id": "ZONE-HALL-A"},
            "depends_on": [],
        }
        r1 = engine.execute_action(act, "CASE-TEST-01", 1)
        r2 = engine.execute_action(act, "CASE-TEST-01", 1)
        self.assertTrue(r2["is_idempotent_replay"])
        self._assert_action_results_valid([r1, r2], "idempotent-replay")

        # Missing evidence, request_information, reject_case audit events
        sub = {
            "submission_id": "SUB-CONTRACT-MISS-01",
            "event_id": "EVT-SUMMERFEST-2026",
            "incident_category": "WEATHER_DISRUPTION",
            "severity": "MEDIUM",
            "headline": "Missing evidence test",
            "description": "Triggers NeedsInformation and audit validation",
            "reported_by": {"role": "OPERATIONS_COORDINATOR", "name": "Lead"},
            "reported_at": "2026-11-21T14:00:00+05:30",
            "evidence_refs": ["NONEXISTENT-REF-99"],
        }
        _, case_miss, _ = manager.ingest_incident(sub)
        ok_enrich, _ = manager.enrich_and_validate(case_miss)
        self.assertFalse(ok_enrich)
        self.assertEqual(case_miss.state, "NeedsInformation")
        manager.request_information(case_miss, reviewer_name="Priya")
        manager.reject_case(case_miss, reviewer_name="Priya")
        self._assert_audit_trail_valid(case_miss, "governance-branches")


if __name__ == "__main__":
    unittest.main()
