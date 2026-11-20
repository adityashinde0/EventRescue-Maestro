# Implementation Details and Known Limitations

**Project:** EventRescue Maestro  
**Document:** Final Implementation Architecture & Operational Boundaries  
**Date:** 2026-11-19  

---

## 1. System Architecture and Component Map

EventRescue Maestro implements a hybrid agentic architecture: **probabilistic reasoning for evidence interpretation and planning**, paired with **deterministic logic for control flow, safety constraints, cryptographic approvals, and execution resilience**.

```
+-----------------------------------------------------------------------------------+
|                            EVENTRESCUE MAESTRO CORE                               |
+-----------------------------------------------------------------------------------+
| 1. Ingestion Gateway (src/case_manager.py)                                        |
|    - Schema Validation: contracts/incident-submission.schema.json                 |
|    - Deduplication: Ingestion ID mapping (Scenario E-11)                          |
|    - Correlation: Assigns Case ID (CASE-XXXX) & Correlation ID (CORR-XXXX)       |
+-----------------------------------------+-----------------------------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
| 2. Context Enrichment & Validation (src/validator.py)                             |
|    - Context: Loads events, venue zones, schedule slots, vendors                  |
|    - Evidence Store: synthetic-data/evidence/*.json                               |
|    - Freshness Gate: 24h limit on dynamic signals; 1y on static policies (E-05)   |
+-----------------------------------------+-----------------------------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
| 3. Bounded Agent Layer (src/agents/)                                              |
|    - Evidence Summarizer (src/agents/evidence_summarizer.py):                      |
|      * Untrusted Data Boundary: Separates evidence data from instructions (E-04)   |
|      * Fact Synthesis: Cites evidence_refs, confidence, uncertainties             |
|      * Automated Repair: Single-attempt schema repair loop (E-06)                 |
|    - Recovery Planner (src/agents/recovery_planner.py):                           |
|      * Candidate Options: Structured options with trade-offs & assumptions        |
|      * DAG Action Sequencing: depends_on prerequisite modeling                    |
|      * Human Oversight Enforcement: Mandates requires_human_review = True         |
+-----------------------------------------+-----------------------------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
| 4. Deterministic Feasibility Gates (src/validator.py)                             |
|    - Capacity Check: Venue zone capacity >= audience estimate (E-02)              |
|    - Accessibility Check: Step-free / wheelchair compliance validation (E-03)     |
|    - DAG Cycle Check: Depth-first search (DFS) acyclic validation                 |
|    - Action Allowlist: Restricts execution to authorized action contracts         |
+-----------------------------------------+-----------------------------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
| 5. Human-in-the-Loop Approval Gate (src/approval_gate.py)                         |
|    - Presentation: src/incident_report.py (Action Center Review Screen)          |
|    - Cryptographic Payload Lock: Canonical SHA-256 hash comparison (E-09)        |
|    - Version Integrity: Prevents execution on stale plan versions                 |
|    - Timeout Escalation: src/escalation.py (Safe escalation without action, E-10) |
+-----------------------------------------+-----------------------------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
| 6. Controlled Action Adapters (src/mock_adapters.py)                              |
|    - Adapters: Zone Coordinator, Schedule, Vendor, Check-in, Comms, Safety        |
|    - Idempotency Cache: deduplicates repeated execution using idempotency_key     |
|    - Fault Recovery: Bounded exponential retry on transient 503 errors (E-07)     |
|    - Downstream Pausing: Permanent failure pauses dependent actions (E-08)        |
+-----------------------------------------+-----------------------------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
| 7. Audit & Post-Mortem Reporting (src/audit_logger.py & incident_report.py)       |
|    - Ledger: contracts/case-audit-trail.schema.json                               |
|    - Artifact Generation: reports/POST_MORTEM_<case_id>.md                        |
+-----------------------------------------------------------------------------------+
```

---

## 2. UiPath Maestro Platform Mapping

When mapping EventRescue Maestro to a UiPath Automation Cloud tenant:

| Conceptual Component | Prototype Module | Target UiPath Platform Facility |
|---|---|---|
| **Incident Trigger** | `case_manager.ingest_incident` | UiPath Start Form / Webhook Start Event |
| **Orchestration State** | `case_manager.py` state machine | UiPath Maestro BPMN Process Canvas |
| **Validation & Feasibility** | `validator.py` | Maestro Service Tasks (Python / C# Activities) |
| **Specialist Agents** | `evidence_summarizer.py`, `recovery_planner.py` | Maestro Agent Tasks / UiPath GenAI Integration |
| **Human Review Gate** | `IncidentReportGenerator.render_review_screen` | Maestro User Task / UiPath Action Center |
| **Action Adapters** | `mock_adapters.py` | UiPath Integration Service / API Automations |
| **Escalation Notification** | `escalation.py` | UiPath Integration Service (Twilio/Slack/Teams) |
| **Audit Ledger** | `audit_logger.py` | UiPath Data Service / Maestro Case History |

---

## 3. Known Limitations & Production Readiness Roadmap

### Limitations in Current Prototype
1. **Simulated External Action Adapters:**
   - *Current State:* External notifications (SMS broadcasts, digital signage updates, ticket scanner sync) run against mock adapters.
   - *Rationale:* Protects real-world contacts from receiving synthetic emergency messages during contest evaluation.
   - *Production Path:* Replace mock adapters with certified UiPath Integration Service connectors (e.g. Twilio for SMS, SendGrid for Email, Eventbrite/Ticketmaster API for check-in sync).
2. **Deterministic Fallback Engine:**
   - *Current State:* Agent components include high-fidelity deterministic synthesis fallbacks to guarantee repeatable, offline execution without requiring third-party API keys or incurring token charges during testing.
   - *Production Path:* Connect to hosted models (e.g., Gemini 1.5 Pro or Claude 3.5 Sonnet) via UiPath AI Gateway.
3. **Single-Tenant Serial Resource Allocation:**
   - *Current State:* Venue zone bookings are validated for single incidents serially.
   - *Production Path:* Implement distributed row locking or transactional reservations in UiPath Data Service for multi-incident concurrent scaling.
