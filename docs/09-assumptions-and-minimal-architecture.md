# Assumptions and Minimal Executable Architecture

**Project:** EventRescue Maestro  
**Phase:** Phase 1 – Architecture, Contracts, Synthetic Fixtures & Prompt Definitions  
**Date:** 2026-11-23  

---

## 1. Assumptions Needing Tenant Confirmation

Before deploying directly into a UiPath Automation Cloud / Automation Suite tenant, the following operational assumptions must be confirmed:

| Category | Assumption | Impact & Fallback |
|---|---|---|
| **Trigger Mechanism** | Process begins via a manual UiPath Form or Maestro Start Event. | Manual form is primary for demo; if scheduled/webhook triggers are enabled, they map to the same normalized `incident-submission` contract. |
| **Maestro Orchestration** | BPMN canvas supports typed process variables, Service Tasks (HTTP/code), User Tasks (Action Center), Agent Tasks, and Exclusive/Parallel Gateways. | If Agent Tasks are in preview or restricted in Community Edition, fallback to Integration Service / Generative AI Activity with strict JSON validation. |
| **Human Action Task** | UiPath Action Center or Maestro User Task presents structured markdown and JSON fields for review. | Event Lead can view evidence citations, approve, edit, or reject the plan tied to a cryptographic hash and HMAC non-repudiation signature. |
| **Specialist Agents** | Domain sub-agents return strict RFC 8259 JSON without conversational preamble. | Schema enforcement runs via deterministic JSON Schema validator immediately upon agent output return with single-attempt repair loop. |
| **Enterprise Connectors** | External updates (SMS/Email alerts, digital signage, schedule app, scanner mode) run against Integration Service connector stubs. | Production-ready connector stubs for Twilio, SendGrid, OpsChat, and Ticketmaster prevent unintended real-world messaging during evaluation. |

---

## 2. Minimal Executable Architecture

