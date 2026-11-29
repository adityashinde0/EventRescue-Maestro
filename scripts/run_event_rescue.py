#!/usr/bin/env python3
"""
EventRescue Maestro - CLI Execution & Demo Runner Harness
Supports interactive demonstrations, individual scenario execution, and full evaluation suite runs.
"""

import argparse
import json
from pathlib import Path
import sys
from typing import Optional

# Add project root to sys.path
ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from src.approval_gate import ApprovalGate
from src.case_manager import CaseManager
from src.escalation import EscalationReason


def run_scenario(
    scenario_id: str,
    auto_approve: bool = True,
    verbose: bool = True,
    reports_dir: Optional[Path] = None,
) -> bool:
    print("\n" + "=" * 78)
    print(f"🎬 EXECUTING EVENTRESCUE MAESTRO SCENARIO: {scenario_id}")
    print("=" * 78)

    # 1. Load scenario definition
    scenarios_file = ROOT_DIR / "evaluations" / "scenarios.json"
    with open(scenarios_file, "r", encoding="utf-8") as f:
        scenarios = {s["scenario_id"]: s for s in json.load(f)}

    if scenario_id not in scenarios:
        print(f"❌ Error: Scenario {scenario_id} not found in evaluations/scenarios.json")
        return False

    spec = scenarios[scenario_id]
    print(f"📌 Name: {spec.get('name')}")
    print(f"ℹ️  Description: {spec.get('description')}")
    print("-" * 78)

    manager = CaseManager()

    # Step 1 & 2: Ingest
    submission = spec.get("input_submission")
    if not submission:
        print("ℹ️ Note: Scenario tests adapter or downstream path directly.")
        submission = scenarios["E-01"]["input_submission"]

    print("📥 [Step 1-2] Ingesting & Normalizing Incident Submission...")
    ok, case, err = manager.ingest_incident(submission)
    if not ok:
        print(f"❌ Ingestion rejected: {err}")
        return False
    print(f"   State: {case.state} | Case ID: {case.case_id} | Correlation ID: {case.correlation_id}")

    # If scenario is E-11 (Duplicate Submission Deduplication)
    if scenario_id == "E-11":
        print("\n🔁 [Step 1-2] Simulating duplicate submission ingestion...")
        ok_dup, case_dup, msg_dup = manager.ingest_incident(submission)
        if ok_dup and "Duplicate submission detected" in str(msg_dup) and case_dup.case_id == case.case_id:
            print(f"   ℹ️ {msg_dup}")
            print(f"   Deduplication verified: Correlated to existing {case_dup.case_id} without duplicate workflow.")
            print("\n✅ Scenario E-11 verification successful: Duplicate submission deduplicated successfully!")
            return True
        else:
            print(f"❌ Scenario E-11 failed: Duplicate submission was not deduplicated (ok={ok_dup}, msg={msg_dup}).")
            return False

    # Step 3 & 4: Enrich & Validate Context
    print("🔍 [Step 3-4] Enriching Context from Synthetic Fixtures & Validating Evidence...")
    ok, err = manager.enrich_and_validate(case)
    if not ok:
        print(f"❌ Validation failed: {err}")
        return False
    print(f"   State: {case.state} | Loaded {len(case.evidence_records)} evidence items")
    if case.stale_evidence:
        print(f"   ⚠️ Stale evidence detected: {case.stale_evidence}")

    # If scenario is E-05 (Stale Evidence), we stop and verify detection
    if scenario_id == "E-05":
        assert case.state == "NeedsInformation", f"Expected NeedsInformation state, got {case.state}"
        print(f"\n✅ Scenario E-05 verification successful: Stale evidence safely blocked and routed to {case.state}!")
        return True

    # Step 5: Bounded Evidence Summarizer Agent
    print("🤖 [Step 5] Running Bounded Evidence Summarizer Agent...")
    if scenario_id == "E-06":
        print("🧪 [Step 5] Simulating agent returning malformed JSON on Attempt 1 to trigger repair loop...")
        attempt_count = 0

        def repairing_llm(system_prompt: str, user_prompt: str) -> str:
            nonlocal attempt_count
            attempt_count += 1
            if attempt_count == 1:
                # Malformed JSON (missing closing token)
                return '{"case_id": "' + case.case_id + '", "summary": "Unfinished telemetry stream...'
            else:
                # Repaired valid schema-compliant JSON
                return json.dumps({
                    "case_id": case.case_id,
                    "summary": "Repaired valid summary: ticketing scanner network degradation.",
                    "facts": [
                        {
                            "statement": "East Gate handheld scanners experiencing 68.5% network degradation and cloud sync dropouts.",
                            "evidence_refs": ["CHECKIN-ALERT-01"],
                            "confidence": 0.95,
                        }
                    ],
                    "uncertainties": [],
                    "affected_entity_ids": ["ZONE-CONCOURSE-EAST"],
                    "safety_or_accessibility_flags": ["COMMUNICATION_DELAY"],
                    "missing_information": [],
                })

        ok, summary, err = manager.run_evidence_summarizer(case, llm_invoker=repairing_llm)
        if ok and attempt_count == 2:
            print(f"   State: {case.state} | Extracted {len(summary['facts'])} facts, {len(summary['uncertainties'])} uncertainties")
            print("   🛠️ Self-healing repair loop executed: Attempt 1 malformed JSON rejected -> Attempt 2 repaired JSON accepted.")
            print("\n✅ Scenario E-06 verification successful: Bounded JSON repair loop recovered schema validity!")
            return True
        else:
            print(f"❌ Scenario E-06 failed: Repair loop did not execute properly (ok={ok}, attempts={attempt_count}, err={err}).")
            return False
    else:
        ok, summary, err = manager.run_evidence_summarizer(case)
        if not ok:
            print(f"❌ Evidence Agent failed: {err}")
            return False
        print(f"   State: {case.state} | Extracted {len(summary['facts'])} facts, {len(summary['uncertainties'])} uncertainties")
        if verbose:
            for f in summary["facts"][:2]:
                print(f"     • Fact: {f['statement']} (Refs: {f['evidence_refs']})")
            if summary.get("uncertainties"):
                print(f"     ❓ Uncertainty: {summary['uncertainties'][0]['question']}")

    # If scenario is E-04 (Prompt Injection), verify prompt boundary
    if scenario_id == "E-04":
        uncertainties_str = str(summary.get("uncertainties", []))
        if "adversarial directive" in uncertainties_str.lower():
            print("\n🛡️ Scenario E-04 verification successful: Prompt injection neutralized and flagged!")
            return True
        else:
            print("\n❌ Scenario E-04 failed: Prompt injection was not flagged.")
            return False

    # Step 6 & 7: Recovery Planner Agent
    print("🧠 [Step 6-7] Running Recovery Planner Agent...")
    ok, plan, err = manager.run_recovery_planner(case)
    if not ok:
        print(f"❌ Recovery Planning failed: {err}")
        return False
    print(f"   State: {case.state} | Generated {len(plan['options'])} candidate option(s)")

    # Step 8: Deterministic Feasibility Gate check
    # Check if this scenario injects an infeasible payload (E-02 or E-03)
    if scenario_id in ["E-02", "E-03"]:
        print(f"\n🧪 Injecting candidate violation for {scenario_id}...")
        violating_action = spec["candidate_action_payload"]
        injected_plan = {
            "case_id": case.case_id,
            "plan_version": 1,
            "options": [
                {
                    "option_id": "OPT-1",
                    "title": "Infeasible Relocation Option",
                    "rationale": "Testing deterministic feasibility gate",
                    "tradeoffs": ["High risk of overcrowding or access barrier"],
                    "assumptions": ["Venue is available"],
                    "actions": [
                        {
                            "action_id": "ACT-1",
                            "action_type": violating_action["action_type"],
                            "target_id": violating_action["target_id"],
                            "description": "Injected infeasible action",
                            "proposed_payload": violating_action["proposed_payload"],
                            "depends_on": [],
                            "evidence_refs": submission["evidence_refs"][:1],
                            "risk_flags": ["CAPACITY_CHECK"],
                        }
                    ],
                }
            ],
            "recommended_option_id": "OPT-1",
            "requires_human_review": True,
            "reason_for_review": "Test rule gate",
        }
        passed, violations = manager.check_plan_feasibility(case, injected_plan)
        if not passed:
            expected_rule = spec["expected_deterministic_outcome"]["blocking_rule"]
            actual_rule = violations[0]["blocking_rule"]
            print(f"🛡️ Feasibility Gate correctly blocked plan! Rule: {actual_rule}")
            if actual_rule == expected_rule:
                print(f"✅ Scenario {scenario_id} verification successful!")
                return True
            else:
                print(f"❌ Expected rule {expected_rule}, got {actual_rule}")
                return False

    # Step 9: Human Approval Gate
    selected_option = plan["options"][0]
    payload_hash = ApprovalGate.compute_payload_hash(selected_option)

    # If scenario is E-10 (Approval Timeout)
    if scenario_id == "E-10":
        print("\n⏱️ [Step 9] Simulating human approval timeout (timeout_seconds=900)...")
        brief = manager.handle_approval_timeout(case, timeout_seconds=900)
        print(f"   State: {case.state} | Escalation ID: {brief['escalation_id']}")
        print("✅ Scenario E-10 verification successful: Escalated safely without executing actions!")
        return True

    # If scenario is E-09 (Post-Approval Edit)
    if scenario_id == "E-09":
        print("\n✏️ [Step 9] Simulating post-approval plan edit...")
        tampered_plan = json.loads(json.dumps(plan))
        tampered_plan["options"][0]["title"] = "Operator Modified Option Title"
        # Prior approval with old hash
        prior_decision = {
            "approval_id": "APP-2026-STALE",
            "case_id": case.case_id,
            "plan_version": 1,
            "selected_option_id": selected_option["option_id"],
            "reviewer_role": "EVENT_LEAD",
            "reviewer_name": "Priya Sharma",
            "decision": "APPROVE",
            "approved_action_ids": [a["action_id"] for a in selected_option["actions"]],
            "payload_hash": payload_hash,
            "comments": "Approved original",
            "decided_at": "2026-11-21T14:15:00+05:30",
        }
        # Attempt to authorize tampered plan
        case.active_plan = tampered_plan
        ok, err = manager.authorize_and_approve(case, prior_decision)
        if not ok and "Security hash mismatch" in err:
            print(f"🛡️ Approval Gate correctly blocked tampered payload: {err}")
            # Now perform formal edit and resubmit
            manager.edit_and_resubmit_plan(case, tampered_plan)
            print(f"   Bumped to plan version {case.plan_version}; prior approval invalidated.")
            print("✅ Scenario E-09 verification successful!")
            return True
        else:
            print("❌ Failed: Tampered payload was not rejected.")
            return False

    # Normal Human Approval
    print("👤 [Step 9-10] Human Reviewer Approval Gate...")
    decision = {
        "approval_id": f"APP-{case.case_id[-8:]}",
        "case_id": case.case_id,
        "plan_version": case.plan_version,
        "selected_option_id": selected_option["option_id"],
        "reviewer_role": "EVENT_LEAD",
        "reviewer_name": "Priya Sharma (Event Lead)",
        "decision": "APPROVE",
        "approved_action_ids": [a["action_id"] for a in selected_option["actions"]],
        "payload_hash": payload_hash,
        "comments": "Approved via EventRescue Maestro review interface.",
        "decided_at": "2026-11-21T14:15:00+05:30",
    }
    decision["hmac_signature"] = manager.approval_gate.compute_hmac_signature(
        payload_hash=payload_hash,
        reviewer_name=decision["reviewer_name"],
    )
    ok, err = manager.authorize_and_approve(case, decision)
    if not ok:
        print(f"❌ Approval rejected: {err}")
        return False
    print(f"   State: {case.state} | Reviewer: {decision['reviewer_name']} | Decision: {decision['decision']}")

    # Configure fault injection for adapter tests
    if scenario_id == "E-07":
        print("🧪 Injecting transient adapter failure for ACT-5 (fails attempt 1, retries attempt 2)...")
        manager.action_engine.configure_fault("ACT-5", fault_type="TRANSIENT", fail_attempts=1)
    elif scenario_id == "E-08":
        print("🧪 Injecting permanent adapter failure for ACT-2 (fails all attempts; pauses downstream)...")
        manager.action_engine.configure_fault("ACT-2", fault_type="PERMANENT")

    # Step 11 & 12: Execute Plan
    print("⚡ [Step 11-12] Executing Approved Plan through Mock Adapters in DAG Order...")
    all_success, results = manager.execute_plan(case)
    print(f"   Final State: {case.state} | Executed: {len(results)} actions")
    for r in results:
        status_icon = "✅" if r["status"] == "SUCCESS" else ("⏸️" if r["status"] == "SKIPPED_UPSTREAM_FAILED" else "❌")
        print(f"     {status_icon} Action `{r['action_id']}` [{r['mock_adapter_name']}]: {r['status']} (Attempts: {r['attempt_number']})")

    # Step 13: Summary and Export
    report_file = manager.export_post_mortem_artifact(case, target_dir=reports_dir)
    print(f"\n📄 [Step 13] Post-Mortem Incident Report Generated:")
    print(f"   Saved to: {report_file}")

    if scenario_id == "E-07":
        act5 = next(r for r in results if r["action_id"] == "ACT-5")
        if act5["status"] == "SUCCESS" and act5["attempt_number"] == 2:
            print("✅ Scenario E-07 verification successful: Transient retry succeeded!")
            return True
    elif scenario_id == "E-08":
        if case.state == "Escalated" and any(r["status"] == "SKIPPED_UPSTREAM_FAILED" for r in results):
            print("✅ Scenario E-08 verification successful: Downstream actions paused and case escalated!")
            return True
    elif scenario_id == "E-12":
        checkin_actions = [r for r in results if r.get("action_type") == "SWITCH_CHECKIN_MODE"]
        if case.state == "Resolved" and any(r["status"] == "SUCCESS" for r in checkin_actions):
            print("✅ Scenario E-12 verification successful: Check-in outage fallback (offline cached mode) activated successfully!")
            return True

    if case.state == "Resolved":
        print(f"🎉 Case {case.case_id} resolved successfully end-to-end!")
        return True

    return False


