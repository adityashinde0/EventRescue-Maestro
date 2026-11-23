# ISO/IEC 19510 BPMN 2.0 to Python Traceability Matrix
## EventRescue Maestro — UiPath Maestro Automate Challenge

This traceability matrix formally documents the correspondence between every BPMN 2.0 diagram element defined in [`maestro_workflow.bpmn`](../maestro_workflow.bpmn) and its concrete deterministic Python implementation in `src/`.

---

### Process & Collaboration Information
- **BPMN 2.0 Collaboration ID:** `Collaboration_EventRescue`
- **BPMN 2.0 Participant Pool:** `Participant_EventRescue` (*EventRescue Maestro System*)
- **BPMN 2.0 Process ID:** `Process_EventRescueMaestro`
- **Process Name:** EventRescue Maestro - Cascading Disruption Incident Response
- **Target Platform:** UiPath Maestro & Action Center (Dual-Mode Execution Engine)
- **Specification Standard:** ISO/IEC 19510:2013 Information technology — Object Management Group Business Process Model and Notation (OMG BPMN 2.0)
- **Diagram Plane:** `BPMNPlane_EventRescue` (references `Collaboration_EventRescue`)

---

### Architectural Swimlanes (`LaneSet_EventRescue`)

The workflow partitions responsibilities across 5 operational lanes matching enterprise RPA and agentic orchestration best practices:

| Lane ID | Lane Name | Key Responsibilities | Assigned Flow Node Elements | Python Subsystem |
| :--- | :--- | :--- | :--- | :--- |
| `Lane_Coordinator` | Incident Coordinator | Ingestion, payload schema validation, deduplication, final audit report compilation, case closure | `StartEvent_IncidentReceived`<br>`ServiceTask_NormalizeAndValidate`<br>`ServiceTask_GenerateAuditReport`<br>`EndEvent_CaseResolved` | `src.case_manager.CaseManager`<br>`src.validator.Validator`<br>`src.incident_report`<br>`src.audit_logger.AuditLogger` |
| `Lane_Orchestrator` | UiPath Maestro Orchestrator & Case Manager | Lifecycle state machine transitions, context enrichment, deterministic feasibility branching, approval gate routing, infeasible/rejected escalation | `ServiceTask_EnrichContext`<br>`Gateway_FeasibilityCheck`<br>`ServiceTask_EscalateInfeasible`<br>`EndEvent_EscalatedInfeasible`<br>`Gateway_ApprovalDecision`<br>`EndEvent_PlanRejected`<br>`EndEvent_PlanEscalated` | `src.case_manager.CaseManager`<br>`src.validator.Validator`<br>`src.approval_gate.ApprovalGate`<br>`src.escalation.EscalationManager` |
| `Lane_Specialists` | Specialist Agent Swarm | Bounded prompt-isolated summarization, multi-specialist domain evaluation (Triage, Crowd Safety, Logistics, Comms), recovery plan DAG synthesis | `AgentTask_EvidenceSummarizer`<br>`AgentTask_RecoveryPlanner` | `src.agents.evidence_summarizer.EvidenceSummarizerAgent`<br>`src.agents.recovery_planner.RecoveryPlannerAgent`<br>`src.agents.specialists.*` |
| `Lane_EventLead` | Event Lead Reviewer (Action Center) | UiPath Action Center human review form, cryptographic approval signature, SLA review timeout boundary interception | `UserTask_ActionCenterApproval`<br>`Timer_ApprovalTimeout`<br>`ServiceTask_EscalateTimeout`<br>`EndEvent_EscalatedTimeout` | `src.approval_gate.ApprovalGate`<br>`src.incident_report`<br>`src.escalation.EscalationManager` |
| `Lane_Adapters` | Integration Service Adapters (Saga Execution) | Kahn's topological wave dispatching, adapter idempotency & jittered retry, boundary error interception, reverse-topological Saga rollback compensation | `SubProcess_ExecuteActionDAG`<br>`ErrorBoundary_ExecutionFailure`<br>`ServiceTask_SagaCompensation`<br>`EndEvent_SafelyEscalated` | `src.mock_adapters.MockActionEngine`<br>`src.mock_adapters.ACTION_ADAPTER_MAPPING`<br>`src.connectors.*` |

---

### Master Traceability Matrix

Every flow node in `maestro_workflow.bpmn` maps directly to concrete Python source code classes, methods, and contract schemas:

