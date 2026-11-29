"""
Incident Reporting and Human Review Presentation Generator for EventRescue Maestro.
Produces human-readable markdown for Action Center review and post-mortem incident documentation.
"""

from typing import Any, Dict


class IncidentReportGenerator:
    @staticmethod
    def render_review_screen(case: Any) -> str:
        """
        Generate markdown presentation for the human approval task surface (Action Center / User Task).
        """
        sub = case.submission
        summ = case.evidence_summary or {}
        plan = case.active_plan or {}

        md = [
            f"# 📋 EventRescue Maestro: Recovery Plan Review (v{case.plan_version})",
            f"**Case ID:** `{case.case_id}` | **Severity:** **{sub.get('severity')}** | **Reported:** `{sub.get('reported_at')}`",
            f"**Category:** `{sub.get('incident_category')}` | **Reported By:** {sub.get('reported_by', {}).get('name')}",
            "",
            "## 1. Incident Overview",
            f"> {sub.get('headline')}",
            f"{sub.get('description')}",
            "",
            "## 2. Evidence Synthesis (Agent Summary)",
            f"{summ.get('summary', 'No summary generated.')}",
            "",
            "### Verified Evidence Facts:",
        ]

        for f in summ.get("facts", []):
            refs = ", ".join(f.get("evidence_refs", []))
            md.append(f"- **{f.get('statement')}** *(Refs: `{refs}`, Confidence: {f.get('confidence')})*")

        if summ.get("uncertainties"):
            md.append("\n### Operational Uncertainties:")
            for u in summ.get("uncertainties", []):
                md.append(f"- ❓ **{u.get('question')}** *(Follow up with: `{u.get('needed_from')}`)*")

        safety_flags = summ.get("safety_or_accessibility_flags", [])
        if safety_flags:
            md.append("\n> [!CAUTION] Critical Safety & Accessibility Hazards Flagged:")
            for flag in safety_flags:
                md.append(f"> - 🚨 **{flag}**")

        if case.stale_evidence:
            md.append(f"\n> [!WARNING] Stale evidence records detected: `{', '.join(case.stale_evidence)}`")

        md.append("\n## 3. Proposed Recovery Options")
        for opt in plan.get("options", []):
            md.append(f"### Option `{opt.get('option_id')}`: {opt.get('title')}")
            md.append(f"**Rationale:** {opt.get('rationale')}")
            if opt.get("tradeoffs"):
                md.append("**Trade-offs:**")
                for t in opt.get("tradeoffs", []):
                    md.append(f"  - ⚖️ {t}")
            if opt.get("assumptions"):
                md.append("**Assumptions:**")
                for a in opt.get("assumptions", []):
                    md.append(f"  - 📌 {a}")

            md.append("\n**Ordered Action Sequence (DAG):**")
            for act in opt.get("actions", []):
                deps = f"*(Depends on: `{', '.join(act.get('depends_on'))}`)*" if act.get("depends_on") else "*(Initial Step)*"
                risks = f"⚠️ `{' | '.join(act.get('risk_flags'))}`" if act.get("risk_flags") else ""
                md.append(f"1. `{act.get('action_id')}` **[{act.get('action_type')}]** -> `{act.get('target_id')}`: {act.get('description')} {deps} {risks}")

        md.append("\n---")
        md.append("## 4. Human Decision Controls")
        md.append("- [ ] **APPROVE**: Authorize execution of selected option payload.")
        md.append("- [ ] **EDIT_AND_RESUBMIT**: Modify actions or targets (bumps plan version and revalidates).")
        md.append("- [ ] **REQUEST_INFORMATION**: Request on-the-ground clarification from zone marshals.")
        md.append("- [ ] **REJECT**: Decline recovery plan and retain current event disposition.")
        md.append("- [ ] **ESCALATE**: Transfer case immediately to Safety Director / Incident Commander.")

        return "\n".join(md)

    @staticmethod
    def render_post_mortem_report(case: Any) -> str:
        """
        Generate comprehensive post-incident summary and audit documentation.
        """
        sub = case.submission
        dec = case.approval_decision or {}
        audit_events = case.audit_logger.get_events()

        md = [
            f"# 📜 Incident Recovery Post-Mortem: {case.case_id}",
            f"**Event ID:** `{sub.get('event_id')}` | **Final Case State:** **`{case.state}`**",
            f"**Correlation ID:** `{case.correlation_id}` | **Plan Version:** `{case.plan_version}`",
            "",
            "## 1. Executive Summary",
            f"- **Incident:** {sub.get('headline')}",
            f"- **Severity:** `{sub.get('severity')}`",
            f"- **Initial Submission:** `{sub.get('reported_at')}` by {sub.get('reported_by', {}).get('name')}",
            f"- **Reviewer Authorization:** {dec.get('decision', 'N/A')} by {dec.get('reviewer_name', 'N/A')} ({dec.get('reviewer_role', 'N/A')})",
            f"- **Payload Hash Lock:** `{dec.get('payload_hash', 'N/A')[:24]}...`" if dec.get('payload_hash') else "- **Payload Hash Lock:** `None`",
            "",
            "## 2. Action Execution Audit Matrix",
            "| Action ID | Action Type | Target | Adapter | Attempts | Status | Outcome Details |",
            "|---|---|---|---|---|---|---|",
        ]

        for res in case.execution_results:
            act_id = res.get("action_id")
            adapter = res.get("mock_adapter_name")
            status = res.get("status")
            attempts = res.get("attempt_number")
            err = (res.get("error_details") or {}).get("message")
            outcome = err if err else "Completed successfully"
            action_type = res.get("action_type") or res.get("response_payload", {}).get("action_type") or "ACTION"
            target_id = res.get("target_id") or res.get("response_payload", {}).get("target_id") or "N/A"
            md.append(f"| `{act_id}` | `{action_type}` | `{target_id}` | `{adapter}` | {attempts} | **{status}** | {outcome} |")

        md.append("")
        md.append("## 3. Timeline of Audit Events")
        md.append("| Timestamp (UTC) | Event Type | Actor | From State | To State | Reason |")
        md.append("|---|---|---|---|---|---|")
        for ev in audit_events:
            ts = (ev.get("timestamp") or "")[:19]
            ev_type = ev.get("event_type")
            actor = f"{ev.get('actor_type')}:{ev.get('actor_id')}"
            f_st = ev.get("from_state") or "-"
            t_st = ev.get("to_state")
            reason = ev.get("reason")
            md.append(f"| `{ts}` | `{ev_type}` | `{actor}` | `{f_st}` | `{t_st}` | {reason} |")

        return "\n".join(md)
