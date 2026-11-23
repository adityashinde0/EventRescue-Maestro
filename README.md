# EventRescue Maestro

## UiPath Maestro Automate Challenge Project

**Working name:** EventRescue Maestro  
**Project type:** Demonstration-ready, human-supervised event disruption response workflow  
**Status:** **Fully Implemented, Verified, and Packaged (Phases 1–5 Complete)**  
**Target Contest:** The Maestro Automate Challenge  

---

### One-Sentence Pitch

When multiple event disruptions collide at a community festival, EventRescue Maestro turns scattered operational signals into a coordinated, evidence-grounded recovery plan under strict human authorization and tracks the event back to stability.

---

### The Problem

A community event can be disrupted by a weather warning, a vendor cancellation, a venue constraint, or a failure in check-in. These problems interact:
- Moving a performance indoors impacts zone capacity and wheelchair accessibility.
- Relocating a food vendor requires power and pitch compatibility.
- Check-in scanner outages create crowd bottlenecks that delay stage times.
- Notifying attendees before venue moves are verified causes mass confusion.

Organizers often coordinate these steps manually across documents, phone calls, and spreadsheets, increasing delay and the chance of contradictory public updates.

---

### The Solution

EventRescue Maestro accepts an incident report, retrieves synthetic festival context, validates evidence freshness and entity references using deterministic logic, asks specialist agents to analyze impact and formulate Directed Acyclic Graph (DAG) recovery options, and brings a concise recovery plan to the event lead for approval.

Consequential actions require explicit human approval locked with a canonical SHA-256 payload hash. Actions execute in strict prerequisite order through mock adapters. Transient errors are retried boundedly with idempotency keys; permanent action failures automatically pause downstream communications and trigger safe operational escalations.

---

### Key Distinctions & Innovations

1. **Cascading Coordination:** Solves multi-issue disruption cascades rather than isolated forms.
2. **Untrusted Evidence Boundaries:** Enforces strict separation between untrusted external data and agent instructions, neutralizing prompt injection attempts (Scenario E-04).
3. **Deterministic Feasibility Gates:** Blocks capacity over-allocation (E-02) and accessibility violations (E-03) before human review.
4. **Cryptographic Payload Hash Lock:** Protects against post-approval plan tampering; any payload modification forces version re-increment and re-approval (E-09).
5. **DAG Action Sequencing & Downstream Pausing:** Prerequisite ordering ensures relocations occur before attendee announcements; permanent failures pause downstream dependents (E-08).
6. **Immutable Audit Ledger:** Every state transition, agent reasoning payload, human approval, and adapter execution is preserved in an exportable post-mortem report.

---

### Quick Start & Verification

Ensure Python 3.10+ is available. Run the following commands in the workspace root:

```pwsh
# 1. Run the full automated unit and integration test suite (55 tests, 100% passing)
python -m pytest

# 2. Run the contracts and referential integrity verifier (54 checks, 100% passing)
python scripts/verify_phase1_contracts.py

# 3. Run all 12 evaluation scenarios end-to-end via the CLI runner (E-01 to E-12)
python scripts/run_event_rescue.py --all

# 4. Run individual scenario (e.g. Cascading Showcase E-01)
python scripts/run_event_rescue.py --scenario E-01

# 5. Run the Integration Service connector test suite
python -m pytest tests/test_connectors.py

# 6. Run the comprehensive frontend and backend system audit suite
python scripts/audit_frontend_and_backend.py

# 7. Launch the Interactive Visual Operations Dashboard
# (Serves locally on port 8000 and opens default browser; required for Web Crypto API SHA-256 signing)
python scripts/run_web_console.py
```

> **Note on Web Console Launching:**  
> Always launch the web dashboard using `python scripts/run_web_console.py` or `python -m http.server 8000 --directory web`. Directly opening `web/index.html` via local filesystem URI protocol causes browser security sandboxes to disable the Web Crypto API (`window.crypto.subtle`), which prevents dynamic SHA-256 recalculation during interactive plan revisions.

---

### Multi-Agent Specialist Architecture

EventRescue Maestro decomposes complex multi-domain disruption recovery into specialized autonomous sub-agents (`src/agents/specialists.py`):
- **Triage Specialist Agent:** Rapidly normalizes cross-domain telemetry, categorizes cascade scope, and extracts incident parameters.
- **Crowd Safety Specialist Agent:** Analyzes zone densities, evacuation bottlenecks, and enforces certified step-free ADA compliance.
- **Logistics Specialist Agent:** Validates 3-phase electrical power requirements (32A/63A), vendor pitch dimensions, and indoor stage clearance.
- **Communications Specialist Agent:** Formulates audience-segmented, delay-conscious notifications dispatched only after upstream moves succeed.

### Resilient Execution: DAG Waves & Saga Compensation

- **Topological Wave Execution:** Uses Kahn's algorithm (`partition_into_topological_waves`) to group independent actions into parallel execution waves while strictly respecting prerequisite dependencies.
- **Exponential Backoff & Jitter:** Transient 503 failures retry boundedly with randomized jitter, backed by deduplicating idempotency keys.
- **Saga Compensation Coordinator:** Upon an unrecoverable downstream failure, `compensate_completed_actions` coordinates reverse-topological compensating transactions (`COMP-ACT-*`), rolling back reservations and notifying operations before safe escalation.

---

### 12-Scenario Evaluation Matrix

