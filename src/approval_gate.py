"""
Human Approval Gate for EventRescue Maestro
Verifies human authorization, checks version lock, and enforces cryptographic payload hash integrity.
"""

import hashlib
import hmac
import json
import os
import secrets
from typing import Any, Dict, Optional, Tuple

from src.validator import Validator


class ApprovalGate:
    _ephemeral_default_secret = secrets.token_hex(32)

    def __init__(
        self,
        validator: Optional[Validator] = None,
        signing_secret: Optional[str] = None,
        require_hmac: bool = False,
    ):
        self.validator = validator or Validator()
        self.signing_secret = signing_secret or os.getenv("EVENTRESCUE_HMAC_SECRET", self._ephemeral_default_secret)
        self.require_hmac = require_hmac or (os.getenv("EVENTRESCUE_REQUIRE_HMAC", "false").lower() in ("true", "1"))

    @staticmethod
    def compute_payload_hash(option: Dict[str, Any]) -> str:
        """
        Compute a canonical SHA-256 hash of an option and its actions.
        """
        canonical_str = json.dumps(option, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical_str.encode("utf-8")).hexdigest()

    @classmethod
    def compute_hmac_signature(
        cls,
        payload_hash: str,
        reviewer_name: str,
        secret_key: Optional[str] = None,
    ) -> str:
        """
        Compute HMAC-SHA256 signature for non-repudiation binding reviewer identity to payload hash (Item 4.4).
        """
        secret_str = secret_key or os.getenv("EVENTRESCUE_HMAC_SECRET", cls._ephemeral_default_secret)
        secret = secret_str.encode("utf-8")
        msg = f"{reviewer_name}:{payload_hash}".encode("utf-8")
        return hmac.new(secret, msg, hashlib.sha256).hexdigest()

    def verify_approval(
        self,
        approval_decision: Dict[str, Any],
        selected_option: Dict[str, Any],
        current_plan_version: int,
        secret_key: Optional[str] = None,
        expected_case_id: Optional[str] = None,
    ) -> Tuple[bool, Optional[str]]:
        """
        Verify that an approval is valid, timely, and matches the exact plan version and payload hash.
        Optionally enforces cryptographic HMAC signature for non-repudiation.
        """
        # 1. Validate schema
        valid, err = self.validator.validate_schema(approval_decision, "human-approval.schema.json")
        if not valid:
            return False, f"Approval schema invalid: {err}"

        # 2. Check case ID if expected_case_id is provided
        if expected_case_id and approval_decision.get("case_id") != expected_case_id:
            return (
                False,
                f"Case ID mismatch: approval case_id '{approval_decision.get('case_id')}' does not match expected '{expected_case_id}'.",
            )

        # 3. Check plan version
        dec_version = approval_decision.get("plan_version")
        if dec_version != current_plan_version:
            return (
                False,
                f"Stale approval version: approval version {dec_version} does not match current plan version {current_plan_version}.",
            )

        # 4. Check decision
        decision = approval_decision.get("decision")
        if decision != "APPROVE":
            return False, f"Decision is '{decision}', not 'APPROVE'."

        # 5. Check option ID matches
        opt_id = selected_option.get("option_id")
        dec_opt_id = approval_decision.get("selected_option_id")
        if opt_id != dec_opt_id:
            return False, f"Approval option ID '{dec_opt_id}' does not match candidate option '{opt_id}'."

        # 6. Check cryptographic payload hash with constant-time comparison to prevent timing attacks
        expected_hash = self.compute_payload_hash(selected_option)
        provided_hash = approval_decision.get("payload_hash", "")
        if not hmac.compare_digest(expected_hash, str(provided_hash)):
            return (
                False,
                f"Security hash mismatch: The plan payload was modified after human approval! (Expected {expected_hash[:12]}..., got {str(provided_hash)[:12]}...)",
            )

        # 7. Check HMAC signature for non-repudiation if provided or required
        if "hmac_signature" in approval_decision or getattr(self, "require_hmac", False):
            if "hmac_signature" not in approval_decision:
                return (
                    False,
                    "Non-repudiation HMAC missing: Approval decision must include hmac_signature when HMAC is required.",
                )
            secret = secret_key or self.signing_secret
            expected_sig = self.compute_hmac_signature(
                payload_hash=expected_hash,
                reviewer_name=approval_decision.get("reviewer_name", ""),
                secret_key=secret,
            )
            if not hmac.compare_digest(str(approval_decision["hmac_signature"]), expected_sig):
                return (
                    False,
                    "Non-repudiation HMAC mismatch: The approval signature does not authenticate the reviewer identity.",
                )

        # 8. Verify approved actions exist
        action_ids = {a["action_id"] for a in selected_option.get("actions", [])}
        for approved_id in approval_decision.get("approved_action_ids", []):
            if approved_id not in action_ids:
                return False, f"Approved action ID '{approved_id}' does not exist in option '{opt_id}'."

        return True, None
