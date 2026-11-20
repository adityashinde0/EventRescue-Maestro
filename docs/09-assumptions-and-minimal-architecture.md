# Assumptions and Minimal Executable Architecture

**Project:** EventRescue Maestro  
**Phase:** Phase 1 – Architecture, Contracts, Synthetic Fixtures & Prompt Definitions  
**Date:** 2026-11-18  

---

## 1. Assumptions Needing Tenant Confirmation

Before deploying directly into a UiPath Automation Cloud / Automation Suite tenant, the following operational assumptions must be confirmed:

| Category | Assumption | Impact & Fallback |
|---|---|---|
| **Trigger Mechanism** | Process begins via a manual UiPath Form or Maestro Start Event. | Manual form is primary for demo; if scheduled/webhook triggers are enabled, they map to the same normalized `incident-submission` contract. |
| **Maestro Orchestration** | BPMN canvas supports typed process variables, Service Tasks (HTTP/code), User Tasks (Action Center), Agent Tasks, and Exclusive/Parallel Gateways. | If Agent Tasks are in preview or restricted in Community Edition, fallback to Integration Service / Generative AI Activity with strict JSON validation. |
| **Human Action Task** | UiPath Action Center or Maestro User Task presents structured markdown and JSON fields for review. | Event Lead can view evidence citations, approve, edit, or reject the plan tied to a cryptographic hash and version. |
| **Agent Execution** | LLM model tasks return strict RFC 8259 JSON without conversational preamble. | Schema enforcement must run via deterministic JSON Schema validator immediately upon agent output return. |
| **Action Adapters** | External updates (SMS/Email alerts, digital signage, schedule app, vendor comms) are routed through mock adapters with idempotency checking. | Prevents real notifications to synthetic contacts; enables deterministic fault injection for retry and escalation testing. |

---

## 2. Minimal Executable Architecture

```
+-----------------------------------------------------------------------------------+
|                           EventRescue Maestro Engine                              |
+-----------------------------------------------------------------------------------+
| 1. Incident Ingestion                                                             |
|    - Manual Start Form / Webhook -> Normalize Payload                             |
|    - Assign Case ID, Correlation ID, Initial State = 'Received'                   |
+-----------------------------------------+-----------------------------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
| 2. Context Enrichment & Validation (Deterministic)                                |
|    - Fetch synthetic Event, Venue Zones, Schedule, Vendor records                 |
|    - Validate Evidence freshness, Reference integrity, Missing fields             |
|    - State -> 'Enriched' -> 'Validated'                                           |
+-----------------------------------------+-----------------------------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
| 3. Evidence Summarizer Agent (Bounded LLM Task)                                   |
|    - Inputs: Raw incident + cited evidence files (treated as untrusted data)      |
|    - Outputs: Structured facts, confidence hints, uncertainties, affected IDs     |
|    - Deterministic Gate: Schema validation & evidence ID cross-check              |
|    - State -> 'Analyzed'                                                          |
+-----------------------------------------+-----------------------------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
| 4. Impact & Recovery Planner Agent (Bounded LLM Task)                             |
|    - Inputs: Validated facts + venue zones + schedule + constraints               |
|    - Outputs: Ranked options with concrete action steps, DAG dependencies         |
|    - Deterministic Gate: Feasibility check (capacity, accessibility, conflicts)   |
|    - State -> 'PlanReady'                                                         |
+-----------------------------------------+-----------------------------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
| 5. Human-in-the-Loop Approval Gate (User Task / Action Center)                    |
|    - Presentation: Human-readable markdown plan, trade-offs, evidence links      |
|    - Controls: APPROVE, EDIT_AND_RESUBMIT, REJECT, REQUEST_INFO, ESCALATE         |
|    - Plan Version Lock: Edits increment version; invalidates prior approval       |
|    - State -> 'AwaitingApproval' -> 'Approved' or 'Rejected'/'Escalated'          |
+-----------------------------------------+-----------------------------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
| 6. Controlled Execution & Mock Adapters (Deterministic)                           |
|    - Sequential/Parallel execution respecting DAG dependency order                |
|    - Actions: Schedule update, vendor relocation, signage alert, comms staging    |
|    - Resilience: Idempotency keys, exponential backoff (max 2 retries)            |
|    - Fault Escalation: Permanent failure pauses downstream dependent actions      |
|    - State -> 'Executing' -> 'Monitoring' -> 'Resolved' or 'PartiallyResolved'   |
+-----------------------------------------+-----------------------------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
| 7. Case Audit & Incident Summary (Audit Store)                                    |
|    - Immutable event stream of all transitions, inputs, agent JSON, approvals     |
|    - Exportable incident summary for post-mortem analysis                         |
+-----------------------------------------------------------------------------------+
```

---

## 3. Strict State Transition Table

| Current State | Event / Condition | Next State | Actor |
|---|---|---|---|
| `None` | Submission Form Submitted | `Received` | Coordinator / System |
| `Received` | Payload Normalized & Validated | `Enriched` | Deterministic Service |
| `Received` | Schema or ID Invalid | `NeedsInformation` / `Rejected` | Deterministic Service |
| `Enriched` | Context Loaded & Freshness Verified | `Validated` | Deterministic Service |
| `Enriched` | Missing Required Fixtures | `NeedsInformation` | Deterministic Service |
| `Validated` | Evidence Summarizer Succeeds | `Analyzed` | Evidence Agent + Validator |
| `Validated` | Agent Fails Schema / Times Out | `AnalysisRepair` -> `Escalated` | System / Human |
| `Analyzed` | Planner Generates Feasible Plan | `PlanReady` | Planner Agent + Feasibility Gate |
| `Analyzed` | All Plans Infeasible | `InfeasibleEscalated` | Feasibility Gate |
| `PlanReady` | Dispatched to Reviewer | `AwaitingApproval` | Maestro User Task |
| `AwaitingApproval` | Event Lead Approves Plan vX | `Approved` | Event Lead |
| `AwaitingApproval` | Event Lead Edits Plan | `PlanReady` (vX+1) | Event Lead |
| `AwaitingApproval` | Event Lead Rejects | `Rejected` | Event Lead |
| `AwaitingApproval` | Approval Timeout Exceeded | `Escalated` | Orchestrator Timer |
| `Approved` | Action Dispatch Starts | `Executing` | Mock Adapter Engine |
| `Executing` | All Actions Succeed | `Monitoring` -> `Resolved` | Adapter Engine |
| `Executing` | Transient Action Failure | `Executing` (Retrying) | Adapter Engine |
| `Executing` | Permanent Action Failure | `PartiallyResolved` / `Escalated` | Adapter Engine |

---

## 4. Phase 1 Deliverables Summary

1. `contracts/`: Strict JSON schemas for incident ingestion, agent outputs, action payloads, approval events, and audit logs.
2. `synthetic-data/`: Full event catalog, venue zones with accessibility tags, full schedule, vendor requirements, and individual evidence files.
3. `prompts/`: Versioned agent prompts for Evidence Summarizer and Recovery Planner with prompt injection defense.
4. `evaluations/`: Structured test scenarios covering E-01 through E-12.
5. `BUILD_LOG.md`: Initialized build and agent collaboration record.