```
+-----------------------------------------------------------------------------------+
|                           EventRescue Maestro Engine                              |
+-----------------------------------------------------------------------------------+
| 1. Incident Ingestion & Deduplication                                             |
|    - Manual Start Form / Webhook -> Normalize Payload against JSON Schema         |
|    - Ingestion Deduplication: maps submission_id to active case (Scenario E-11)   |
|    - Assign Case ID (e.g. CASE-SUMMERFEST-2026-ADFFA5) & Correlation ID           |
+-----------------------------------------+-----------------------------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
| 2. Context Enrichment & Validation (Deterministic)                                |
|    - Fetch synthetic Event, Venue Zones, Schedule, Vendor records, 3-Phase Power  |
|    - Validate Evidence freshness (24h dynamic limit, future timestamp rejection)  |
|    - State -> 'Enriched' -> 'Validated'                                           |
+-----------------------------------------+-----------------------------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
| 3. Multi-Agent Domain Specialist Sub-Agents (Bounded Tasks in specialists.py)     |
|    - Triage Specialist: Multi-zone urgency, life-safety triage                    |
|    - Crowd Safety Specialist: Capacity headrooms, certified step-free ADA access  |
|    - Logistics Specialist: Vendor relocation & 3-phase power matching (32A/63A)   |
|    - Communications Specialist: Multi-channel advisory drafting (SMS, PA, app)    |
|    - Evidence Summarizer: Untrusted delimiters (<UNTRUSTED_...>), fact extraction |
|    - State -> 'Analyzed'                                                          |
+-----------------------------------------+-----------------------------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
| 4. Impact & Recovery Planner Agent (Bounded LLM Task in recovery_planner.py)      |
|    - Inputs: Specialist findings + venue zones + schedule + constraints           |
|    - Outputs: Ranked options with concrete action steps, DAG dependencies         |
|    - State -> 'PlanReady'                                                         |
+-----------------------------------------+-----------------------------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
| 5. Deterministic Feasibility Gates & Resource Locking                             |
|    - Feasibility Gates: Capacity (E-02), ADA step-free (E-03), Power (E-16)       |
|    - Transactional ResourceLockManager: Time-window mutex locks preventing double-|
|      booking of venue zones across concurrent incidents (E-15)                    |
|    - DAG Cycle Check: 3-state DFS cycle detection                                 |
+-----------------------------------------+-----------------------------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
| 6. Human-in-the-Loop Approval Gate (UiPath Action Center / User Task)             |
|    - Presentation: Human-readable markdown plan, trade-offs, evidence links      |
|    - Canonical RFC 8785 SHA-256 Payload Hash Lock (Scenario E-09)                 |
|    - HMAC-SHA256 Non-Repudiation Signature binding reviewer to exact payload      |
|    - Controls: APPROVE, EDIT_AND_RESUBMIT, REJECT, REQUEST_INFO, ESCALATE         |
|    - Plan Version Lock: Edits increment version; resets prior approval            |
|    - Timeout Escalation: 15-minute SLA timer escalation to Escalated (E-10)       |
|    - State -> 'AwaitingApproval' -> 'Approved' or 'Rejected'/'Escalated'          |
+-----------------------------------------+-----------------------------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
| 7. Resilient Execution, Kahn's Waves, Connectors & Saga Rollback                  |
|    - Kahn's Topological Wave Engine: Parallel concurrent wave execution (Wave 0..)|
|    - Integration Service Connectors: Twilio, SendGrid, OpsChat, Ticketmaster      |
|    - Fault Recovery: Bounded exponential backoff with jitter on 503 errors (E-07) |
|    - Downstream Circuit Breaker: Permanent failure pauses dependents (E-08)       |
|    - Saga Rollback: Reverse-topological compensating actions (COMP-ACT-*) on fail |
|    - State -> 'Executing' -> 'Monitoring' -> 'Resolved' or 'Escalated'            |
+-----------------------------------------+-----------------------------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
| 8. Case Audit & Post-Mortem Incident Report (Immutable Audit Store)               |
|    - Immutable event stream of all transitions, specialist outputs, approvals     |
|    - Exportable post-mortem markdown incident summary in reports/                 |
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
| `Validated` | Specialist Agents & Summarizer Succeed | `Analyzed` | Specialist Agents + Summarizer |
| `Validated` | Agent Fails Schema / Times Out | `AnalysisRepair` -> `Escalated` | System / Human |
| `Analyzed` | Planner Generates Feasible Plan & Locks Acquired | `PlanReady` | Planner Agent + Feasibility + Locks |
| `Analyzed` | All Plans Infeasible / Resource Conflict | `InfeasibleEscalated` | Feasibility Gate / Lock Manager |
| `PlanReady` | Dispatched to Reviewer | `AwaitingApproval` | Maestro User Task |
| `AwaitingApproval` | Event Lead Approves Plan vX with HMAC | `Approved` | Event Lead |
| `AwaitingApproval` | Event Lead Edits Plan | `PlanReady` (vX+1) | Event Lead |
| `AwaitingApproval` | Event Lead Rejects | `Rejected` | Event Lead |
| `AwaitingApproval` | Approval Timeout Exceeded | `Escalated` | Orchestrator Boundary Timer |
| `Approved` | Action Dispatch Starts in Waves | `Executing` | Kahn's Wave Engine + Connectors |
| `Executing` | All Waves & Actions Succeed | `Monitoring` -> `Resolved` | Kahn's Wave Engine |
| `Executing` | Transient Action Failure | `Executing` (Retrying with Jitter) | Mock / Connector Adapter |
| `Executing` | Permanent Action Failure | `Compensating` -> `Escalated` | Saga Rollback Coordinator |

---

## 4. Phase 1 Deliverables Summary

1. `contracts/`: Strict JSON schemas (Draft 2020-12) for incident ingestion, agent outputs, action payloads, approval events, and audit logs.
2. `synthetic-data/`: Full event catalog, venue zones with accessibility and 3-phase power specs, schedule items, vendor requirements, and individual evidence files.
3. `prompts/`: Versioned agent prompts for Evidence Summarizer and Recovery Planner with untrusted data boundaries.
4. `evaluations/`: Structured test scenarios covering E-01 through E-12.
5. `docs/BUILD_LOG.md`: Initialized build and agent collaboration record through Iteration 7.
