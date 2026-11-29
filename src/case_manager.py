"""
Case Manager and Deterministic Orchestration Engine for EventRescue Maestro.
Coordinates state transitions, enrichment, validation, approval, and execution.
"""

import datetime
import json
from pathlib import Path
import re
import threading
from typing import Any, Dict, List, Optional, Tuple
import uuid

from src.agents.evidence_summarizer import EvidenceSummarizerAgent
from src.agents.llm_client import get_default_llm_invoker
from src.agents.recovery_planner import RecoveryPlannerAgent
from src.approval_gate import ApprovalGate
from src.audit_logger import AuditLogger
from src.escalation import EscalationManager, EscalationReason
from src.incident_report import IncidentReportGenerator
from src.mock_adapters import MockActionEngine
from src.resource_lock_manager import ResourceLockManager
from src.validator import Validator

DATA_DIR = Path(__file__).resolve().parent.parent / "synthetic-data"


class Case:
    def __init__(self, case_id: str, correlation_id: str, submission: Dict[str, Any]):
        self.case_id = case_id
        self.correlation_id = correlation_id
        self.submission = submission
        self.state = "Received"
        self.plan_version = 1
        self.event_context: Dict[str, Any] = {}
        self.evidence_records: Dict[str, Any] = {}
        self.evidence_summary: Optional[Dict[str, Any]] = None
        self.active_plan: Optional[Dict[str, Any]] = None
        self.approval_decision: Optional[Dict[str, Any]] = None
        self.execution_results: List[Dict[str, Any]] = []
        self.audit_logger = AuditLogger(case_id, correlation_id)
        self.stale_evidence: List[str] = []
        self.feasibility_violations: List[Dict[str, Any]] = []
        self.escalation_brief: Optional[Dict[str, Any]] = None


