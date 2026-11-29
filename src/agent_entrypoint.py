"""
UiPath Coded Agent Entrypoint for EventRescue Maestro
Complies with UiPath Python SDK (uipath-python) and Orchestrator Serverless Robot contracts.
Executes end-to-end incident coordination with deterministic safety gates and Action Center integration.
"""

import argparse
import json
import os
import sys
from typing import Any, Dict, Optional

# Ensure project root is importable
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from src.case_manager import CaseManager
from src.approval_gate import ApprovalGate


def execute_coded_agent(
    submission: Dict[str, Any],
    auto_approve: bool = False,
    reviewer_name: str = "Priya Sharma (UiPath Event Lead)",
    reviewer_role: str = "EVENT_LEAD",
) -> Dict[str, Any]:
    """
    Main Coded Agent execution pipeline callable by UiPath Orchestrator or Studio.
    """
    manager = CaseManager()

    # Step 1: Ingest
    ok_ingest, case, err_ingest = manager.ingest_incident(submission)
    if not ok_ingest or not case:
        return {
            "status": "FAILED",
            "step": "INGESTION",
            "error": err_ingest,
        }

    # Step 2: Enrich & Validate Context
    ok_val, err_val = manager.enrich_and_validate(case)
    if not ok_val or case.state == "NeedsInformation":
        return {
            "status": "NEEDS_INFORMATION",
            "case_id": case.case_id,
            "correlation_id": case.correlation_id,
            "stale_evidence": case.stale_evidence,
            "error": err_val or "Case requires fresh telemetry",
            "audit_trail": case.audit_logger.get_trail(),
        }

    # Step 3: Evidence Summarizer Agent
    ok_sum, summary, err_sum = manager.run_evidence_summarizer(case)
    if not ok_sum:
        return {
            "status": "FAILED",
            "step": "EVIDENCE_SUMMARIZATION",
            "case_id": case.case_id,
            "error": err_sum,
            "audit_trail": case.audit_logger.get_trail(),
        }

    # Step 4: Recovery Planner Agent & Feasibility Gates
    ok_plan, plan, err_plan = manager.run_recovery_planner(case)
    if not ok_plan or not plan:
        return {
            "status": "INFEASIBLE_PLAN_BLOCKED",
            "case_id": case.case_id,
            "state": case.state,
            "violations": case.feasibility_violations,
            "error": err_plan,
            "audit_trail": case.audit_logger.get_trail(),
        }

    selected_option = plan["options"][0]
    payload_hash = ApprovalGate.compute_payload_hash(selected_option)

    if not auto_approve:
        # Suspend for Action Center Human-in-the-Loop approval
        return {
            "status": "AWAITING_ACTION_CENTER_APPROVAL",
            "case_id": case.case_id,
            "state": case.state,
            "plan_version": case.plan_version,
            "selected_option": selected_option,
            "payload_hash": payload_hash,
            "action_center_task": {
                "task_title": f"Review Recovery Plan for {case.case_id}",
                "task_type": "HumanApprovalDecision",
                "schema": "human-approval.schema.json",
                "recommended_reviewer_role": reviewer_role,
            },
            "audit_trail": case.audit_logger.get_trail(),
        }

    # Automatic / Authorized Approval Path
    decision = {
        "approval_id": f"APP-{case.case_id[-8:]}",
        "case_id": case.case_id,
        "plan_version": case.plan_version,
        "selected_option_id": selected_option["option_id"],
        "reviewer_role": reviewer_role,
        "reviewer_name": reviewer_name,
        "decision": "APPROVE",
        "approved_action_ids": [a["action_id"] for a in selected_option["actions"]],
        "payload_hash": payload_hash,
        "hmac_signature": manager.approval_gate.compute_hmac_signature(
            payload_hash=payload_hash,
            reviewer_name=reviewer_name,
        ),
        "comments": "Approved via UiPath Coded Agent Automated Execution",
        "decided_at": "2026-11-21T14:15:00+05:30",
    }

    ok_auth, err_auth = manager.authorize_and_approve(case, decision)
    if not ok_auth:
        return {
            "status": "APPROVAL_REJECTED",
            "case_id": case.case_id,
            "error": err_auth,
            "audit_trail": case.audit_logger.get_trail(),
        }

    exec_ok, results = manager.execute_plan(case)
    return {
        "status": "RESOLVED" if exec_ok else "ESCALATED",
        "case_id": case.case_id,
        "correlation_id": case.correlation_id,
        "state": case.state,
        "plan_version": case.plan_version,
        "execution_results": results,
        "audit_trail": case.audit_logger.get_trail(),
    }


def main():
    """CLI entrypoint for running the UiPath Coded Agent."""
    parser = argparse.ArgumentParser(description="UiPath Coded Agent Entrypoint for EventRescue Maestro")
    parser.add_argument("--submission-file", type=str, default=None, help="Path to incident submission JSON")
    parser.add_argument("--scenario", type=str, default="E-01", help="Scenario ID from evaluations/scenarios.json")
    parser.add_argument("--auto-approve", action="store_true", help="Simulate Action Center approval and execute plan")
    args = parser.parse_args()

    submission = None
    if args.submission_file and os.path.exists(args.submission_file):
        with open(args.submission_file, "r", encoding="utf-8") as f:
            submission = json.load(f)
    else:
        scenarios_file = os.path.join(PROJECT_ROOT, "evaluations", "scenarios.json")
        if os.path.exists(scenarios_file):
            with open(scenarios_file, "r", encoding="utf-8") as f:
                scenarios = json.load(f)
            matching = next((s for s in scenarios if s.get("scenario_id") == args.scenario), None)
            if matching:
                submission = matching.get("input_submission")

    if not submission:
        print(f"[-] Could not load incident submission for scenario {args.scenario}", file=sys.stderr)
        sys.exit(1)

    result = execute_coded_agent(submission, auto_approve=args.auto_approve)
    print(json.dumps(result, indent=2, default=str))


if __name__ == "__main__":
    main()
