"""
Human Approval Gate for EventRescue Maestro
Verifies human authorization, checks version lock, and enforces cryptographic payload hash integrity.
"""

import hashlib
import json
from typing import Any, Dict, List, Optional, Tuple

from src.validator import Validator


class ApprovalGate:
    def __init__(self, validator: Optional[Validator] = None):
        self.validator = validator or Validator()

    @staticmethod
    def compute_payload_hash(option: Dict[str, Any]) -> str:
        """
        Compute a canonical SHA-256 hash of an option and its actions.
        """
        canonical_str = json.dumps(option, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical_str.encode("utf-8")).hexdigest()

    def verify_approval(
        self,
        approval_decision: Dict[str, Any],
        selected_option: Dict[str, Any],
        current_plan_version: int,
    ) -> Tuple[bool, Optional[str]]:
        """
        Verify that an approval is valid, timely, and matches the exact plan version and payload hash.
        """
        # 1. Validate schema
        valid, err = self.validator.validate_schema(approval_decision, "human-approval.schema.json")
        if not valid:
            return False, f"Approval schema invalid: {err}"

        # 2. Check plan version
        dec_version = approval_decision.get("plan_version")
        if dec_version != current_plan_version:
            return (
                False,
                f"Stale approval version: approval version {dec_version} does not match current plan version {current_plan_version}.",
            )

        # 3. Check decision
        decision = approval_decision.get("decision")
        if decision != "APPROVE":
            return False, f"Decision is '{decision}', not 'APPROVE'."

        # 4. Check option ID matches
        opt_id = selected_option.get("option_id")
        dec_opt_id = approval_decision.get("selected_option_id")
        if opt_id != dec_opt_id:
            return False, f"Approval option ID '{dec_opt_id}' does not match candidate option '{opt_id}'."

        # 5. Check cryptographic payload hash
        expected_hash = self.compute_payload_hash(selected_option)
        provided_hash = approval_decision.get("payload_hash")
        if expected_hash != provided_hash:
            return (
                False,
                f"Security hash mismatch: The plan payload was modified after human approval! (Expected {expected_hash[:12]}..., got {provided_hash[:12]}...)",
            )

        # 6. Verify approved actions exist
        action_ids = {a["action_id"] for a in selected_option.get("actions", [])}
        for approved_id in approval_decision.get("approved_action_ids", []):
            if approved_id not in action_ids:
                return False, f"Approved action ID '{approved_id}' does not exist in option '{opt_id}'."

        return True, None
