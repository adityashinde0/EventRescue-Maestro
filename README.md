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
# 1. Run the full automated unit and integration test suite (28 tests)
python -m unittest discover tests

# 2. Run the contracts and referential integrity verifier (41 checks)
python scripts/verify_phase1_contracts.py

# 3. Run all evaluation scenarios end-to-end via the CLI runner
python scripts/run_event_rescue.py --all

# 4. Run an individual scenario (e.g. Happy Path Showcase)
python scripts/run_event_rescue.py --scenario E-01

# 5. Open the Interactive Visual Operations Dashboard
# Double-click web/index.html or open it in any web browser
```

---

### Project Repository Structure

```text
UIPath_project/
├── contracts/          # Strict JSON schemas (Ingestion, Agents, Actions, Approvals, Audit)
├── docs/               # Complete technical and contest documentation (01 through 13)
├── evaluations/        # Scenario matrix & input specifications (E-01 to E-12)
├── prompts/            # Versioned Markdown system prompts with untrusted boundaries
├── reports/            # Generated post-mortem incident documentation
├── scripts/            # CLI demo runner & contract verification harness
├── src/                # Deterministic core & bounded agent package
│   ├── agents/         # Evidence Summarizer, Recovery Planner & Gemini Dual-Client
│   ├── connectors/     # Production UiPath Integration Service connector stubs
│   ├── approval_gate.py# Cryptographic hash lock & version verification
│   ├── audit_logger.py # Immutable audit logging ledger
│   ├── case_manager.py # State machine & orchestration engine
│   ├── escalation.py   # Operational escalation manager & brief generator
│   ├── incident_report.py # Review presentation & post-mortem generator
│   ├── mock_adapters.py# Mock action adapters with idempotency & retries
│   ├── resource_lock_manager.py # Multi-incident resource reservation lock
│   └── validator.py    # Schema, freshness, DAG, capacity, & access gates
├── synthetic-data/     # Fictional festival catalog & granular evidence store
├── tests/              # 28 automated unit & integration tests
├── web/                # Interactive Visual Operations Web Dashboard
├── maestro_workflow.bpmn # Native UiPath Maestro BPMN 2.0 XML Process Definition
├── BUILD_LOG.md        # 6-iteration coding agent collaboration record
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
- [BUILD_LOG.md](BUILD_LOG.md) – Five-iteration coding agent collaboration record

---

### Important Implementation & Privacy Note

All event, venue, vendor, attendee count, and incident data in this project is **100% synthetic**. No real personal contact information, live external notification channels, or platform secrets are included. All external actions run against simulated adapters to guarantee safety and repeatability.
