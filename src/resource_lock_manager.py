"""
Resource Lock and Concurrency Reservation Manager for EventRescue Maestro.
Prevents concurrent incidents from double-booking venue zones or conflicting resource allocations.
"""

import datetime
import threading
from typing import Any, Dict, List, Optional, Tuple


class ResourceContentionError(Exception):
    pass


class ResourceLockManager:
    def __init__(self):
        # Maps zone_id -> list of active reservations: {"case_id", "slot_id", "start_at", "end_at"}
        self._zone_reservations: Dict[str, List[Dict[str, Any]]] = {}
        # Maps vendor_id -> active reservation: {"case_id", "pitch_id", "assigned_at"}
        self._vendor_reservations: Dict[str, Dict[str, Any]] = {}
        self._lock = threading.Lock()

    @staticmethod
    def _parse_dt(dt_str: str) -> datetime.datetime:
        if not dt_str or not isinstance(dt_str, str):
            raise ValueError(f"Invalid timestamp: {dt_str!r}")
        cleaned = dt_str.strip()
        if cleaned.endswith("Z") or cleaned.endswith("z"):
            cleaned = cleaned[:-1] + "+00:00"
        dt = datetime.datetime.fromisoformat(cleaned)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.timezone.utc)
        return dt

    def acquire_zone_lock(
        self,
        case_id: str,
        zone_id: str,
        slot_id: str,
        start_at: str,
        end_at: str,
    ) -> Tuple[bool, Optional[str]]:
        """
        Attempt to acquire an exclusive operational reservation for a venue zone during a time window.
        Returns (success, error_message).
        """
        with self._lock:
            try:
                req_start = self._parse_dt(start_at)
                req_end = self._parse_dt(end_at)
            except (ValueError, TypeError) as err:
                return False, f"Invalid reservation timestamp: {err}"

            if req_start >= req_end:
                return False, f"Invalid reservation window: start_at ({start_at}) must be before end_at ({end_at})."

            existing_res = self._zone_reservations.get(zone_id, [])

            for res in existing_res:
                if res["case_id"] == case_id and res["slot_id"] == slot_id:
                    continue  # Same case/slot renewal

                try:
                    e_start = self._parse_dt(res["start_at"])
                    e_end = self._parse_dt(res["end_at"])
                    # Time overlap check: start < other.end and end > other.start
                    if req_start < e_end and req_end > e_start:
                        return (
                            False,
                            f"Resource Contention: Zone '{zone_id}' is already reserved by Case '{res['case_id']}' for slot '{res['slot_id']}' between {res['start_at']} and {res['end_at']}.",
                        )
                except Exception:
                    return False, f"Resource Contention: Zone '{zone_id}' has an active conflicting lock."

            # Acquire lock
            if zone_id not in self._zone_reservations:
                self._zone_reservations[zone_id] = []

            self._zone_reservations[zone_id].append({
                "case_id": case_id,
                "slot_id": slot_id,
                "start_at": start_at,
                "end_at": end_at,
                "locked_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            })
            return True, None

    def acquire_vendor_lock(
        self,
        case_id: str,
        vendor_id: str,
        pitch_id: str,
        assigned_at: Optional[str] = None,
    ) -> Tuple[bool, Optional[str]]:
        """
        Attempt to acquire an exclusive lock on relocating a vendor or pitch.
        Returns (success, error_message).
        """
        with self._lock:
            existing = self._vendor_reservations.get(vendor_id)
            if existing and existing["case_id"] != case_id:
                return (
                    False,
                    f"Resource Contention: Vendor '{vendor_id}' is already locked by Case '{existing['case_id']}' for pitch '{existing['pitch_id']}'.",
                )
            for vid, res in self._vendor_reservations.items():
                if vid != vendor_id and res.get("pitch_id") == pitch_id and res["case_id"] != case_id:
                    return (
                        False,
                        f"Resource Contention: Pitch '{pitch_id}' is already assigned to Vendor '{vid}' by Case '{res['case_id']}'.",
                    )
            self._vendor_reservations[vendor_id] = {
                "case_id": case_id,
                "pitch_id": pitch_id,
                "assigned_at": assigned_at or datetime.datetime.now(datetime.timezone.utc).isoformat(),
            }
            return True, None

    def release_case_locks(self, case_id: str):
        """Release all zone and vendor locks held by a resolved/escalated case."""
        with self._lock:
            for zid in list(self._zone_reservations.keys()):
                self._zone_reservations[zid] = [
                    r for r in self._zone_reservations[zid] if r["case_id"] != case_id
                ]
                if not self._zone_reservations[zid]:
                    del self._zone_reservations[zid]

            vendors_to_clear = [vid for vid, r in self._vendor_reservations.items() if r["case_id"] == case_id]
            for vid in vendors_to_clear:
                del self._vendor_reservations[vid]

    def get_active_locks(self) -> Dict[str, Any]:
        """Return snapshot of all active locks."""
        with self._lock:
            return {
                "zones": {z: list(res_list) for z, res_list in self._zone_reservations.items()},
                "vendors": dict(self._vendor_reservations),
            }
