"""
Audit Logger for EventRescue Maestro
Provides an immutable ledger of case transitions, validation results, human decisions, and adapter executions.
"""

import datetime
import json
import uuid
from typing import Any, Dict, List, Optional


class AuditLogger:
    def __init__(self, case_id: str, correlation_id: str):
        self.case_id = case_id
        self.correlation_id = correlation_id
        self._events: List[Dict[str, Any]] = []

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
        """Record an audit event."""
        now = datetime.datetime.now(datetime.timezone.utc).isoformat()
        audit_id = f"AUD-{uuid.uuid4().hex[:12].upper()}"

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
            "details": details or {},
        }
        self._events.append(event)
        return event

    def get_events(self) -> List[Dict[str, Any]]:
        """Return full event history."""
        return list(self._events)

    def export_json(self, indent: int = 2) -> str:
        """Export audit events as formatted JSON."""
        return json.dumps(self._events, indent=indent)