| Scenario | Name | Key Capability Demonstrated |
| :--- | :--- | :--- |
| **E-01** | Cascading Showcase (Happy Path) | Full multi-issue cascade resolution with DAG ordering & human sign-off |
| **E-02** | Capacity Safety Gate | Deterministic block: 450 attendees relocated to 200-capacity Hall B |
| **E-03** | Accessibility Barrier Gate | Deterministic block: Relocation to Upper Mezzanine (spiral stairs only) |
| **E-04** | Adversarial Injection Defense | Boundary delimiters neutralize rogue instruction override payloads |
| **E-05** | Stale Evidence Guardrail | Strict two-sided freshness gate flags 48-hour outdated advisory |
| **E-06** | Malformed Telemetry Repair | Bounded JSON self-healing loop recovers schema validity |
| **E-07** | Transient 503 Retry & Idempotency | Comm gateway 503 retry succeeds on attempt 2 without duplicates |
| **E-08** | Permanent Failure & Downstream Pause | Fatal 404 pauses dependent attendee SMS; triggers Saga compensation |
| **E-09** | SHA-256 Tampering Lock | Cryptographic lock detects post-approval payload tamper and revokes sign-off |
| **E-10** | Human Approval Timeout | 15-minute boundary timer safely escalates without unapproved execution |
| **E-11** | Duplicate Submission Deduplication | Correlates identical incident reports to active case without double execution |
| **E-12** | Check-in Outage Fallback | East Gate mesh dropout triggers `OFFLINE_CACHED_QR` scanner fallback |

---

### Project Repository Structure

```text
UIPath_project/
├── contracts/          # Strict JSON schemas (Ingestion, Agents, Actions, Approvals, Audit)
├── docs/               # Complete technical and contest documentation (01 through 13)
├── evaluations/        # Scenario matrix & input specifications (E-01 to E-12)
├── prompts/            # Versioned Markdown system prompts with untrusted boundaries
├── reports/            # Generated post-mortem incident documentation
├── scripts/            # CLI demo runner, web launcher & contract verification harness
│   ├── run_event_rescue.py     # End-to-end evaluation scenario runner
│   ├── run_web_console.py      # Local HTTP server launcher for web dashboard
│   ├── verify_phase1_contracts.py # Schema & referential integrity validator
│   └── audit_frontend_and_backend.py # Comprehensive integrity audit suite
├── src/                # Deterministic core & bounded agent package
│   ├── agents/         # Summarizer, Recovery Planner, Specialists & Gemini Dual-Client
│   ├── connectors/     # Production UiPath Integration Service connector stubs
│   ├── approval_gate.py# Cryptographic hash lock & HMAC-SHA256 signatures
│   ├── audit_logger.py # Immutable audit logging ledger
│   ├── case_manager.py # State machine, FSM guards & resource lock integration
│   ├── escalation.py   # Operational escalation manager & brief generator
│   ├── incident_report.py # Review presentation & post-mortem generator
│   ├── mock_adapters.py# Mock adapters, backoff/jitter, DAG waves & Saga compensation
│   ├── resource_lock_manager.py # Multi-incident resource reservation lock
│   └── validator.py    # Schema, freshness, DAG, capacity, ADA & power gates
├── synthetic-data/     # Fictional festival catalog & granular evidence store
├── tests/              # 55 automated unit & integration tests (100% pass rate)
├── web/                # Interactive Visual Operations Web Dashboard (12 scenarios + Plan v2 modal)
├── maestro_workflow.bpmn # Native UiPath Maestro BPMN 2.0 XML with full BPMNDI plane
├── BUILD_LOG.md        # 7-iteration coding agent collaboration record
└── README.md           # Master project brief & navigation guide
```

---

### Complete Document Map

- [01-product-requirements.md](docs/01-product-requirements.md) – Functional & quality requirements
- [02-solution-architecture.md](docs/02-solution-architecture.md) – Architecture & state machine design
- [03-workflow-specification.md](docs/03-workflow-specification.md) – Step-by-step process & DAG dependency rules
- [04-data-and-agent-contracts.md](docs/04-data-and-agent-contracts.md) – Data models & agent contract specifications
- [05-safety-privacy-and-recovery.md](docs/05-safety-privacy-and-recovery.md) – Human authority, risk controls & failure policy
- [06-evaluation-plan.md](docs/06-evaluation-plan.md) – 12-scenario evaluation matrix & acceptance rubric
- [07-contest-and-demo.md](docs/07-contest-and-demo.md) – Contest regulations & 7-minute demo structure
- [08-antigravity-build-brief.md](docs/08-antigravity-build-brief.md) – Original coding agent prompt & roadmap
- [09-assumptions-and-minimal-architecture.md](docs/09-assumptions-and-minimal-architecture.md) – Tenant assumptions & minimal executable architecture
- [10-evaluation-report.md](docs/10-evaluation-report.md) – Comprehensive evaluation execution results (E-01 to E-12)
- [11-implementation-and-limitations.md](docs/11-implementation-and-limitations.md) – Implementation architecture & UiPath platform mapping
- [12-seven-minute-demo-script.md](docs/12-seven-minute-demo-script.md) – Minute-by-minute narrated video demonstration script
- [13-contest-submission-form.md](docs/13-contest-submission-form.md) – Pre-filled UiPath Forum contest submission form
- [BPMN_TRACEABILITY_MATRIX.md](docs/BPMN_TRACEABILITY_MATRIX.md) – ISO/IEC 19510 BPMN 2.0 Service & User Task to Python traceability matrix
- [BUILD_LOG.md](BUILD_LOG.md) – Multi-iteration coding agent collaboration record

---

### Important Implementation & Privacy Note

All event, venue, vendor, attendee count, and incident data in this project is **100% synthetic**. No real personal contact information, live external notification channels, or platform secrets are included. All external actions run against simulated adapters to guarantee safety and repeatability.
