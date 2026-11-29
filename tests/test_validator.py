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

    def test_future_timestamp_blocked(self):
        ref_time = datetime.datetime(2026, 11, 21, 14, 0, 0, tzinfo=datetime.timezone.utc)
        evidence = {
            "evidence_id": "TEST-FUTURE",
            "published_at": "2099-01-01T00:00:00+00:00",
        }
        is_fresh, msg = self.validator.check_evidence_freshness(evidence, max_age_hours=24.0, reference_time=ref_time)
        self.assertFalse(is_fresh)
        self.assertIn("Evidence timestamp is in the future", msg)

    def test_certified_accessibility_rejection(self):
        zones = dict(self.venue_zones)
        zones["ZONE-PARK-GRASS"] = {
            "zone_id": "ZONE-PARK-GRASS",
            "capacity": 500,
            "accessibility_features": ["GRASS_TERRAIN", "OPEN_FIELD"],
            "allowed_uses": ["PERFORMANCES"],
        }
        action = {
            "action_id": "ACT-MOVE",
            "action_type": "MOVE_SCHEDULE_ITEM",
            "target_id": "SLOT-04",
            "proposed_payload": {"to_zone_id": "ZONE-PARK-GRASS", "audience_estimate": 100},
        }
        passed, rule, msg = self.validator.check_action_feasibility(action, zones, self.schedule_items)
        self.assertFalse(passed)
        self.assertEqual(rule, "ACCESSIBILITY_VIOLATION")
        self.assertIn("lacks wheelchair access", msg)

    def test_cumulative_capacity_collision(self):
        # Hall A capacity is 500.
        # SLOT-01 is already in Hall A from 14:00 to 16:00 with 300 audience.
        # Moving SLOT-04 (needs 450 audience from 15:00 to 17:00) into Hall A causes cumulative audience = 750 > 500.
        sched = {
            "SLOT-01": {
                "schedule_item_id": "SLOT-01",
                "zone_id": "ZONE-HALL-A",
                "start_at": "2026-11-21T14:00:00+05:30",
                "end_at": "2026-11-21T16:00:00+05:30",
                "audience_estimate": 300,
            },
            "SLOT-04": {
                "schedule_item_id": "SLOT-04",
                "zone_id": "ZONE-AMPHI-01",
                "start_at": "2026-11-21T15:00:00+05:30",
                "end_at": "2026-11-21T17:00:00+05:30",
                "audience_estimate": 300,
            },
        }
        action = {
            "action_id": "ACT-MOVE",
            "action_type": "MOVE_SCHEDULE_ITEM",
            "target_id": "SLOT-04",
            "proposed_payload": {"to_zone_id": "ZONE-HALL-A", "audience_estimate": 300},
        }
        passed, rule, msg = self.validator.check_action_feasibility(action, self.venue_zones, sched)
        self.assertFalse(passed)
        self.assertEqual(rule, "CUMULATIVE_CAPACITY_EXCEEDED")
        self.assertIn("cumulative concurrent audience (600) exceeds maximum capacity", msg)

    def test_electrical_power_mismatch(self):
        vendors = {
            "VEND-BIG-POWER": {
                "vendor_id": "VEND-BIG-POWER",
                "requirements": ["63A_3PHASE_POWER", "GREASE_DISPOSAL"],
            }
        }
        # ZONE-HALL-B only has ["32A_3PHASE", "16A_SINGLE"]
        zones = {
            "ZONE-HALL-B": {
                "zone_id": "ZONE-HALL-B",
                "capacity": 200,
                "accessibility_features": ["STEP_FREE"],
                "allowed_uses": ["FOOD_TRUCKS"],
                "power_supplies": ["32A_3PHASE", "16A_SINGLE"],
            }
        }
        action = {
            "action_id": "ACT-VEND",
            "action_type": "RELOCATE_VENDOR",
            "target_id": "VEND-BIG-POWER",
            "proposed_payload": {"to_zone_id": "ZONE-HALL-B", "vendor_id": "VEND-BIG-POWER"},
        }
        passed, rule, msg = self.validator.check_action_feasibility(action, zones, self.schedule_items, vendors=vendors)
        self.assertFalse(passed)
        self.assertEqual(rule, "ELECTRICAL_INCOMPATIBILITY")
        self.assertIn("lacks required electrical supply '63A_3PHASE'", msg)

    def test_unsupported_action_type(self):
        action = {
            "action_id": "ACT-UNKNOWN",
            "action_type": "ARBITRARY_ACTION_TYPE",
            "target_id": "X",
            "proposed_payload": {},
        }
        passed, rule, msg = self.validator.check_action_feasibility(action, self.venue_zones, self.schedule_items)
        self.assertFalse(passed)
        self.assertEqual(rule, "UNSUPPORTED_ACTION_TYPE")

    def test_static_evidence_freshness_8760h_window(self):
        ref_time = datetime.datetime(2026, 11, 21, 14, 0, 0, tzinfo=datetime.timezone.utc)
        policy_evidence = {
            "evidence_id": "POLICY-OLD",
            "evidence_type": "ORGANIZATIONAL_POLICY",
            "published_at": "2026-01-15T10:00:00+00:00",  # >24h old, within 1 year
        }
        is_fresh, msg = self.validator.check_evidence_freshness(policy_evidence, max_age_hours=24.0, reference_time=ref_time)
        self.assertTrue(is_fresh, msg)

    def test_validator_respects_custom_data_dir_and_relocate_vendor_new_zone_id(self):
        import json
        from pathlib import Path
        import tempfile

        with tempfile.TemporaryDirectory() as tmp_dir:
            custom_dir = Path(tmp_dir)
            with open(custom_dir / "vendors.json", "w", encoding="utf-8") as f:
                json.dump([{"vendor_id": "VEND-CUSTOM", "requirements": ["63A_3PHASE_POWER"]}], f)

            custom_val = Validator(data_dir=custom_dir)
            zones = {
                "ZONE-HALL-B": {
                    "zone_id": "ZONE-HALL-B",
                    "capacity": 200,
                    "accessibility_features": ["STEP_FREE"],
                    "allowed_uses": ["FOOD_TRUCKS"],
                    "power_supplies": ["32A_3PHASE"],
                }
            }
            act = {
                "action_id": "ACT-VEND-CUSTOM",
                "action_type": "RELOCATE_VENDOR",
                "target_id": "VEND-CUSTOM",
                "proposed_payload": {"new_zone_id": "ZONE-HALL-B", "vendor_id": "VEND-CUSTOM"},
            }
            passed, rule, _ = custom_val.check_action_feasibility(act, zones, self.schedule_items)
            self.assertFalse(passed)
            self.assertEqual(rule, "ELECTRICAL_INCOMPATIBILITY")

    def test_publish_attendee_update_empty_payload_blocked(self):
        act = {
            "action_id": "ACT-PUB-EMPTY",
            "action_type": "PUBLISH_ATTENDEE_UPDATE",
            "target_id": "EVT-SUMMERFEST-2026",
            "proposed_payload": {},
        }
        passed, rule, _ = self.validator.check_action_feasibility(act, self.venue_zones, self.schedule_items)
        self.assertFalse(passed)
        self.assertEqual(rule, "EMPTY_ANNOUNCEMENT")


if __name__ == "__main__":
    unittest.main()