| BPMN Element ID | BPMN Element Name & Type | Lane Assignment | Concrete Python Class / Module | Concrete Method / Entry Point | Contracts & Invariants Enforced |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `StartEvent_IncidentReceived` | Start Event: Incident Ingested | `Lane_Coordinator` | `src.case_manager.CaseManager` | `ingest_incident()` | Ingests webhook / manual payload; assigns UUID `case_id` & `correlation_id` (Scenario E-01). |
| `ServiceTask_NormalizeAndValidate` | Service Task: Normalize Payload & Deduplicate | `Lane_Coordinator` | `src.validator.Validator` | `validate_submission()` | Enforces `contracts/incident-submission.schema.json`; deduplicates matching submissions (Scenario E-11). |
| `ServiceTask_EnrichContext` | Service Task: Enrich Context & Validate Freshness | `Lane_Orchestrator` | `src.case_manager.CaseManager`, `src.validator.Validator` | `enrich_and_validate()`, `validate_evidence_freshness()` | Matches synthetic fixtures (`events.json`, `venue_zones.json`); rejects stale evidence (Scenario E-05). |
| `AgentTask_EvidenceSummarizer` | Service Task: Evidence Summarizer Agent | `Lane_Specialists` | `src.agents.evidence_summarizer.EvidenceSummarizerAgent` | `summarize()` | Prompt injection defense via boundary delimiters; conforms to `contracts/evidence-summary.schema.json` (Scenario E-04). |
| `AgentTask_RecoveryPlanner` | Service Task: Recovery Planner Agent & Specialist Swarm | `Lane_Specialists` | `src.agents.recovery_planner.RecoveryPlannerAgent`, `src.agents.specialists.*` | `propose_plan()` | Calls 4 specialists (Triage, Crowd Safety, Logistics, Comms); produces DAG options conforming to `contracts/recovery-plan.schema.json` (Scenario E-01, E-06). |
| `Gateway_FeasibilityCheck` | Exclusive Gateway: Deterministic Feasibility Gate | `Lane_Orchestrator` | `src.validator.Validator` | `check_plan_feasibility()` | Validates capacity, ADA step-free access, 3-phase power, cumulative schedule collision, and DAG acyclicity (Scenarios E-02, E-03). |
| `ServiceTask_EscalateInfeasible` | Service Task: Infeasibility Escalation Brief | `Lane_Orchestrator` | `src.escalation.EscalationManager` | `escalate_case()` | Constructs detailed rejection diagnosis; notifies Event Safety Director. |
| `EndEvent_EscalatedInfeasible` | End Event: Escalated (Feasibility Blocked) | `Lane_Orchestrator` | `src.case_manager.CaseManager` | FSM terminal transition: `ESCALATED` | Terminal state `Escalated`; releases held resource locks; zero unapproved actions dispatched. |
| `UserTask_ActionCenterApproval` | User Task: UiPath Action Center Human Review | `Lane_EventLead` | `src.approval_gate.ApprovalGate`, `src.incident_report` | `render_review_screen()`, `verify_approval()` | Presents Action Center review form; verifies reviewer credentials and `contracts/human-approval.schema.json`. |
| `Timer_ApprovalTimeout` | Boundary Timer Event: 15-Minute Review SLA Timeout | `Lane_EventLead` | `src.case_manager.CaseManager` | `handle_approval_timeout()` | Intercepts approval SLA expiration (`PT15M`); halts execution with 0 unapproved actions dispatched (Scenario E-10). |
| `ServiceTask_EscalateTimeout` | Service Task: Trigger Safe Timeout Escalation | `Lane_EventLead` | `src.escalation.EscalationManager` | `escalate_case()` | Generates SLA timeout incident report and notifies escalation on-call queue. |
| `EndEvent_EscalatedTimeout` | End Event: Escalated (Approval Timed Out) | `Lane_EventLead` | `src.case_manager.CaseManager` | FSM terminal transition: `ESCALATED` | Terminal state `Escalated`; releases resource locks without action execution. |
| `Gateway_ApprovalDecision` | Exclusive Gateway: Approval Decision & Hash Lock | `Lane_Orchestrator` | `src.approval_gate.ApprovalGate` | `compute_payload_hash()`, `verify_approval()` | Validates RFC 8785 canonical SHA-256 payload lock and HMAC signature; rejects tampered edits (Scenario E-09). |
| `EndEvent_PlanRejected` | End Event: Case Rejected by Event Lead | `Lane_Orchestrator` | `src.case_manager.CaseManager` | FSM terminal transition: `REJECTED` | Terminal state `Rejected`; releases resource reservations. |
| `EndEvent_PlanEscalated` | End Event: Case Escalated by Event Lead | `Lane_Orchestrator` | `src.case_manager.CaseManager` | FSM terminal transition: `ESCALATED` | Terminal state `Escalated`; transitions case to senior incident commander. |
| `SubProcess_ExecuteActionDAG` | SubProcess: Controlled Action Execution (DAG Order) | `Lane_Adapters` | `src.mock_adapters.MockActionEngine` | `execute_dag_plan()` | Partitions actions into topological waves (Kahn's algorithm); executes waves with retry & jitter (Scenarios E-01, E-07). |
| `ErrorBoundary_ExecutionFailure` | Boundary Error Event: Adapter Permanent Failure | `Lane_Adapters` | `src.mock_adapters.MockActionEngine` | `execute_dag_plan()` error handler | Intercepts permanent HTTP 500/503 exhaustion; trips downstream circuit breaker (Scenario E-08). |
| `ServiceTask_SagaCompensation` | Service Task: Reverse Topological Saga Rollback | `Lane_Adapters` | `src.mock_adapters.MockActionEngine` | `compensate_completed_actions()` | Executes compensating rollback actions (`COMP-ACT-*`) in reverse topological order (Scenario E-08 Saga pattern). |
| `EndEvent_SafelyEscalated` | End Event: Safely Escalated (Compensated) | `Lane_Adapters` | `src.case_manager.CaseManager` | FSM terminal transition: `ESCALATED` | Terminal state `Escalated`; system state restored to consistent baseline. |
| `ServiceTask_GenerateAuditReport` | Service Task: Post-Mortem Report & Ledger Export | `Lane_Coordinator` | `src.incident_report`, `src.audit_logger.AuditLogger` | `render_post_mortem_report()`, `export_markdown()` | Compiles immutable append-only audit trail conforming to `contracts/case-audit-trail.schema.json`. |
| `EndEvent_CaseResolved` | End Event: Case Resolved & Event Stabilized | `Lane_Coordinator` | `src.case_manager.CaseManager` | `resolve_case()` | FSM terminal transition: `RESOLVED`; releases resource locks (Scenario E-01). |

---

### Action Execution Subprocess (`SubProcess_ExecuteActionDAG`) Decomposition

Within `SubProcess_ExecuteActionDAG`, individual action adapters are orchestrated in strict topological order:

| Subprocess Element ID | Subprocess Activity Name | Mock Adapter System | Action Type Handled | Verification Scenario |
| :--- | :--- | :--- | :--- | :--- |
| `StartEvent_SubActions` | Start Event: Begin Action Dispatch | Orchestrator Wave Dispatcher | `N/A` | Scenario E-01 |
| `Task_MockZoneAdapter` | Confirm Hall A Status | `MOCK_ZONE_COORDINATOR` | `CONFIRM_ZONE_STATUS` | Scenario E-01 |
| `Task_MockScheduleAdapter` | Move Headliner Concert | `MOCK_SCHEDULE_SERVICE` | `MOVE_SCHEDULE_ITEM` | Scenario E-01 |
| `Task_MockVendorAdapter` | Relocate Food Truck | `MOCK_VENDOR_DISPATCH` | `RELOCATE_VENDOR` | Scenario E-01 |
| `Task_MockCheckinAdapter` | Switch Offline Scanning | `MOCK_CHECKIN_MANAGER` | `SWITCH_CHECKIN_MODE` | Scenario E-01, E-12 |
| `Task_MockCommsAdapter` | Broadcast Attendee Notice | `MOCK_COMMS_GATEWAY` | `STAGE_ATTENDEE_UPDATE`, `PUBLISH_ATTENDEE_UPDATE` | Scenario E-01 |
| `EndEvent_SubActions` | End Event: All Actions Dispatched | Orchestrator Wave Dispatcher | `N/A` | Scenario E-01 |

---

### Sequence Flows & Formal Guard Conditions

Gateways enforce formal condition expressions (`tFormalExpression`) and explicit default sequence flows:

| Sequence Flow ID | Source Ref | Target Ref | Condition / Evaluation Type | Formal Expression / Routing Rule |
| :--- | :--- | :--- | :--- | :--- |
| `Flow_Start_to_Normalize` | `StartEvent_IncidentReceived` | `ServiceTask_NormalizeAndValidate` | Unconditional | Sequential transition |
| `Flow_Normalize_to_Enrich` | `ServiceTask_NormalizeAndValidate` | `ServiceTask_EnrichContext` | Unconditional | Sequential transition |
| `Flow_Enrich_to_Summarizer` | `ServiceTask_EnrichContext` | `AgentTask_EvidenceSummarizer` | Unconditional | Sequential transition |
| `Flow_Summarizer_to_Planner` | `AgentTask_EvidenceSummarizer` | `AgentTask_RecoveryPlanner` | Unconditional | Sequential transition |
| `Flow_Planner_to_FeasibilityGate` | `AgentTask_RecoveryPlanner` | `Gateway_FeasibilityCheck` | Unconditional | Sequential transition |
| `Flow_Feasibility_Pass` | `Gateway_FeasibilityCheck` | `UserTask_ActionCenterApproval` | Formal Expression | `${plan_feasible == true && capacity_ok && ada_ok && power_ok && acyclic_ok}` |
| `Flow_Feasibility_Fail` | `Gateway_FeasibilityCheck` | `ServiceTask_EscalateInfeasible` | **Default Flow** | Gateway default sequence flow on any rule failure |
| `Flow_Infeasible_to_End` | `ServiceTask_EscalateInfeasible` | `EndEvent_EscalatedInfeasible` | Unconditional | Terminal transition |
| `Flow_Approval_to_DecisionGate` | `UserTask_ActionCenterApproval` | `Gateway_ApprovalDecision` | Unconditional | Sequential transition |
| `Flow_Timeout_to_Escalation` | `Timer_ApprovalTimeout` | `ServiceTask_EscalateTimeout` | Timer Boundary Interrupt | Triggered after `PT15M` wait window (Scenario E-10) |
| `Flow_Timeout_to_End` | `ServiceTask_EscalateTimeout` | `EndEvent_EscalatedTimeout` | Unconditional | Terminal transition |
| `Flow_Decision_Approved` | `Gateway_ApprovalDecision` | `SubProcess_ExecuteActionDAG` | Formal Expression | `${action_decision == 'APPROVE' && payload_hash_verified == true}` |
| `Flow_Decision_Edited` | `Gateway_ApprovalDecision` | `Gateway_FeasibilityCheck` | Formal Expression | `${action_decision == 'EDIT'}` (Re-evaluates feasibility on bumped version) |
| `Flow_Decision_Escalated` | `Gateway_ApprovalDecision` | `EndEvent_PlanEscalated` | Formal Expression | `${action_decision == 'ESCALATE'}` |
| `Flow_Decision_Rejected` | `Gateway_ApprovalDecision` | `EndEvent_PlanRejected` | **Default Flow** | Gateway default sequence flow on explicit rejection |
| `Flow_Actions_to_PostMortem` | `SubProcess_ExecuteActionDAG` | `ServiceTask_GenerateAuditReport` | Unconditional | Sequential transition upon 100% action success |
| `Flow_PostMortem_to_Resolved` | `ServiceTask_GenerateAuditReport` | `EndEvent_CaseResolved` | Unconditional | Terminal resolution transition |
| `Flow_Error_to_SagaCompensation` | `ErrorBoundary_ExecutionFailure` | `ServiceTask_SagaCompensation` | Error Boundary Interrupt | Caught error `ERR_ADAPTER_PERMANENT_FAILURE` (Scenario E-08) |
| `Flow_Saga_to_Escalated` | `ServiceTask_SagaCompensation` | `EndEvent_SafelyEscalated` | Unconditional | Terminal transition after reverse compensation |

---

### Sequence Flow Waypoint Alignment (BPMNDI)

All 21 flow node shapes and 5 swimlanes are represented with exact 2D coordinate geometry in `maestro_workflow.bpmn`:
- **Diagram Plane ID:** `BPMNPlane_EventRescue` (referenced to `Collaboration_EventRescue`).
- **Total BPMN Shapes:** 27 distinct `<bpmndi:BPMNShape>` elements with `dc:Bounds` (1 participant pool + 5 lanes + 21 activities, gateways, boundary events, and end events).
- **Total BPMN Edges:** 19 `<bpmndi:BPMNEdge>` elements with complete `di:waypoint` routes.
- **Specification Validation:** Strict conformance to ISO/IEC 19510 OMG BPMN 2.0 XML Schema; clean parsing with standard XML parsers (`xml.etree.ElementTree`).

---

### Architectural Invariants Enforced
1. **Zero Unapproved Execution:** No sequence flow from `AgentTask_RecoveryPlanner` connects to `SubProcess_ExecuteActionDAG` without traversing `UserTask_ActionCenterApproval` and cryptographic hash verification at `Gateway_ApprovalDecision`.
2. **Deterministic Feasibility Pre-Condition:** No recovery plan can be presented to human reviewers without first passing deterministic validator rules (capacity limit, ADA certified step-free access, 3-phase power compatibility, cumulative schedule collision, and DAG acyclicity).
3. **Cryptographic Payload Tamper Lock:** Plans edited during review invalidate the prior SHA-256 hash and loop back via `Flow_Decision_Edited` to `Gateway_FeasibilityCheck` with a version bump.
4. **SLA Timeout Safety Escalation:** If the 15-minute approval window expires (`Timer_ApprovalTimeout`), the process escalates immediately with zero unapproved actions dispatched.
5. **Resilient Reverse-Topological Saga Compensation:** Permanent adapter failure during DAG execution catches `ErrorBoundary_ExecutionFailure`, skips downstream dependents via circuit breaker, and executes reverse-topological compensations (`COMP-ACT-*`) at `ServiceTask_SagaCompensation` before terminating safely at `EndEvent_SafelyEscalated`.
