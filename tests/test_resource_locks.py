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


if __name__ == "__main__":
    unittest.main()
