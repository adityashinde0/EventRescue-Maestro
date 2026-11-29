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

    def test_execute_plan_out_of_order_topological_waves(self):
        """Out-of-order action list must execute in topological wave order rather than failing linearly."""
        actions = [
            {
                "action_id": "ACT-3",
                "action_type": "PUBLISH_ATTENDEE_UPDATE",
                "target_id": "EVT-SUMMERFEST-2026",
                "proposed_payload": {"headline": "Moved", "channels": ["SMS_ALERT"]},
                "depends_on": ["ACT-2"],
            },
            {
                "action_id": "ACT-2",
                "action_type": "MOVE_SCHEDULE_ITEM",
                "target_id": "SLOT-04",
                "proposed_payload": {"to_zone_id": "ZONE-HALL-A"},
                "depends_on": ["ACT-1"],
            },
            {
                "action_id": "ACT-1",
                "action_type": "CONFIRM_ZONE_STATUS",
                "target_id": "ZONE-HALL-A",
                "proposed_payload": {"zone_id": "ZONE-HALL-A"},
                "depends_on": [],
            },
        ]
        all_success, results = self.engine.execute_plan(actions, "CASE-DAG-ORDER", 1)
        self.assertTrue(all_success)
        self.assertEqual([r["action_id"] for r in results], ["ACT-1", "ACT-2", "ACT-3"])
        self.assertTrue(all(r["status"] == "SUCCESS" for r in results))

    def test_execute_plan_out_of_order_upstream_failure_skips_downstream(self):
        """When prerequisite fails permanently even though dependent appeared earlier, dependent is skipped."""
        self.engine.configure_fault("ACT-1", fault_type="PERMANENT")
        actions = [
            {
                "action_id": "ACT-2",
                "action_type": "MOVE_SCHEDULE_ITEM",
                "target_id": "SLOT-04",
                "proposed_payload": {"to_zone_id": "ZONE-HALL-A"},
                "depends_on": ["ACT-1"],
            },
            {
                "action_id": "ACT-1",
                "action_type": "CONFIRM_ZONE_STATUS",
                "target_id": "ZONE-HALL-A",
                "proposed_payload": {"zone_id": "ZONE-HALL-A"},
                "depends_on": [],
            },
        ]
        all_success, results = self.engine.execute_plan(actions, "CASE-DAG-FAIL", 1)
        self.assertFalse(all_success)
        self.assertEqual(results[0]["action_id"], "ACT-1")
        self.assertEqual(results[0]["status"], "PERMANENT_FAILURE")
        self.assertEqual(results[1]["action_id"], "ACT-2")
        self.assertEqual(results[1]["status"], "SKIPPED_UPSTREAM_FAILED")

    def test_idempotent_replay_of_permanent_failure(self):
        """Permanent failure must be cached under lock and replayed idempotently on duplicate key."""
        self.engine.configure_fault("ACT-PERM", fault_type="PERMANENT")
        action = {
            "action_id": "ACT-PERM",
            "action_type": "MOVE_SCHEDULE_ITEM",
            "target_id": "SLOT-04",
            "idempotency_key": "IDEM-CASE-PERM-ACT-1-V1",
            "proposed_payload": {"to_zone_id": "ZONE-HALL-A"},
            "depends_on": [],
        }
        res1 = self.engine.execute_action(action, "CASE-PERM", 1)
        self.assertEqual(res1["status"], "PERMANENT_FAILURE")
        self.assertFalse(res1.get("is_idempotent_replay", False))

        res2 = self.engine.execute_action(action, "CASE-PERM", 1)
        self.assertEqual(res2["status"], "PERMANENT_FAILURE")
        self.assertTrue(res2.get("is_idempotent_replay", False))
        self.assertEqual(res1["execution_id"], res2["execution_id"])
        self.assertEqual(self.engine._attempt_counters["ACT-PERM"], 1)

    def test_transient_fault_exhausting_retries_returns_permanent_failure(self):
        self.engine.configure_fault("ACT-EXHAUST", fault_type="TRANSIENT", fail_attempts=5)
        action = {
            "action_id": "ACT-EXHAUST",
            "action_type": "SWITCH_CHECKIN_MODE",
            "target_id": "ZONE-CONCOURSE-EAST",
            "idempotency_key": "IDEM-CASE-EXHAUST-ACT-1",
            "proposed_payload": {"zone_id": "ZONE-CONCOURSE-EAST", "mode": "OFFLINE_CACHED_QR"},
            "depends_on": [],
        }
        res = self.engine.execute_action(action, "CASE-EXHAUST", 1)
        self.assertEqual(res["status"], "PERMANENT_FAILURE")
        self.assertEqual(res["attempt_number"], 3)
        res_replay = self.engine.execute_action(action, "CASE-EXHAUST", 1)
        self.assertTrue(res_replay["is_idempotent_replay"])
        self.assertEqual(self.engine._attempt_counters["ACT-EXHAUST"], 3)

    def test_concurrent_execute_action_thread_safety(self):
        """Concurrent threads sharing idempotency keys (success & permanent failure) must be race-free."""
        import concurrent.futures

        self.engine.configure_fault("ACT-CONC-FAIL", fault_type="PERMANENT")
        ok_action = {
            "action_id": "ACT-CONC-OK",
            "action_type": "CONFIRM_ZONE_STATUS",
            "target_id": "ZONE-HALL-A",
            "idempotency_key": "IDEM-CONCURRENT-OK-01",
            "proposed_payload": {"zone_id": "ZONE-HALL-A"},
            "depends_on": [],
        }
        fail_action = {
            "action_id": "ACT-CONC-FAIL",
            "action_type": "MOVE_SCHEDULE_ITEM",
            "target_id": "SLOT-04",
            "idempotency_key": "IDEM-CONCURRENT-FAIL-01",
            "proposed_payload": {"to_zone_id": "ZONE-HALL-A"},
            "depends_on": [],
        }

        def run_worker(idx):
            target = ok_action if idx % 2 == 0 else fail_action
            return self.engine.execute_action(target, "CASE-CONC", 1)

        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(run_worker, range(24)))

        ok_exec_ids = {r["execution_id"] for r in results if r["action_id"] == "ACT-CONC-OK"}
        fail_exec_ids = {r["execution_id"] for r in results if r["action_id"] == "ACT-CONC-FAIL"}
        # At least one initial execution per key, and cached failure key shares identical execution_id on replays
        self.assertGreaterEqual(len(ok_exec_ids), 1)
        self.assertGreaterEqual(len(fail_exec_ids), 1)
        # Re-executing after threads finish must strictly replay cached entries without incrementing counters
        before_ok = self.engine._attempt_counters["ACT-CONC-OK"]
        before_fail = self.engine._attempt_counters["ACT-CONC-FAIL"]
        self.assertTrue(self.engine.execute_action(ok_action, "CASE-CONC", 1)["is_idempotent_replay"])
        self.assertTrue(self.engine.execute_action(fail_action, "CASE-CONC", 1)["is_idempotent_replay"])
        self.assertEqual(self.engine._attempt_counters["ACT-CONC-OK"], before_ok)
        self.assertEqual(self.engine._attempt_counters["ACT-CONC-FAIL"], before_fail)

    def test_cold_concurrent_same_idempotency_key_single_flight(self):
        """8 threads racing on the same cold idempotency_key must execute once and replay 7 times."""
        import concurrent.futures
        import threading

        self.engine.configure_fault("ACT-COLD-RACE", fault_type="TRANSIENT", fail_attempts=1)
        action = {
            "action_id": "ACT-COLD-RACE",
            "action_type": "PUBLISH_ATTENDEE_UPDATE",
            "target_id": "EVT-SUMMERFEST-2026",
            "idempotency_key": "IDEM-COLD-CONCURRENT-RACE-01",
            "proposed_payload": {"headline": "Race check", "channels": ["SMS_ALERT"]},
            "depends_on": [],
        }

        barrier = threading.Barrier(8)

        def worker(_):
            barrier.wait(timeout=5)
            return self.engine.execute_action(action, "CASE-RACE", 1)

        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(worker, range(8)))

        self.assertEqual(len(results), 8)
        self.assertTrue(all(r["status"] == "SUCCESS" for r in results))
        exec_ids = {r["execution_id"] for r in results}
        self.assertEqual(len(exec_ids), 1)
        replays = [bool(r.get("is_idempotent_replay", False)) for r in results]
        self.assertEqual(replays.count(False), 1)
        self.assertEqual(replays.count(True), 7)
        # Single flight with fail_attempts=1: exactly 2 adapter attempts total (1 transient fail + 1 success)
        self.assertEqual(self.engine._attempt_counters["ACT-COLD-RACE"], 2)

    def test_replay_deepcopy_isolation(self):
        """Mutating nested response_payload or error_details on returned results must not poison cached replays."""
        ok_action = {
            "action_id": "ACT-COPY-OK",
            "action_type": "CONFIRM_ZONE_STATUS",
            "target_id": "ZONE-HALL-A",
            "idempotency_key": "IDEM-DEEPCOPY-OK-01",
            "proposed_payload": {"zone_id": "ZONE-HALL-A"},
            "depends_on": [],
        }
        res_init = self.engine.execute_action(ok_action, "CASE-COPY", 1)
        res_init["response_payload"]["poison_init"] = True

        rep1 = self.engine.execute_action(ok_action, "CASE-COPY", 1)
        self.assertNotIn("poison_init", rep1["response_payload"])
        rep1["response_payload"]["poison_rep1"] = True

        rep2 = self.engine.execute_action(ok_action, "CASE-COPY", 1)
        self.assertNotIn("poison_init", rep2["response_payload"])
        self.assertNotIn("poison_rep1", rep2["response_payload"])

        # Also verify PERMANENT_FAILURE nested error_details / response_payload isolation
        self.engine.configure_fault("ACT-COPY-FAIL", fault_type="PERMANENT")
        fail_action = {
            "action_id": "ACT-COPY-FAIL",
            "action_type": "MOVE_SCHEDULE_ITEM",
            "target_id": "SLOT-04",
            "idempotency_key": "IDEM-DEEPCOPY-FAIL-01",
            "proposed_payload": {"to_zone_id": "ZONE-HALL-A"},
            "depends_on": [],
        }
        fail_init = self.engine.execute_action(fail_action, "CASE-COPY", 1)
        fail_init["error_details"]["poison_init"] = True

        fail_rep1 = self.engine.execute_action(fail_action, "CASE-COPY", 1)
        self.assertNotIn("poison_init", fail_rep1["error_details"])
        fail_rep1["error_details"]["poison_rep1"] = True

        fail_rep2 = self.engine.execute_action(fail_action, "CASE-COPY", 1)
        self.assertNotIn("poison_init", fail_rep2["error_details"])
        self.assertNotIn("poison_rep1", fail_rep2["error_details"])

    def test_max_retries_bounds_and_schema_compliance(self):
        """max_retries must be bounded to 0..4 so attempt_number never exceeds action-result schema maximum 5."""
        from src.validator import Validator

        for bad_val in (-1, 5, 10, True):
            with self.assertRaises(ValueError):
                MockActionEngine(max_retries=bad_val)

        engine_max = MockActionEngine(max_retries=4, base_backoff=0.001, max_backoff=0.001)
        engine_max.configure_fault("ACT-MAX-BOUND", fault_type="TRANSIENT", fail_attempts=6)
        action = {
            "action_id": "ACT-MAX-BOUND",
            "action_type": "CONFIRM_ZONE_STATUS",
            "target_id": "ZONE-HALL-A",
            "idempotency_key": "IDEM-MAX-BOUND-0001",
            "proposed_payload": {"zone_id": "ZONE-HALL-A"},
            "depends_on": [],
        }
        res = engine_max.execute_action(action, "CASE-MAX", 1)
        self.assertEqual(res["status"], "PERMANENT_FAILURE")
        self.assertEqual(res["attempt_number"], 5)
        self.assertEqual(res["max_retries"], 4)
        valid, err = Validator().validate_schema(res, "action-result.schema.json")
        self.assertTrue(valid, err)


if __name__ == "__main__":
    unittest.main()
