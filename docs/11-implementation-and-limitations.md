# Implementation Details and Known Limitations

**Project:** EventRescue Maestro  
**Document:** Final Implementation Architecture & Operational Boundaries  
**Date:** 2026-11-23  

---

## 1. System Architecture and Component Map

EventRescue Maestro implements a hybrid agentic architecture: **probabilistic reasoning for evidence interpretation, specialist evaluation, and plan generation**, paired with **deterministic logic for control flow, physical safety constraints, cryptographic approvals, transactional locking, and resilient execution**.

```
+-----------------------------------------------------------------------------------+
|                            EVENTRESCUE MAESTRO CORE                               |
+-----------------------------------------------------------------------------------+
| 1. Ingestion Gateway & Correlation (src/case_manager.py)                          |
|    - Schema Validation: contracts/incident-submission.schema.json                 |
|    - Deduplication: Ingestion ID mapping (Scenario E-11)                          |
|    - Correlation: Assigns Case ID (e.g. CASE-SUMMERFEST-2026-ADFFA5)              |
|      and Correlation ID (e.g. CORR-C31042B11E)                                    |
+-----------------------------------------+-----------------------------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
| 2. Context Enrichment & Safety Validation (src/validator.py)                      |
|    - Context: Loads events, venue zones, schedule slots, vendors                  |
|    - Evidence Store: synthetic-data/evidence/*.json                               |
|    - Two-Sided Freshness Gate: 24h limit on dynamic signals; 1y on static policies|
|    - Rejection of future timestamps (clock skew defense, E-05, E-13)               |
+-----------------------------------------+-----------------------------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
| 3. Multi-Agent Domain Specialist Ecosystem (src/agents/)                          |
|    - Domain Specialists (src/agents/specialists.py):                              |
|      * TriageSpecialistAgent: Incident severity, urgency, and zone impact triage   |
|      * CrowdSafetySpecialistAgent: Zone capacity headrooms & ADA step-free access |
|      * LogisticsSpecialistAgent: Vendor 3-phase electrical power compatibility    |
|      * CommunicationsSpecialistAgent: Multi-channel advisory drafting             |
|    - Evidence Summarizer (src/agents/evidence_summarizer.py):                      |
|      * Untrusted Data Boundary: Separates untrusted inputs with delimiters (E-04)  |
|      * Fact Synthesis: Cites evidence_refs, confidence, uncertainties             |
|      * Malformed JSON Repair: Bounded single-attempt schema repair loop (E-06)     |
|    - Recovery Planner (src/agents/recovery_planner.py):                           |
|      * Candidate Options: Structured options with trade-offs & assumptions        |
|      * DAG Action Sequencing: depends_on prerequisite modeling                    |
|      * Human Oversight Enforcement: Mandates requires_human_review = True         |
+-----------------------------------------+-----------------------------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
| 4. Deterministic Feasibility & Safety Gates (src/validator.py)                     |
|    - Capacity Check: Venue zone capacity >= audience estimate (E-02)              |
|    - Certified Accessibility Check: Step-free ramp/elevator access (E-03)         |
|    - Cumulative Schedule Overlap Check: Prevents crowd crushing concurrency       |
|    - 3-Phase Electrical Load Compatibility: Matches 32A/63A requirements (E-16)   |
|    - DAG Cycle Check: 3-state Depth-first search (DFS) acyclic validation         |
|    - Action Allowlist: Restricts execution to authorized polymorphic action schemas|
+-----------------------------------------+-----------------------------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
| 5. Action Center Approval & Resource Lock Gate (src/approval_gate.py & locks)     |
|    - Transactional ResourceLockManager (src/resource_lock_manager.py):            |
|      * Time-window mutex reservation locks preventing zone double-booking (E-15)  |
|      * FSM State Transition Guard: Restricts execution to PlanReady/Approved      |
|    - Human Review Presentation: src/incident_report.py (Action Center Review)     |
|    - Cryptographic Payload Lock: Canonical RFC 8785 SHA-256 payload hash (E-09)   |
|    - Non-Repudiation Signature: HMAC-SHA256 signature bound to reviewer (E-17)    |
|    - Plan Version Invalidation: Operator plan edits bump version and reset hash   |
|    - Timeout Escalation: src/escalation.py (Safe escalation without action, E-10) |
+-----------------------------------------+-----------------------------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
| 6. Resilient DAG Wave Execution & Connectors (src/mock_adapters.py & connectors/) |
|    - Kahn's Topological Wave Engine: Concurrent parallel wave batch execution     |
|    - Reverse-Topological Saga Rollback: Compensating actions (COMP-ACT-*) on fail |
|    - Enterprise Connectors (src/connectors/): Twilio, SendGrid, OpsChat, Scanners |
|    - Idempotency Cache: Deduplicates repeated execution using idempotency_key     |
|    - Fault Recovery: Bounded exponential backoff with jitter on 503 errors (E-07) |
|    - Downstream Circuit Breaker: Permanent failure pauses dependents (E-08)       |
+-----------------------------------------+-----------------------------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
| 7. Audit & Post-Mortem Reporting (src/audit_logger.py & incident_report.py)       |
|    - Immutable Ledger: contracts/case-audit-trail.schema.json                     |
|    - Artifact Generation: reports/POST_MORTEM_CASE-SUMMERFEST-2026-ADFFA5.md      |
+-----------------------------------------------------------------------------------+
```

