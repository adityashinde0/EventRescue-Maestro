"""
Unit & Integration Tests for UiPath Coded Agent, MCP Server, and Web Console REST API.
Verifies end-to-end execution, Model Context Protocol tools, and Action Center task creation.
"""

import json
from pathlib import Path
import unittest

from src.agent_entrypoint import execute_coded_agent
from src.mcp_server import handle_tool_call, TOOLS_MANIFEST
from scripts.run_web_console import SecurityHTTPRequestHandler, GLOBAL_MANAGER

ROOT_DIR = Path(__file__).resolve().parent.parent


class TestCodedAgentAndMCP(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scenarios_path = ROOT_DIR / "evaluations" / "scenarios.json"
        with open(scenarios_path, "r", encoding="utf-8") as f:
            raw = json.load(f)
        cls.scenarios = {s["scenario_id"]: s for s in raw}
        cls.sub_e01 = cls.scenarios["E-01"]["input_submission"]

    def test_coded_agent_suspends_for_action_center(self):
        """Verify Coded Agent creates Action Center task when not auto-approved."""
        res = execute_coded_agent(self.sub_e01, auto_approve=False)
        self.assertEqual(res["status"], "AWAITING_ACTION_CENTER_APPROVAL")
        self.assertIn("CASE-", res["case_id"])
        self.assertEqual(res["state"], "PlanReady")
        self.assertIn("action_center_task", res)
        self.assertEqual(res["action_center_task"]["task_type"], "HumanApprovalDecision")
        self.assertEqual(len(res["payload_hash"]), 64)

    def test_coded_agent_auto_approve_executes_to_resolution(self):
        """Verify Coded Agent executes approved actions in topological waves to resolution."""
        res = execute_coded_agent(self.sub_e01, auto_approve=True)
        self.assertEqual(res["status"], "RESOLVED")
        self.assertEqual(res["state"], "Resolved")
        self.assertGreaterEqual(len(res["execution_results"]), 4)
        self.assertTrue(all(r["status"] == "SUCCESS" for r in res["execution_results"]))

    def test_mcp_manifest_contains_expected_tools(self):
        """Verify MCP server exposes all 5 core deterministic tools."""
        tool_names = {t["name"] for t in TOOLS_MANIFEST}
        expected = {
            "validate_plan_feasibility",
            "check_evidence_freshness",
            "acquire_zone_reservation",
            "compute_payload_hash",
            "verify_approval",
        }
        self.assertTrue(expected.issubset(tool_names))

    def test_mcp_freshness_tool_call(self):
        """Verify check_evidence_freshness via MCP handler."""
        rec_fresh = {
            "evidence_id": "WEATHER-01",
            "published_at": "2026-11-21T13:45:00+05:30",
            "metrics": {"precipitation_probability": 0.9},
        }
        res = handle_tool_call(
            "check_evidence_freshness",
            {"evidence_record": rec_fresh, "max_age_hours": 24.0},
        )
        self.assertIn("is_fresh", res)

    def test_mcp_payload_hash_tool_call(self):
        """Verify compute_payload_hash via MCP handler."""
        opt = {
            "option_id": "OPT-1",
            "title": "Move Headliner Indoors",
            "actions": [{"action_id": "ACT-1", "action_type": "CONFIRM_ZONE_STATUS"}],
        }
        res = handle_tool_call("compute_payload_hash", {"option": opt})
        self.assertIn("payload_hash", res)
        self.assertEqual(len(res["payload_hash"]), 64)


if __name__ == "__main__":
    unittest.main()
