"""
Escalation Handler and Incident Brief Generator for EventRescue Maestro.
Generates structured escalation briefs and operational checklists when automated recovery cannot proceed safely.
"""

import datetime
from typing import Any, Dict, List, Optional
import uuid


class EscalationReason:
    APPROVAL_TIMEOUT = "APPROVAL_TIMEOUT"
    ACTION_PERMANENT_FAILURE = "ACTION_PERMANENT_FAILURE"
    PLAN_INFEASIBLE = "PLAN_INFEASIBLE"
    EVIDENCE_DEFICIENCY = "EVIDENCE_DEFICIENCY"
    HUMAN_REVIEWER_ESCALATED = "HUMAN_REVIEWER_ESCALATED"
    SECURITY_ANOMALY = "SECURITY_ANOMALY"


class EscalationManager:
    @staticmethod
    def create_brief(
        case_id: str,
        correlation_id: str,
        reason: str,
        severity: str,
        failed_step: str,
        details: Dict[str, Any],
        recommended_actions: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """
        Create a formal escalation brief for operations coordinators and event leads.
        """
        now_str = datetime.datetime.now(datetime.timezone.utc).isoformat()
        esc_id = f"ESC-{uuid.uuid4().hex[:10].upper()}"

        default_actions = {
            EscalationReason.APPROVAL_TIMEOUT: [
                "Contact Event Lead via direct radio channel 1.",
                "Verify whether outdoor stage requires immediate emergency shelter protocol.",
                "Review pending plan options directly in Maestro Action Center.",
            ],
            EscalationReason.ACTION_PERMANENT_FAILURE: [
                "Dispatch manual field technician to check adapter service or affected facility.",
                "Halt dependent downstream communications until manual workaround is verified.",
                "Re-evaluate resource alternatives with Operations Coordinator.",
            ],
            EscalationReason.PLAN_INFEASIBLE: [
                "Review capacity/accessibility violations with Venue Safety Officer.",
                "Consider partial relocation, session postponement, or staged crowd management.",
                "Draft custom operational override if physical conditions permit.",
            ],
            EscalationReason.SECURITY_ANOMALY: [
                "Isolate originating communications channel (SMS/web portal).",
                "Alert Event Safety Officer to potential social engineering or spoofing.",
                "Manually verify all vendor status reports via in-person zone marshals.",
            ],
        }

        actions = recommended_actions or default_actions.get(
            reason, ["Review case log and execute manual operational protocols."]
        )

        brief = {
            "escalation_id": esc_id,
            "case_id": case_id,
            "correlation_id": correlation_id,
            "timestamp": now_str,
            "reason": reason,
            "severity": severity,
            "failed_step": failed_step,
            "details": details,
            "recommended_human_actions": actions,
        }
        return brief

    @staticmethod
    def render_markdown(brief: Dict[str, Any]) -> str:
        """Format escalation brief into human-readable markdown."""
        md = [
            f"# ⚠️ OPERATIONAL ESCALATION BRIEF: {brief['escalation_id']}",
            f"**Case ID:** `{brief['case_id']}` | **Severity:** **{brief['severity']}** | **Timestamp:** `{brief['timestamp']}`",
            f"**Trigger Reason:** `{brief['reason']}` | **Failed Step:** `{brief['failed_step']}`",
            "",
            "## Incident Context & Diagnostics",
        ]
        for k, v in brief.get("details", {}).items():
            md.append(f"- **{k}:** {v}")

        md.append("")
        md.append("## Required Human Operator Actions")
        for i, act in enumerate(brief.get("recommended_human_actions", []), 1):
            md.append(f"{i}. [ ] {act}")

        return "\n".join(md)
