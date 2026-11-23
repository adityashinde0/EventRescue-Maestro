# Solution Architecture

## 1. Architecture goals

Use Maestro as the process orchestrator. Keep the control flow, state transitions, validation, approvals, retries, and audit trail deterministic. Use specialized domain sub-agents for bounded interpretation and drafting where unstructured evidence benefits from reasoning. Keep people responsible for consequential choices, backed by cryptographic payload locking and non-repudiation signing.

## 2. Logical architecture

```mermaid
flowchart TD
  subgraph IngestionTier["1. Ingestion & Deterministic Validation"]
    S[Incident Trigger / Signal Ingestion] --> DEDUP[Deduplication & Correlation Gate]
    DEDUP --> C[Context Enrichment: Schedule, Zones, Telemetry]
    C --> FRESH[Two-Sided Evidence Freshness Gate]
  end

  subgraph SpecialistTier["2. Multi-Agent Domain Specialists & Planning"]
    FRESH --> SUMM[Evidence Summarizer Agent]
    SUMM --> TR[Triage Specialist Agent]
    SUMM --> CS[Crowd Safety Specialist Agent]
    SUMM --> LOG[Logistics Specialist Agent]
    SUMM --> COM[Communications Specialist Agent]
    TR & CS & LOG & COM --> PLAN[Recovery Planner Agent: DAG Generation]
  end

  subgraph GateTier["3. Deterministic Feasibility & Resource Locking"]
    PLAN --> GATES{Deterministic Feasibility Gates}
    GATES -->|Capacity, ADA, Schedule, 3-Phase Power| LOCK[Transactional ResourceLockManager]
    LOCK -->|Mutex Lock Acquired| HITL[UiPath Action Center Approval Gate]
    GATES -->|Violation| REPLAN[Infeasible - Rejection / Replan]
  end

  subgraph ApprovalTier["4. Human Governance & Cryptographic Lock"]
    HITL --> CANON[Canonical RFC 8785 SHA-256 Hash Lock]
    CANON --> HMAC[HMAC-SHA256 Non-Repudiation Signing]
    HMAC -->|Approved| DISP[Kahn's Topological Wave Dispatcher]
    HMAC -->|Edit / Resubmit| REVERIFY[Bump Plan Version & Revalidate]
    REVERIFY --> GATES
    HMAC -->|Timeout 15m| ESC[Boundary Timer Escalation Brief]
  end

  subgraph ExecutionTier["5. Resilient DAG Wave Execution & Saga Compensation"]
    DISP --> W0[Wave 0: Zero-Dependency Actions]
    W0 --> W1[Wave 1: Dependent Relocations]
    W1 --> W2[Wave 2: Communications & Signage]
    
    subgraph Connectors["Enterprise Connectors"]
      CON1[Twilio SMS Connector]
      CON2[SendGrid Email Connector]
      CON3[OpsChat Slack/Teams Connector]
      CON4[Ticketmaster Scanner Connector]
    end
    W0 & W1 & W2 -.-> Connectors

    W0 & W1 & W2 -->|Permanent Failure| CB[Downstream Circuit Breaker]
    CB --> SAGA[Reverse-Topological Saga Rollback: COMP-ACT-*]
    SAGA --> RELEASE[Release Resource Locks & Escalate]
    
    W0 & W1 & W2 -->|All Waves Succeeded| AUDIT[Immutable Audit Trail Ledger]
    AUDIT --> REPORT[Post-Mortem Incident Artifact Exporter]
  end
```

## 3. Components and responsibilities

| Component | Responsibility | Implementation direction |
|---|---|---|
| **Trigger & Ingestion** | Starts case from operational signal, normalizes payload, performs deduplication and correlation. | Maps to normalized `incident-submission` schema and `case_manager.py`. |
| **Maestro Orchestration** | Owns process state, branching, timer waits, user tasks, and compensation paths. | Standards-compliant ISO/IEC 19510 BPMN 2.0 process definition (`maestro_workflow.bpmn`). |
| **Evidence & Context Layer** | Supplies event schedule, venue zones, capacities, vendor requirements, 3-phase power ratings, and evidence artifacts. | Synthetic JSON fixtures in `synthetic-data/`. |
| **Freshness & Integrity Gate** | Validates schema conformance, 24h operational freshness limit, 1y static policy limit, and future timestamp rejection. | Deterministic checks in `src/validator.py`. |
| **Domain Specialist Agents** | Modular sub-agents for Triage, Crowd Safety, Logistics, and Communications. | Bounded sub-agents in `src/agents/specialists.py`. |
| **Evidence Summarizer** | Extracts verified facts (`evidence_refs`), separates uncertainties, neutralizes prompt injection via delimiters. | Bounded agent in `src/agents/evidence_summarizer.py`. |
| **Recovery Planner** | Generates alternative recovery plans structured as Directed Acyclic Graphs (DAGs) with explicit dependencies. | Bounded agent in `src/agents/recovery_planner.py`. |
| **Deterministic Feasibility Gates** | Verifies physical venue capacity, certified step-free ADA accessibility, schedule overlaps, and 3-phase electrical loads. | Deterministic rule evaluators in `src/validator.py`. |
| **Resource Lock Manager** | Enforces transactional time-window mutex locks preventing concurrent double-booking of venue zones across parallel incidents. | Mutex manager in `src/resource_lock_manager.py`. |
| **Approval Gate** | Presents side-by-side impact matrix; locks plan payload via canonical RFC 8785 SHA-256 hash and HMAC signature. | Presentation and verification in `src/approval_gate.py` and `src/incident_report.py`. |
| **Resilient DAG Wave Engine** | Partitions actions into concurrent execution waves via Kahn's algorithm; applies exponential backoff with jitter. | Execution engine in `src/mock_adapters.py`. |
| **Saga Rollback Coordinator** | On unrecoverable failure, circuit-breaks downstream actions and executes compensating actions (`COMP-ACT-*`) in reverse order. | Reverse-topological rollback coordinator in `src/mock_adapters.py`. |
| **Enterprise Connectors** | Provides typed adapters for Twilio, SendGrid, OpsChat, and Ticketmaster hardware control. | Connector stubs in `src/connectors/`. |
| **Audit & Post-Mortem** | Records immutable append-only JSON ledger and generates formatted post-mortem incident reports. | Implemented in `src/audit_logger.py` and `src/incident_report.py`. |