class CaseManager:
    def __init__(self, data_dir: Optional[Path] = None):
        self.data_dir = data_dir or DATA_DIR
        self.validator = Validator(data_dir=self.data_dir)
        self.approval_gate = ApprovalGate(self.validator)
        self.action_engine = MockActionEngine()
        self.evidence_agent = EvidenceSummarizerAgent(self.validator)
        self.planner_agent = RecoveryPlannerAgent(self.validator)
        self.lock_manager = ResourceLockManager()
        self.cases: Dict[str, Case] = {}
        self._dedup_map: Dict[str, str] = {}  # Maps submission_id -> case_id
        self._lock = threading.Lock()

    def ingest_incident(self, submission: Dict[str, Any]) -> Tuple[bool, Optional[Case], Optional[str]]:
        """
        Step 1 & 2: Ingest and normalize incident submission.
        Includes deduplication check (E-11).
        """
        sub_id = submission.get("submission_id")
        event_id = submission.get("event_id", "")
        norm_hl = re.sub(r'[^a-zA-Z0-9]', '', (submission.get("headline") or "")).lower()
        semantic_fingerprint = f"{event_id}:{norm_hl}" if (event_id and norm_hl) else None

        with self._lock:
            if sub_id and sub_id in self._dedup_map:
                existing_case_id = self._dedup_map[sub_id]
                return True, self.cases[existing_case_id], f"Duplicate submission detected. Linked to existing {existing_case_id}"

            if semantic_fingerprint and semantic_fingerprint in self._dedup_map:
                existing_case_id = self._dedup_map[semantic_fingerprint]
                return True, self.cases[existing_case_id], f"Duplicate incident fingerprint detected. Linked to existing {existing_case_id}"

            # Validate schema
            valid, err = self.validator.validate_schema(submission, "incident-submission.schema.json")
            if not valid:
                return False, None, err

            case_id = f"CASE-{submission.get('event_id', 'EVT')[4:]}-{uuid.uuid4().hex[:6].upper()}"
            corr_id = f"CORR-{uuid.uuid4().hex[:10].upper()}"
            case = Case(case_id, corr_id, submission)
            self.cases[case_id] = case
            if sub_id:
                self._dedup_map[sub_id] = case_id
            if semantic_fingerprint:
                self._dedup_map[semantic_fingerprint] = case_id

        case.audit_logger.log(
            event_type="CASE_CREATED",
            actor_type="SYSTEM",
            actor_id="ORCHESTRATOR",
            from_state=None,
            to_state="Received",
            reason="Incident submitted and normalized",
            details={"submission_id": sub_id, "headline": submission.get("headline")},
        )
        return True, case, None

    def enrich_and_validate(
        self,
        case: Case,
        max_evidence_age_hours: float = 24.0,
        reference_time: Optional[datetime.datetime] = None,
    ) -> Tuple[bool, Optional[str]]:
        """
        Step 3 & 4: Load event context from synthetic fixtures and validate evidence freshness.
        """
        old_state = case.state

        # Load events, zones, schedule, vendors
        with open(self.data_dir / "events.json", "r", encoding="utf-8") as f:
            events = {e["event_id"]: e for e in json.load(f)}
        with open(self.data_dir / "venue_zones.json", "r", encoding="utf-8") as f:
            zones = {z["zone_id"]: z for z in json.load(f)}
        with open(self.data_dir / "schedule.json", "r", encoding="utf-8") as f:
            schedule = {s["schedule_item_id"]: s for s in json.load(f)}
        with open(self.data_dir / "vendors.json", "r", encoding="utf-8") as f:
            vendors = {v["vendor_id"]: v for v in json.load(f)}

        target_event_id = case.submission.get("event_id")
        if target_event_id not in events:
            case.state = "NeedsInformation"
            case.audit_logger.log(
                event_type="VALIDATION_FAILED",
                actor_type="SYSTEM",
                actor_id="ORCHESTRATOR",
                from_state=old_state,
                to_state=case.state,
                reason=f"Event ID {target_event_id} not found in database",
            )
            return False, f"Event {target_event_id} not found"

        case.event_context = {
            "event": events[target_event_id],
            "venue_zones": zones,
            "schedule": schedule,
            "vendors": vendors,
        }
        case.state = "Enriched"
        case.audit_logger.log(
            event_type="CONTEXT_ENRICHED",
            actor_type="SYSTEM",
            actor_id="ORCHESTRATOR",
            from_state=old_state,
            to_state="Enriched",
            reason="Loaded event, zones, schedule, and vendor entities",
            input_refs=[target_event_id],
        )

        # Load and check cited evidence
        evidence_dir = self.data_dir / "evidence"
        stale_list = []
        eff_ref_time = reference_time
        if eff_ref_time is None and case.submission.get("reported_at"):
            try:
                rep_at = case.submission["reported_at"].strip()
                if rep_at.endswith("Z") or rep_at.endswith("z"):
                    rep_at = rep_at[:-1] + "+00:00"
                eff_ref_time = datetime.datetime.fromisoformat(rep_at)
            except Exception:
                eff_ref_time = None

        for eref in case.submission.get("evidence_refs", []):
            safe_eref = Path(eref).name
            efile = (evidence_dir / f"{safe_eref}.json").resolve()
            if not efile.is_relative_to(evidence_dir.resolve()) or not efile.exists():
                case.state = "NeedsInformation"
                case.audit_logger.log(
                    event_type="VALIDATION_FAILED",
                    actor_type="SYSTEM",
                    actor_id="ORCHESTRATOR",
                    from_state="Enriched",
                    to_state="NeedsInformation",
                    reason=f"Evidence file not found: {eref}",
                    details={"missing_evidence_ref": eref},
                )
                return False, f"Evidence file not found: {eref}"

            with open(efile, "r", encoding="utf-8") as f:
                edata = json.load(f)
                case.evidence_records[eref] = edata
                is_fresh, msg = self.validator.check_evidence_freshness(
                    edata, max_age_hours=max_evidence_age_hours, reference_time=eff_ref_time
                )
                if not is_fresh:
                    stale_list.append(eref)

        case.stale_evidence = stale_list
        if stale_list:
            case.state = "NeedsInformation"
            case.audit_logger.log(
                event_type="VALIDATION_FAILED",
                actor_type="SYSTEM",
                actor_id="ORCHESTRATOR",
                from_state="Enriched",
                to_state="NeedsInformation",
                reason=f"Stale evidence detected: {len(stale_list)} item(s) exceed freshness limits; routing to NeedsInformation",
                details={"stale_evidence_count": len(stale_list), "stale_refs": stale_list},
            )
            return True, None

        case.state = "Validated"
        case.audit_logger.log(
            event_type="VALIDATION_PASSED",
            actor_type="SYSTEM",
            actor_id="ORCHESTRATOR",
            from_state="Enriched",
            to_state="Validated",
            reason="All evidence loaded and verified",
            details={"stale_evidence_count": 0, "stale_refs": []},
        )
        return True, None

    def run_evidence_summarizer(
        self,
        case: Case,
        llm_invoker: Optional[Any] = None,
    ) -> Tuple[bool, Optional[Dict[str, Any]], Optional[str]]:
        """
        Step 5: Invoke Evidence Summarizer Agent to produce a structured factual synthesis.
        """
        if case.state == "NeedsInformation":
            return False, None, "Cannot summarize case in 'NeedsInformation' state: fresh telemetry required."

        if llm_invoker is None:
            llm_invoker = get_default_llm_invoker()

        old_state = case.state
        ok, summary, err = self.evidence_agent.run(
            case_id=case.case_id,
            submission=case.submission,
            evidence_records=case.evidence_records,
            llm_invoker=llm_invoker,
        )

        if not ok:
            case.audit_logger.log(
                event_type="VALIDATION_FAILED",
                actor_type="AGENT",
                actor_id="EVIDENCE_SUMMARIZER",
                from_state=old_state,
                to_state=old_state,
                reason=f"Evidence summarization failed: {err}",
            )
            return False, None, err

        case.evidence_summary = summary
        case.state = "Analyzed"
        case.audit_logger.log(
            event_type="EVIDENCE_SUMMARIZED",
            actor_type="AGENT",
            actor_id="EVIDENCE_SUMMARIZER",
            from_state=old_state,
            to_state="Analyzed",
            reason=f"Summarized {len(summary.get('facts', []))} facts across {len(summary.get('affected_entity_ids', []))} affected entities",
            output_ref="evidence_summary",
            details=summary,
        )
        return True, summary, None

    def run_recovery_planner(
        self,
        case: Case,
        llm_invoker: Optional[Any] = None,
    ) -> Tuple[bool, Optional[Dict[str, Any]], Optional[str]]:
        """
        Step 6 & 7: Invoke Recovery Planner Agent and automatically run feasibility checks.
        """
        if llm_invoker is None:
            llm_invoker = get_default_llm_invoker()

        if not case.evidence_summary:
            # If summarizer wasn't run, run it first
            ok, _, err = self.run_evidence_summarizer(case, llm_invoker=llm_invoker)
            if not ok:
                return False, None, f"Cannot plan without evidence summary: {err}"

        old_state = case.state
        ok, plan, err = self.planner_agent.run(
            case_id=case.case_id,
            plan_version=case.plan_version,
            evidence_summary=case.evidence_summary,
            event_context=case.event_context,
            llm_invoker=llm_invoker,
        )

        if not ok:
            case.audit_logger.log(
                event_type="FEASIBILITY_CHECK_FAILED",
                actor_type="AGENT",
                actor_id="RECOVERY_PLANNER",
                from_state=old_state,
                to_state=old_state,
                reason=f"Recovery planning failed: {err}",
            )
            return False, None, err

        case.audit_logger.log(
            event_type="OPTIONS_GENERATED",
            actor_type="AGENT",
            actor_id="RECOVERY_PLANNER",
            from_state=old_state,
            to_state=old_state,
            reason=f"Generated {len(plan.get('options', []))} candidate recovery option(s)",
            output_ref="active_plan",
            details={"options_count": len(plan.get("options", []))},
        )

        # Automatically check feasibility against deterministic gates
        passed, violations = self.check_plan_feasibility(case, plan)
        if not passed:
            return False, plan, f"Feasibility gate rejected plan with {len(violations)} violations"

        return True, plan, None

    def check_plan_feasibility(self, case: Case, plan: Dict[str, Any]) -> Tuple[bool, List[Dict[str, Any]]]:
        """
        Step 8: Deterministic feasibility gate (capacity, accessibility, DAG).
        """
        old_state = case.state

        # Validate schema
        valid, err = self.validator.validate_schema(plan, "recovery-plan.schema.json")
        if not valid:
            case.audit_logger.log(
                event_type="FEASIBILITY_CHECK_FAILED",
                actor_type="SYSTEM",
                actor_id="FEASIBILITY_GATE",
                from_state=old_state,
                to_state=old_state,
                reason=f"Plan schema invalid: {err}",
            )
            return False, [{"blocking_rule": "INVALID_SCHEMA", "details": err}]

        passed, violations = self.validator.validate_plan_feasibility(
            plan=plan,
            venue_zones=case.event_context["venue_zones"],
            schedule_items=case.event_context["schedule"],
            vendors=case.event_context.get("vendors"),
        )

        case.active_plan = plan
        case.feasibility_violations = violations

        if passed:
            case.state = "PlanReady"
            case.audit_logger.log(
                event_type="FEASIBILITY_CHECK_PASSED",
                actor_type="SYSTEM",
                actor_id="FEASIBILITY_GATE",
                from_state=old_state,
                to_state="PlanReady",
                reason="All options meet capacity, accessibility, and DAG dependency requirements",
            )
            return True, []
        else:
            case.audit_logger.log(
                event_type="FEASIBILITY_CHECK_FAILED",
                actor_type="SYSTEM",
                actor_id="FEASIBILITY_GATE",
                from_state=old_state,
                to_state=old_state,
                reason=f"Feasibility gate blocked {len(violations)} rule violations",
                details={"violations": violations},
            )
            return False, violations

    def authorize_and_approve(
        self,
        case: Case,
        approval_decision: Dict[str, Any],
    ) -> Tuple[bool, Optional[str]]:
        """
        Step 9 & 10: Human approval gate verification with version, hash, FSM state, and resource locks.
        """
        if not case.active_plan:
            return False, "No active plan found for this case"

        # Item 4.2: FSM Transition Guard
        ALLOWED_APPROVAL_PRE_STATES = {"PlanReady", "AwaitingApproval"}
        if case.state not in ALLOWED_APPROVAL_PRE_STATES:
            return False, f"Invalid state transition: Cannot approve case in '{case.state}' state"

        old_state = case.state
        selected_opt_id = approval_decision.get("selected_option_id")
        matching_opt = next(
            (o for o in case.active_plan.get("options", []) if o.get("option_id") == selected_opt_id),
            None,
        )
        if not matching_opt:
            return False, f"Selected option '{selected_opt_id}' not found in plan"

        if approval_decision.get("case_id") and approval_decision.get("case_id") != case.case_id:
            return False, f"Approval case_id '{approval_decision.get('case_id')}' does not match case '{case.case_id}'"

        case.state = "AwaitingApproval"
        is_valid, err = self.approval_gate.verify_approval(
            approval_decision=approval_decision,
            selected_option=matching_opt,
            current_plan_version=case.plan_version,
            expected_case_id=case.case_id,
        )

        if not is_valid:
            case.audit_logger.log(
                event_type="APPROVAL_DECIDED",
                actor_type="HUMAN",
                actor_id=approval_decision.get("reviewer_name", "UNKNOWN"),
                from_state=old_state,
                to_state=case.state,
                reason=f"Approval verification rejected: {err}",
                details={"decision": approval_decision.get("decision"), "error": err},
            )
            return False, err

        # Item 4.1: Concurrency Resource Lock Acquisition
        approved_actions = approval_decision.get("approved_action_ids", [])
        acquired_lock = False
        for act in matching_opt.get("actions", []):
            if act.get("action_id") in approved_actions:
                if act.get("action_type") == "MOVE_SCHEDULE_ITEM":
                    pld = act.get("proposed_payload", {})
                    zid = pld.get("to_zone_id") or pld.get("new_zone_id")
                    sid = pld.get("schedule_item_id") or act.get("target_id")
                    if zid and sid:
                        start_at = "2026-11-21T15:00:00+05:30"
                        end_at = "2026-11-21T17:30:00+05:30"
                        if case.event_context and "schedule" in case.event_context:
                            sched_data = case.event_context["schedule"]
                            slot = None
                            if isinstance(sched_data, dict):
                                if sid in sched_data and isinstance(sched_data[sid], dict):
                                    slot = sched_data[sid]
                                else:
                                    for item in sched_data.get("schedule_items", []):
                                        if isinstance(item, dict) and item.get("schedule_item_id") == sid:
                                            slot = item
                                            break
                            elif isinstance(sched_data, list):
                                for item in sched_data:
                                    if isinstance(item, dict) and item.get("schedule_item_id") == sid:
                                        slot = item
                                        break
                            if slot:
                                start_at = slot.get("start_at", start_at)
                                end_at = slot.get("end_at", end_at)
                        ok_lock, lock_err = self.lock_manager.acquire_zone_lock(
                            case_id=case.case_id,
                            zone_id=zid,
                            slot_id=sid,
                            start_at=start_at,
                            end_at=end_at,
                        )
                        if not ok_lock:
                            if acquired_lock:
                                self.lock_manager.release_case_locks(case.case_id)
                            case.audit_logger.log(
                                event_type="RESOURCE_LOCK_REJECTED",
                                actor_type="SYSTEM",
                                actor_id="RESOURCE_LOCK_MANAGER",
                                from_state="AwaitingApproval",
                                to_state="AwaitingApproval",
                                reason=f"Resource lock acquisition failed: {lock_err}",
                                details={"error": lock_err, "zone_id": zid, "slot_id": sid},
                            )
                            return False, f"Resource Contention: {lock_err}"
                        acquired_lock = True
                elif act.get("action_type") == "RELOCATE_VENDOR":
                    pld = act.get("proposed_payload", {})
                    vid = pld.get("vendor_id") or act.get("target_id")
                    pitch_id = pld.get("to_pitch_id") or pld.get("target_pitch_id") or "PITCH-RELOCATED"
                    if vid:
                        ok_lock, lock_err = self.lock_manager.acquire_vendor_lock(
                            case_id=case.case_id,
                            vendor_id=vid,
                            pitch_id=pitch_id,
                        )
                        if not ok_lock:
                            if acquired_lock:
                                self.lock_manager.release_case_locks(case.case_id)
                            case.audit_logger.log(
                                event_type="RESOURCE_LOCK_REJECTED",
                                actor_type="SYSTEM",
                                actor_id="RESOURCE_LOCK_MANAGER",
                                from_state="AwaitingApproval",
                                to_state="AwaitingApproval",
                                reason=f"Vendor resource lock failed: {lock_err}",
                                details={"error": lock_err, "vendor_id": vid, "pitch_id": pitch_id},
                            )
                            return False, f"Vendor resource contention: {lock_err}"
                        acquired_lock = True

        case.approval_decision = approval_decision
        case.state = "Approved"
        case.audit_logger.log(
            event_type="APPROVAL_DECIDED",
            actor_type="HUMAN",
            actor_id=approval_decision.get("reviewer_name", "EVENT_LEAD"),
            from_state="AwaitingApproval",
            to_state="Approved",
            reason=f"Option {selected_opt_id} authorized for execution",
            details={"approved_actions": approved_actions},
        )
        return True, None

    def execute_plan(self, case: Case) -> Tuple[bool, List[Dict[str, Any]]]:
        """
        Step 11 & 12: Execute approved actions through mock action adapters in DAG order.
        """
        if case.state != "Approved":
            raise ValueError(f"Cannot execute plan in state '{case.state}'. Case must be 'Approved'.")

        selected_opt_id = case.approval_decision["selected_option_id"]
        matching_opt = next(
            o for o in case.active_plan["options"] if o["option_id"] == selected_opt_id
        )

        approved_ids = set(case.approval_decision.get("approved_action_ids", []))
        actions_to_run = [a for a in matching_opt["actions"] if a["action_id"] in approved_ids]

        case.state = "Executing"
        case.audit_logger.log(
            event_type="ACTION_DISPATCHED",
            actor_type="SYSTEM",
            actor_id="ORCHESTRATOR",
            from_state="Approved",
            to_state="Executing",
            reason=f"Dispatching {len(actions_to_run)} approved action(s) to execution engine",
            details={
                "selected_option_id": selected_opt_id,
                "approved_action_ids": [a["action_id"] for a in actions_to_run],
            },
        )

        # Item 4.3: Validate DAG Dependency Closure
        for act in actions_to_run:
            missing_deps = [d for d in act.get("depends_on", []) if d not in approved_ids]
            if missing_deps:
                case.state = "Escalated"
                err_msg = f"DAG dependency closure violation: Action '{act['action_id']}' requires unapproved prerequisite(s) {missing_deps}"
                case.audit_logger.log(
                    event_type="DAG_DEPENDENCY_VIOLATION",
                    actor_type="SYSTEM",
                    actor_id="ORCHESTRATOR",
                    from_state="Executing",
                    to_state="Escalated",
                    reason=err_msg,
                    details={"action_id": act["action_id"], "missing_deps": missing_deps},
                )
                self.lock_manager.release_case_locks(case.case_id)
                raise ValueError(err_msg)

        def audit_cb(event_type: str, actor_type: str, actor_id: str, reason: str, details: Dict[str, Any]):
            case.audit_logger.log(
                event_type=event_type,
                actor_type=actor_type,
                actor_id=actor_id,
                from_state=case.state,
                to_state=case.state,
                reason=reason,
                details=details,
            )

        all_success, results = self.action_engine.execute_plan(
            actions=actions_to_run,
            case_id=case.case_id,
            plan_version=case.plan_version,
            audit_callback=audit_cb,
        )

        case.execution_results = results
        old_state = case.state

        # Release resource locks upon completing execution (Item 4.1)
        self.lock_manager.release_case_locks(case.case_id)

        if all_success:
            case.state = "Resolved"
            case.audit_logger.log(
                event_type="CASE_RESOLVED",
                actor_type="SYSTEM",
                actor_id="ORCHESTRATOR",
                from_state=old_state,
                to_state="Resolved",
                reason="All approved recovery actions completed successfully",
                details={"executed_actions_count": len(results)},
            )
        else:
            # Check if any action was permanent failure
            has_permanent_fail = any(r["status"] == "PERMANENT_FAILURE" for r in results)
            if has_permanent_fail:
                case.state = "Escalated"
                case.audit_logger.log(
                    event_type="CASE_ESCALATED",
                    actor_type="SYSTEM",
                    actor_id="ORCHESTRATOR",
                    from_state=old_state,
                    to_state="Escalated",
                    reason="Downstream action failed permanently; escalated for manual operational intervention",
                    details={"results": results},
                )
            else:
                case.state = "PartiallyResolved"
                case.audit_logger.log(
                    event_type="CASE_PARTIALLY_RESOLVED",
                    actor_type="SYSTEM",
                    actor_id="ORCHESTRATOR",
                    from_state=old_state,
                    to_state="PartiallyResolved",
                    reason="Execution completed with partial action resolution and skipped downstream dependencies",
                    details={"results": results},
                )

        return all_success, results

    def generate_incident_summary(self, case: Case) -> Dict[str, Any]:
        """
        Step 13: Generate a comprehensive final audit summary.
        """
        completed = [r["action_id"] for r in case.execution_results if r["status"] == "SUCCESS"]
        failed = [r["action_id"] for r in case.execution_results if r["status"] == "PERMANENT_FAILURE"]
        skipped = [r["action_id"] for r in case.execution_results if r["status"] == "SKIPPED_UPSTREAM_FAILED"]

        return {
            "case_id": case.case_id,
            "correlation_id": case.correlation_id,
            "final_state": case.state,
            "plan_version": case.plan_version,
            "selected_option_id": case.approval_decision.get("selected_option_id") if case.approval_decision else None,
            "reviewer": case.approval_decision.get("reviewer_name") if case.approval_decision else None,
            "completed_actions": completed,
            "failed_actions": failed,
            "skipped_actions": skipped,
            "total_audit_events": len(case.audit_logger.get_events()),
            "stale_evidence_warnings": case.stale_evidence,
        }

    def edit_and_resubmit_plan(
        self,
        case: Case,
        updated_plan: Dict[str, Any],
        reviewer_comments: str = "Plan edited by operator; resubmitted for revalidation.",
    ) -> Tuple[bool, Optional[str]]:
        """
        Step 9 (Branch): Human edits the plan. Bumps plan_version, invalidates prior approval, releases locks, and revalidates feasibility.
        """
        old_state = case.state
        self.lock_manager.release_case_locks(case.case_id)
        case.plan_version += 1
        candidate_plan = json.loads(json.dumps(updated_plan))
        candidate_plan["plan_version"] = case.plan_version
        case.approval_decision = None  # Invalidate prior approval
        case.state = "Analyzed"

        case.audit_logger.log(
            event_type="APPROVAL_DECIDED",
            actor_type="HUMAN",
            actor_id="OPERATIONS_REVIEWER",
            from_state=old_state,
            to_state="Analyzed",
            reason=f"Plan edited; bumped to version {case.plan_version}. Previous approvals invalidated.",
            details={"decision": "EDIT_AND_RESUBMIT", "new_version": case.plan_version, "comments": reviewer_comments},
        )

        passed, violations = self.check_plan_feasibility(case, candidate_plan)
        if not passed:
            return False, f"Edited plan failed feasibility with {len(violations)} violations."

        return True, None

    def request_information(
        self,
        case: Case,
        reviewer_name: str = "OPERATIONS_REVIEWER",
        reason: str = "Additional field verification requested before approval.",
    ) -> Tuple[bool, str]:
        """
        Step 9 (Branch): Reviewer selects REQUEST_INFORMATION; pauses approval and releases locks.
        """
        old_state = case.state
        self.lock_manager.release_case_locks(case.case_id)
        case.approval_decision = None
        case.state = "NeedsInformation"
        case.audit_logger.log(
            event_type="INFORMATION_REQUESTED",
            actor_type="HUMAN",
            actor_id=reviewer_name,
            from_state=old_state,
            to_state="NeedsInformation",
            reason=reason,
            details={"decision": "REQUEST_INFORMATION", "plan_version": case.plan_version},
        )
        return True, reason

    def reject_case(
        self,
        case: Case,
        reviewer_name: str = "EVENT_LEAD",
        reason: str = "Recovery plan rejected by reviewer; no actions dispatched.",
    ) -> Tuple[bool, str]:
        """
        Step 9 (Branch): Reviewer selects REJECT; closes plan without execution and releases locks.
        """
        old_state = case.state
        self.lock_manager.release_case_locks(case.case_id)
        case.approval_decision = None
        case.state = "Rejected"
        case.audit_logger.log(
            event_type="CASE_REJECTED",
            actor_type="HUMAN",
            actor_id=reviewer_name,
            from_state=old_state,
            to_state="Rejected",
            reason=reason,
            details={"decision": "REJECT", "plan_version": case.plan_version},
        )
        return True, reason

    def handle_approval_timeout(
        self,
        case: Case,
        timeout_seconds: int = 900,
    ) -> Dict[str, Any]:
        """
        Scenario E-10: Reviewer approval times out.
        Transitions state to Escalated; prevents unapproved action execution.
        """
        old_state = case.state
        case.state = "Escalated"
        self.lock_manager.release_case_locks(case.case_id)

        brief = EscalationManager.create_brief(
            case_id=case.case_id,
            correlation_id=case.correlation_id,
            reason=EscalationReason.APPROVAL_TIMEOUT,
            severity=case.submission.get("severity", "HIGH"),
            failed_step="HUMAN_APPROVAL_GATE",
            details={
                "timeout_seconds": timeout_seconds,
                "pending_option_id": case.active_plan.get("recommended_option_id") if case.active_plan else None,
                "message": f"Reviewer approval window ({timeout_seconds}s) exceeded without decision.",
            },
        )
        case.escalation_brief = brief

        case.audit_logger.log(
            event_type="CASE_ESCALATED",
            actor_type="SYSTEM",
            actor_id="ORCHESTRATOR",
            from_state=old_state,
            to_state="Escalated",
            reason=f"Approval task timed out after {timeout_seconds}s. Safe operational escalation triggered.",
            details=brief,
        )
        return brief

    def escalate_case(
        self,
        case: Case,
        reason: str,
        failed_step: str,
        details: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Formal escalation path for failures, capacity/access deadlocks, or manual escalation requests.
        """
        old_state = case.state
        case.state = "Escalated"
        self.lock_manager.release_case_locks(case.case_id)

        brief = EscalationManager.create_brief(
            case_id=case.case_id,
            correlation_id=case.correlation_id,
            reason=reason,
            severity=case.submission.get("severity", "HIGH"),
            failed_step=failed_step,
            details=details,
        )
        case.escalation_brief = brief

        case.audit_logger.log(
            event_type="CASE_ESCALATED",
            actor_type="SYSTEM",
            actor_id="ORCHESTRATOR",
            from_state=old_state,
            to_state="Escalated",
            reason=f"Formal escalation triggered: {reason}",
            details=brief,
        )
        return brief

    def render_review_screen(self, case: Case) -> str:
        """Render presentation markdown for the human approval UI."""
        return IncidentReportGenerator.render_review_screen(case)

    def export_post_mortem_artifact(self, case: Case, target_dir: Optional[Path] = None) -> Path:
        """Generate and save the formal post-mortem incident report."""
        reports_dir = (target_dir or (Path(__file__).resolve().parent.parent / "reports")).resolve()
        reports_dir.mkdir(parents=True, exist_ok=True)
        # Sanitize case_id to prevent directory traversal
        safe_case_id = re.sub(r"[^A-Za-z0-9_\-]", "_", case.case_id)
        report_path = (reports_dir / f"POST_MORTEM_{safe_case_id}.md").resolve()
        if not report_path.is_relative_to(reports_dir):
            raise ValueError(f"Path traversal detected in case_id: {case.case_id}")

        content = IncidentReportGenerator.render_post_mortem_report(case)
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(content)

        return report_path