---

## 2. UiPath Maestro Platform Mapping

When mapping EventRescue Maestro to a UiPath Automation Cloud tenant:

| Conceptual Component | Prototype Module | Target UiPath Platform Facility |
|---|---|---|
| **Incident Trigger** | `case_manager.ingest_incident` | UiPath Start Form / Webhook Start Event |
| **Orchestration State** | `case_manager.py` state machine | UiPath Maestro BPMN Process Canvas (`maestro_workflow.bpmn`) |
| **Validation & Feasibility** | `validator.py` | Maestro Service Tasks (Python / C# Activities) |
| **Domain Specialists** | `specialists.py` | Specialized Maestro Agent Tasks (Triage, Safety, Logistics, Comms) |
| **Evidence & Plan Synthesis** | `evidence_summarizer.py`, `recovery_planner.py` | Maestro Agent Tasks / UiPath GenAI Integration |
| **Resource Concurrency** | `resource_lock_manager.py` | UiPath Data Service Transactional Entity Locks |
| **Human Review Gate** | `IncidentReportGenerator.render_review_screen` | Maestro User Task / UiPath Action Center |
| **Integration Connectors** | `src/connectors/` & `mock_adapters.py` | UiPath Integration Service Connectors (Twilio, SendGrid, Slack, Ticketmaster) |
| **Escalation Notification** | `escalation.py` | UiPath Integration Service Alerts (Twilio/Slack/Teams) |
| **Audit Ledger** | `audit_logger.py` | UiPath Data Service / Maestro Case History |

---

## 3. Known Limitations & Production Readiness Roadmap

### Retired Prototype Limitations
1. **[RETIRED] External Action Connector Stubs (Formerly Limitation #1):**
   - *Status:* Implemented & Verified in `src/connectors/` and `tests/test_connectors.py`.
   - *Resolution:* Full typed connector stubs have been built for Twilio (`TwilioSMSConnector`), SendGrid (`SendGridEmailConnector`), Slack/Teams (`OpsChatConnector`), and Ticketmaster (`TicketmasterAPIConnector`). These adapters validate payload structures, format vendor-specific requests, and simulate production HTTP response codes with full unit test coverage.
2. **[RETIRED] Multi-Incident Concurrent Resource Locking (Formerly Limitation #3):**
   - *Status:* Implemented & Verified in `src/resource_lock_manager.py` and `tests/test_resource_locks.py`.
   - *Resolution:* The platform now includes an active `ResourceLockManager` providing time-window mutex locks across concurrent incidents. If two incidents attempt to allocate or relocate activities into the same physical venue zone with overlapping time ranges, the conflict is immediately caught and rejected. Strict FSM guards guarantee locks are released upon resolution or Saga compensation.

### Remaining Roadmap for Production Deployment
1. **Hosted Enterprise LLM Gateway Connectivity:**
   - *Current State:* The platform includes dual-mode LLM connectivity (`src/agents/llm_client.py`). It natively connects to live Google Gemini API endpoints when `GEMINI_API_KEY` is present, and seamlessly falls back to high-fidelity deterministic synthesis for offline testing.
   - *Production Path:* Connect to enterprise-managed model endpoints (e.g., Gemini 1.5 Pro, Claude 3.5 Sonnet) through the UiPath AI Gateway with enterprise rate limiting and token metering.
2. **Real-Time IoT Sensor Ingestion Pipeline:**
   - *Current State:* Incident telemetry is ingested via standard JSON schema contracts from synthetic feeds.
   - *Production Path:* Bind UiPath Integration Service webhooks directly to physical turnstile MQTT brokers, perimeter crowd-density optical sensors, and live weather radar API feeds.
