"""
Unit Tests for Mock Action Adapters, Idempotency, and Fault Recovery
"""

import unittest

from src.mock_adapters import MockActionEngine


class TestMockAdapters(unittest.TestCase):
    def setUp(self):
        self.engine = MockActionEngine(max_retries=2)

    def test_successful_execution(self):
        action = {
            "action_id": "ACT-1",
            "action_type": "CONFIRM_ZONE_STATUS",
            "target_id": "ZONE-HALL-A",
            "proposed_payload": {"zone_id": "ZONE-HALL-A"},
            "depends_on": [],
        }
        res = self.engine.execute_action(action, "CASE-001", 1)
        self.assertEqual(res["status"], "SUCCESS")
        self.assertEqual(res["attempt_number"], 1)
        self.assertEqual(res["mock_adapter_name"], "MOCK_ZONE_COORDINATOR")

    def test_idempotent_replay(self):
        action = {
            "action_id": "ACT-1",
            "action_type": "MOVE_SCHEDULE_ITEM",
            "target_id": "SLOT-04",
            "idempotency_key": "IDEM-CASE-001-ACT-1-V1",
            "proposed_payload": {"to_zone_id": "ZONE-HALL-A"},
            "depends_on": [],
        }
        res1 = self.engine.execute_action(action, "CASE-001", 1)
        self.assertEqual(res1["status"], "SUCCESS")
        self.assertFalse(res1.get("is_idempotent_replay", False))

        # Re-execute with identical key
        res2 = self.engine.execute_action(action, "CASE-001", 1)
        self.assertEqual(res2["status"], "SUCCESS")
        self.assertTrue(res2.get("is_idempotent_replay", False))
        self.assertEqual(res1["execution_id"], res2["execution_id"])

    def test_transient_failure_retry_e07(self):
        self.engine.configure_fault("ACT-RETRY", fault_type="TRANSIENT", fail_attempts=1)
        action = {
            "action_id": "ACT-RETRY",
            "action_type": "PUBLISH_ATTENDEE_UPDATE",
            "target_id": "EVT-SUMMERFEST-2026",
            "idempotency_key": "IDEM-RETRY-001",
            "proposed_payload": {"message": "Test"},
            "depends_on": [],
        }
        res = self.engine.execute_action(action, "CASE-001", 1)
        self.assertEqual(res["status"], "SUCCESS")
        self.assertEqual(res["attempt_number"], 2)  # Succeeded on Attempt 2!

    def test_permanent_failure_downstream_paused_e08(self):
        self.engine.configure_fault("ACT-FAIL", fault_type="PERMANENT")
        actions = [
            {
                "action_id": "ACT-FAIL",
                "action_type": "MOVE_SCHEDULE_ITEM",
                "target_id": "SLOT-04",
                "proposed_payload": {},
                "depends_on": [],
            },
            {
                "action_id": "ACT-DEPENDENT",
                "action_type": "PUBLISH_ATTENDEE_UPDATE",
                "target_id": "EVT-SUMMERFEST-2026",
                "proposed_payload": {},
                "depends_on": ["ACT-FAIL"],
            },
        ]
        all_success, results = self.engine.execute_plan(actions, "CASE-001", 1)
        self.assertFalse(all_success)
        self.assertEqual(len(results), 2)
        
        # ACT-FAIL should be permanent failure
        self.assertEqual(results[0]["action_id"], "ACT-FAIL")
        self.assertEqual(results[0]["status"], "PERMANENT_FAILURE")
        
        # ACT-DEPENDENT must be skipped
        self.assertEqual(results[1]["action_id"], "ACT-DEPENDENT")
        self.assertEqual(results[1]["status"], "SKIPPED_UPSTREAM_FAILED")
        self.assertIn("upstream dependency in ['ACT-FAIL'] failed", results[1]["error_details"]["message"])

    def test_topological_waves_partitioning(self):
        actions = [
            {"action_id": "ACT-1", "depends_on": []},
            {"action_id": "ACT-2", "depends_on": ["ACT-1"]},
            {"action_id": "ACT-3", "depends_on": ["ACT-1"]},
            {"action_id": "ACT-4", "depends_on": []},
            {"action_id": "ACT-5", "depends_on": ["ACT-2", "ACT-3"]},
        ]
        waves = MockActionEngine.partition_into_topological_waves(actions)
        self.assertEqual(len(waves), 3)
        # Wave 0 has ACT-1 and ACT-4
        wave0_ids = {a["action_id"] for a in waves[0]}
        self.assertEqual(wave0_ids, {"ACT-1", "ACT-4"})
        # Wave 1 has ACT-2 and ACT-3
        wave1_ids = {a["action_id"] for a in waves[1]}
        self.assertEqual(wave1_ids, {"ACT-2", "ACT-3"})
        # Wave 2 has ACT-5
        self.assertEqual(waves[2][0]["action_id"], "ACT-5")

    def test_saga_compensation_on_failure(self):
        # ACT-1 succeeds, ACT-2 fails permanently
        self.engine.configure_fault("ACT-2", fault_type="PERMANENT")
        actions = [
            {
                "action_id": "ACT-1",
                "action_type": "CONFIRM_ZONE_STATUS",
                "target_id": "ZONE-HALL-A",
                "proposed_payload": {"zone_id": "ZONE-HALL-A"},
                "depends_on": [],
            },
            {
                "action_id": "ACT-2",
                "action_type": "MOVE_SCHEDULE_ITEM",
                "target_id": "SLOT-04",
                "proposed_payload": {"to_zone_id": "ZONE-HALL-A"},
                "depends_on": ["ACT-1"],
            },
        ]
        all_success, results = self.engine.execute_plan(actions, "CASE-001", 1)
        self.assertFalse(all_success)
        # Verify compensating transaction was triggered for ACT-1
        compensations = self.engine.last_compensation_results
        self.assertGreaterEqual(len(compensations), 1)
        self.assertEqual(compensations[0]["action_id"], "COMP-ACT-1")
        self.assertEqual(compensations[0]["status"], "COMPENSATED")
        self.assertTrue(compensations[0]["response_payload"]["reverted"])


if __name__ == "__main__":
    unittest.main()
