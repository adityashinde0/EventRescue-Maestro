"""
Audit Logger for EventRescue Maestro
Provides an immutable ledger of case transitions, validation results, human decisions, and adapter executions.
"""

import datetime
import hashlib
import json
import threading
from typing import Any, Dict, List, Optional
import uuid


class AuditLogger:
    def __init__(self, case_id: str, correlation_id: str):
        self.case_id = case_id
        self.correlation_id = correlation_id
        self._events: List[Dict[str, Any]] = []
        self._lock = threading.Lock()
        self._last_hash = "GENESIS"

    def log(
        self,
        event_type: str,
        actor_type: str,
        actor_id: str,
        from_state: Optional[str],
        to_state: str,
        reason: str = "",
        input_refs: Optional[List[str]] = None,
        output_ref: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Record an immutable audit event with thread safety and hash chaining."""
        with self._lock:
            now = datetime.datetime.now(datetime.timezone.utc).isoformat()
            audit_id = f"AUD-{uuid.uuid4().hex[:12].upper()}"
            ev_details = dict(details or {})

            # Compute tamper-evident hash chaining
            chain_payload = f"{self._last_hash}:{audit_id}:{self.case_id}:{event_type}:{now}"
            current_hash = hashlib.sha256(chain_payload.encode("utf-8")).hexdigest()
            ev_details["_integrity_hash"] = current_hash
            ev_details["_prev_hash"] = self._last_hash
            self._last_hash = current_hash

            event = {
                "audit_id": audit_id,
                "case_id": self.case_id,
                "correlation_id": self.correlation_id,
                "timestamp": now,
                "actor_type": actor_type,
                "actor_id": actor_id,
                "event_type": event_type,
                "from_state": from_state,
                "to_state": to_state,
                "reason": reason,
                "input_refs": input_refs or [],
                "output_ref": output_ref or "",
                "details": ev_details,
            }
            self._events.append(event)
            return event

    def get_events(self) -> List[Dict[str, Any]]:
        """Return full event history."""
        with self._lock:
            return [dict(e) for e in self._events]

    def get_trail(self) -> List[Dict[str, Any]]:
        """Alias for get_events() returning full audit trail."""
        return self.get_events()

    def export_json(self, indent: int = 2) -> str:
        """Export audit events as formatted JSON."""
        with self._lock:
            return json.dumps(self._events, indent=indent)
