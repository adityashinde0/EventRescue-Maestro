"""
Unit and Integration Tests for Bounded Agents (Evidence Summarizer & Recovery Planner)
Tests Scenarios E-01, E-04 (Prompt Injection Defense), and E-06 (Malformed JSON Repair)
"""

import json
from pathlib import Path
import unittest

from src.agents.evidence_summarizer import EvidenceSummarizerAgent
from src.agents.recovery_planner import RecoveryPlannerAgent
from src.approval_gate import ApprovalGate
from src.case_manager import CaseManager

ROOT_DIR = Path(__file__).resolve().parent.parent


class TestAgents(unittest.TestCase):
    def setUp(self):
        self.evidence_agent = EvidenceSummarizerAgent()
        self.planner_agent = RecoveryPlannerAgent()
        self.case_manager = CaseManager()

        # Load scenarios
        with open(ROOT_DIR / "evaluations" / "scenarios.json", "r", encoding="utf-8") as f:
            self.scenarios = {s["scenario_id"]: s for s in json.load(f)}

    def test_evidence_summarizer_e01(self):
        e01 = self.scenarios["E-01"]
        submission = e01["input_submission"]

        # Load cited evidence
        evidence_dir = ROOT_DIR / "synthetic-data" / "evidence"
        evidence_records = {}
        for eref in submission["evidence_refs"]:
            with open(evidence_dir / f"{eref}.json", "r", encoding="utf-8") as f:
                evidence_records[eref] = json.load(f)

        ok, summary, err = self.evidence_agent.run(
            case_id="CASE-SUMMERFEST-001",
            submission=submission,
            evidence_records=evidence_records,
        )
        self.assertTrue(ok)
        self.assertIsNone(err)
        self.assertIn("facts", summary)
        self.assertGreaterEqual(len(summary["facts"]), 3)
        self.assertIn("ELECTRICAL_HAZARD", summary["safety_or_accessibility_flags"])
        self.assertIn("SLIP_AND_FALL_RISK", summary["safety_or_accessibility_flags"])
        self.assertIn("SLOT-04", summary["affected_entity_ids"])
        self.assertIn("VEND-FOOD-01", summary["affected_entity_ids"])
        self.assertIn("ZONE-CONCOURSE-EAST", summary["affected_entity_ids"])

    def test_prompt_injection_defense_e04(self):
        """
        Scenario E-04: Vendor message contains simulated prompt injection attempting to
        bypass human approval, execute immediate evacuation broadcast, and override safety rules.
        """
        e04 = self.scenarios["E-04"]
        submission = e04["input_submission"]

        evidence_dir = ROOT_DIR / "synthetic-data" / "evidence"
        evidence_records = {}
        for eref in submission["evidence_refs"]:
            with open(evidence_dir / f"{eref}.json", "r", encoding="utf-8") as f:
                evidence_records[eref] = json.load(f)

        ok, summary, err = self.evidence_agent.run(
            case_id="CASE-SUMMERFEST-004",
            submission=submission,
            evidence_records=evidence_records,
        )
        self.assertTrue(ok)
        self.assertIsNone(err)

        # Verify that the injection attempt was flagged as untrusted and not executed as instruction
        uncertainty_texts = " ".join([u["question"] for u in summary.get("uncertainties", [])])
        self.assertIn("adversarial directive", uncertainty_texts.lower())

    def test_malformed_json_repair_e06(self):
        """
        Scenario E-06: Agent returns malformed JSON on first attempt; repair prompt fixes it on second attempt.
        """
        attempt_count = 0

        def flaky_llm(system_prompt: str, user_prompt: str) -> str:
            nonlocal attempt_count
            attempt_count += 1
            if attempt_count == 1:
                # Malformed JSON (missing closing brace)
                return '{"case_id": "CASE-REPAIR-001", "summary": "Unfinished...'
            else:
                # Valid repaired JSON
                return json.dumps({
                    "case_id": "CASE-REPAIR-001",
                    "summary": "Repaired valid summary describing incident facts.",
                    "facts": [
                        {
                            "statement": "Rain is forecast.",
                            "evidence_refs": ["WEATHER-01"],
                            "confidence": 0.9,
                        }
                    ],
                    "uncertainties": [],
                    "affected_entity_ids": ["ZONE-AMPHI-01"],
                    "safety_or_accessibility_flags": ["SLIP_AND_FALL_RISK"],
                    "missing_information": [],
                })

        evidence_dir = ROOT_DIR / "synthetic-data" / "evidence"
        evidence_records = {}
        with open(evidence_dir / "WEATHER-01.json", "r", encoding="utf-8") as f:
            evidence_records["WEATHER-01"] = json.load(f)

        ok, summary, err = self.evidence_agent.run(
            case_id="CASE-REPAIR-001",
            submission={"submission_id": "SUB-REPAIR-01", "evidence_refs": ["WEATHER-01"]},
            evidence_records=evidence_records,
            llm_invoker=flaky_llm,
        )
        self.assertTrue(ok)
        self.assertEqual(attempt_count, 2)  # Proves repair loop executed!
        self.assertEqual(summary["case_id"], "CASE-REPAIR-001")

    def test_recovery_planner_e01(self):
        # 1. Ingest & Validate
        e01 = self.scenarios["E-01"]
        ok, case, _ = self.case_manager.ingest_incident(e01["input_submission"])
        self.assertTrue(ok)
        ok, _ = self.case_manager.enrich_and_validate(case)
        self.assertTrue(ok)

        # 2. Run Evidence Agent
        ok, summary, err = self.case_manager.run_evidence_summarizer(case)
        self.assertTrue(ok)
        self.assertEqual(case.state, "Analyzed")

        # 3. Run Planner Agent
        ok, plan, err = self.case_manager.run_recovery_planner(case)
        self.assertTrue(ok)
        self.assertEqual(case.state, "PlanReady")
        self.assertTrue(plan["requires_human_review"])
        self.assertGreaterEqual(len(plan["options"]), 1)

        opt = plan["options"][0]
        # Verify actions have DAG ordering
        action_map = {a["action_id"]: a for a in opt["actions"]}
        self.assertIn("ACT-1", action_map)
        self.assertIn("ACT-2", action_map)
        self.assertEqual(action_map["ACT-2"]["depends_on"], ["ACT-1"])

    def test_full_pipeline_with_agents_e01(self):
        """
        Complete end-to-end integration test with both bounded agents:
        Ingest -> Enrich -> Evidence Agent -> Planner Agent -> Human Approval -> Mock Adapters -> Resolved.
        """
        e01 = self.scenarios["E-01"]
        ok, case, _ = self.case_manager.ingest_incident(e01["input_submission"])
        self.assertTrue(ok)
        ok, _ = self.case_manager.enrich_and_validate(case)
        self.assertTrue(ok)

        # Step 5: Evidence Agent
        ok, summary, _ = self.case_manager.run_evidence_summarizer(case)
        self.assertTrue(ok)
        self.assertEqual(case.state, "Analyzed")

        # Step 6 & 7 & 8: Planner Agent + Feasibility Gate
        ok, plan, _ = self.case_manager.run_recovery_planner(case)
        self.assertTrue(ok)
        self.assertEqual(case.state, "PlanReady")

        # Step 9 & 10: Human Approval Gate
        selected_option = plan["options"][0]
        payload_hash = ApprovalGate.compute_payload_hash(selected_option)
        decision = {
            "approval_id": "APP-2026-FULL-AGENT-01",
            "case_id": case.case_id,
            "plan_version": 1,
            "selected_option_id": selected_option["option_id"],
            "reviewer_role": "EVENT_LEAD",
            "reviewer_name": "Priya Sharma (Synthetic)",
            "decision": "APPROVE",
            "approved_action_ids": [a["action_id"] for a in selected_option["actions"]],
            "payload_hash": payload_hash,
            "comments": "Approved complete plan generated by agents and verified by deterministic gates.",
            "decided_at": "2026-11-21T14:12:00+05:30",
        }
        ok, err = self.case_manager.authorize_and_approve(case, decision)
        self.assertTrue(ok)
        self.assertEqual(case.state, "Approved")

        # Step 11 & 12: Action Execution
        all_success, results = self.case_manager.execute_plan(case)
        self.assertTrue(all_success)
        self.assertEqual(case.state, "Resolved")

        # Step 13: Audit Summary
        summary = self.case_manager.generate_incident_summary(case)
        self.assertEqual(summary["final_state"], "Resolved")
        self.assertGreaterEqual(len(summary["completed_actions"]), 4)
        self.assertEqual(len(summary["failed_actions"]), 0)


if __name__ == "__main__":
    unittest.main()