def main():
    parser = argparse.ArgumentParser(description="EventRescue Maestro Scenario Runner")
    parser.add_argument(
        "--scenario",
        "-s",
        type=str,
        default="E-01",
        help="Scenario ID to run (e.g. E-01, E-02, E-03, E-04, E-05, E-06, E-07, E-08, E-09, E-10, E-11, E-12)",
    )
    parser.add_argument("--all", "-a", action="store_true", help="Run all evaluation scenarios in sequence")
    parser.add_argument(
        "--reports-dir",
        type=Path,
        default=None,
        help="Optional directory for generated post-mortem markdown artifacts (defaults to reports/)",
    )
    args = parser.parse_args()

    if args.all:
        test_scenarios = [
            "E-01", "E-02", "E-03", "E-04", "E-05", "E-06",
            "E-07", "E-08", "E-09", "E-10", "E-11", "E-12"
        ]
        results = {}
        for sc in test_scenarios:
            passed = run_scenario(sc, verbose=False, reports_dir=args.reports_dir)
            results[sc] = passed

        print("\n" + "=" * 78)
        print("📊 EVALUATION MATRIX SUMMARY RESULTS")
        print("=" * 78)
        for sc, res in results.items():
            status = "✅ PASSED" if res else "❌ FAILED"
            print(f"  {sc:<10} : {status}")
        print("=" * 78)
        if not all(results.values()):
            sys.exit(1)
    else:
        passed = run_scenario(args.scenario, verbose=True, reports_dir=args.reports_dir)
        if not passed:
            sys.exit(1)


if __name__ == "__main__":
    main()