## 4. Process state

Strict lifecycle: `Received -> Enriched -> Validated -> Analyzed -> PlanReady -> AwaitingApproval -> Approved -> Executing -> Monitoring -> Resolved`.

Alternative terminal or holding states: `NeedsInformation`, `Rejected`, `Escalated`, `PartiallyResolved`, `FailedSafely`, `Cancelled`.

Every transition records an ISO timestamp, actor/system identifier, reason, and correlation ID. FSM guards in `src/case_manager.py` restrict state modifications, and resource locks are coupled to the incident lifecycle.

## 5. Trust boundaries

- All incident descriptions, sensor streams, uploaded attachments, and vendor messages are treated as untrusted input.
- Untrusted inputs are encapsulated within explicit `<UNTRUSTED_...>` boundary tags to prevent prompt injection attacks.
- Agents operate under zero-privilege: they cannot execute system commands, call arbitrary APIs, or mutate process state directly.
- Consequential actions require explicit human authorization secured with canonical RFC 8785 JSON SHA-256 hashing and HMAC signatures.
- Credentials and secrets are kept outside prompts, fixtures, and audit logs.

## 6. Data flow

1. Ingest incident report, normalize payload, verify schema, and deduplicate matching submissions.
2. Load event fixtures (schedule slots, venue zones, accessibility, 3-phase power, vendor requirements).
3. Validate evidence freshness (24h operational limit, clock skew rejection).
4. Run Evidence Summarizer and 4 Domain Specialist Sub-Agents to analyze severity, crowd safety, logistics, and communications.
5. Synthesize DAG recovery plan with explicit prerequisite dependencies.
6. Deterministically evaluate capacity, step-free access, schedule overlaps, and 3-phase electrical compatibility.
7. Acquire transactional time-window mutex resource reservation locks on targeted venue zones.
8. Present candidate plan in Action Center with canonical RFC 8785 SHA-256 hash lock and HMAC non-repudiation signing.
9. Upon approval, dispatch actions using Kahn's topological wave partitioning.
10. Execute actions concurrently within each wave using enterprise connectors (Twilio, SendGrid, OpsChat, Ticketmaster).
11. If an unrecoverable failure occurs, activate circuit breaker and execute reverse-topological Saga rollback (`COMP-ACT-*`).
12. Release resource locks, log immutable audit trail, and export post-mortem incident report.

## 7. Deployment shape for the prototype

```text
UiPath Automation Cloud / Automation Suite Tenant
  Maestro Process: maestro_workflow.bpmn (ISO/IEC 19510 5-Swimlane Collaboration Model)
  Domain Specialists & Agent Tasks: src/agents/specialists.py, recovery_planner.py
  Action Center User Task: RFC 8785 SHA-256 Payload Hash Lock & HMAC Signing
  Integration Service Connectors: src/connectors/ (Twilio, SendGrid, OpsChat, Ticketmaster)
  Data Service & Locking: src/resource_lock_manager.py (Transactional Mutex Locks)

Local Project Assets
  contracts/          JSON Schemas (Draft 2020-12) for all entities and actions
  synthetic-data/     Event, venue zone, schedule, vendor, and evidence artifacts
  prompts/            Versioned Markdown prompts with untrusted boundary delimiters
  evaluations/        Complete 12-scenario test matrix (E-01 through E-12)
  web/                Interactive Visual Operations Console with live Web Crypto SHA-256
  reports/            Exported post-mortem incident reports
  docs/               Comprehensive technical architecture, BPMN traceability, and contest docs
```

## 8. Architecture decisions

| Decision | Rationale |
|---|---|
| **Multi-Agent Specialist Partitioning** | Modularizes complex emergency reasoning into focused domain roles (Triage, Safety, Logistics, Comms) improving auditability and precision. |
| **Transactional Resource Locking** | Eliminates race conditions and double-booking across concurrent multi-incident scenarios via time-window mutex locks. |
| **Kahn's Topological Wave Execution** | Maximizes throughput by executing independent actions concurrently while guaranteeing strict prerequisite ordering. |
| **Reverse-Topological Saga Rollback** | Prevents physical venues and digital systems from remaining in an inconsistent partial state upon execution failure. |
| **Canonical RFC 8785 SHA-256 Hash Lock** | Guarantees tamper detection and prevents authorization bypass between human sign-off and action dispatch. |
| **HMAC-SHA256 Non-Repudiation** | Mathematically binds the authorized reviewer's identity to the exact payload hash. |
| **Enterprise Connector Stubs** | Provides production-ready integration contracts for Twilio, SendGrid, OpsChat, and Ticketmaster without sending live alerts during testing. |
| **ISO/IEC 19510 BPMN 2.0 Standardization** | Enables seamless import into enterprise UiPath Maestro canvases with full diagram interchange (BPMNDI). |
