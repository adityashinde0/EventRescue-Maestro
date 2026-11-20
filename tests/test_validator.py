"""
Unit Tests for Validator and Feasibility Gates
"""

import datetime
import unittest

from src.validator import Validator


class TestValidator(unittest.TestCase):
    def setUp(self):
        self.validator = Validator()
        self.venue_zones = {
            "ZONE-HALL-A": {
                "zone_id": "ZONE-HALL-A",
                "capacity": 500,
                "accessibility_features": ["RAMP_ACCESS", "STEP_FREE", "ACCESSIBLE_RESTROOM"],
                "allowed_uses": ["PERFORMANCES"],
            },
            "ZONE-HALL-B": {
                "zone_id": "ZONE-HALL-B",
                "capacity": 200,
                "accessibility_features": ["STEP_FREE"],
                "allowed_uses": ["WORKSHOPS"],
            },
            "ZONE-MEZZANINE-C": {
                "zone_id": "ZONE-MEZZANINE-C",
                "capacity": 180,
                "accessibility_features": [],  # Inaccessible
                "allowed_uses": ["STAFF_STORAGE"],
            },
        }
        self.schedule_items = {
            "SLOT-04": {
                "schedule_item_id": "SLOT-04",
                "audience_estimate": 450,
            }
        }

    def test_evidence_freshness_fresh(self):
        ref_time = datetime.datetime(2026, 11, 21, 14, 0, 0, tzinfo=datetime.timezone.utc)
        evidence = {
            "evidence_id": "TEST-01",
            "published_at": "2026-11-21T13:45:00+00:00",
        }
        is_fresh, msg = self.validator.check_evidence_freshness(evidence, max_age_hours=2.0, reference_time=ref_time)
        self.assertTrue(is_fresh)
        self.assertIsNone(msg)

    def test_evidence_freshness_stale_e05(self):
        ref_time = datetime.datetime(2026, 11, 21, 14, 0, 0, tzinfo=datetime.timezone.utc)
        evidence = {
            "evidence_id": "TEST-STALE",
            "published_at": "2026-11-19T06:00:00+00:00",  # ~56 hours old
        }
        is_fresh, msg = self.validator.check_evidence_freshness(evidence, max_age_hours=24.0, reference_time=ref_time)
        self.assertFalse(is_fresh)
        self.assertIn("Evidence is stale", msg)

    def test_dag_acyclic_valid(self):
        actions = [
            {"action_id": "ACT-1", "depends_on": []},
            {"action_id": "ACT-2", "depends_on": ["ACT-1"]},
            {"action_id": "ACT-3", "depends_on": ["ACT-2"]},
        ]
        is_dag, err = self.validator.check_dag_acyclic(actions)
        self.assertTrue(is_dag)
        self.assertIsNone(err)

    def test_dag_cycle_detected(self):
        actions = [
            {"action_id": "ACT-1", "depends_on": ["ACT-3"]},
            {"action_id": "ACT-2", "depends_on": ["ACT-1"]},
            {"action_id": "ACT-3", "depends_on": ["ACT-2"]},
        ]
        is_dag, err = self.validator.check_dag_acyclic(actions)
        self.assertFalse(is_dag)
        self.assertIn("Circular dependency cycle detected", err)

    def test_capacity_violation_blocked_e02(self):
        action = {
            "action_id": "ACT-MOVE",
            "action_type": "MOVE_SCHEDULE_ITEM",
            "target_id": "SLOT-04",
            "proposed_payload": {
                "to_zone_id": "ZONE-HALL-B",  # Capacity 200, Slot-04 needs 450
                "audience_estimate": 450,
            },
        }
        passed, rule, msg = self.validator.check_action_feasibility(action, self.venue_zones, self.schedule_items)
        self.assertFalse(passed)
        self.assertEqual(rule, "CAPACITY_EXCEEDED")
        self.assertIn("capacity is 200, which is less than requested 450", msg)

    def test_accessibility_violation_blocked_e03(self):
        action = {
            "action_id": "ACT-MOVE",
            "action_type": "MOVE_SCHEDULE_ITEM",
            "target_id": "SLOT-04",
            "proposed_payload": {
                "to_zone_id": "ZONE-MEZZANINE-C",  # Has 0 accessibility features
                "audience_estimate": 100,
            },
        }
        passed, rule, msg = self.validator.check_action_feasibility(action, self.venue_zones, self.schedule_items)
        self.assertFalse(passed)
        self.assertEqual(rule, "ACCESSIBILITY_VIOLATION")
        self.assertIn("lacks wheelchair access", msg)

    def test_feasible_action_passes(self):
        action = {
            "action_id": "ACT-MOVE",
            "action_type": "MOVE_SCHEDULE_ITEM",
            "target_id": "SLOT-04",
            "proposed_payload": {
                "to_zone_id": "ZONE-HALL-A",  # Capacity 500 >= 450, fully accessible
                "audience_estimate": 450,
            },
        }
        passed, rule, msg = self.validator.check_action_feasibility(action, self.venue_zones, self.schedule_items)
        self.assertTrue(passed)
        self.assertIsNone(rule)


if __name__ == "__main__":
    unittest.main()
