# EventRescue Maestro

**Human-supervised autonomous crisis coordination for live events — built for the UiPath Maestro Automate Challenge.**

When overlapping disruptions hit a live festival (severe weather, flooded vendor power, inaccessible fallback venues, check-in scanner outages), **EventRescue Maestro** ingests scattered operational signals, runs deterministic safety and integrity gates, coordinates multi-agent recovery planning, enforces cryptographic human sign-off, and executes actions in strict dependency order with rollback protection.

---

## Architecture Overview

```mermaid
flowchart LR
    A["1. Ingest & Deduplicate<br/>(CaseManager / E-11)"] --> B["2. Enrich & Delimit<br/>(Nonce Boundaries / E-04)"]
    B --> C["3. Specialist Agents<br/>(Triage, Safety, Logistics, Comms)"]
    C --> D["4. Deterministic Gates<br/>(Schema, Freshness, Cap, ADA, DAG)"]
    D --> E["5. Human Sign-Off<br/>(SHA-256 Lock + HMAC / E-09)"]
    E --> F["6. Wave Execution<br/>(Retries, Idempotency & Saga / E-07, E-08)"]
```

---

## Key Capabilities

- **Cascading Multi-Domain Coordination:** Resolves interdependent stage, vendor, accessibility, and check-in disruptions rather than isolated single-form tickets (`src/case_manager.py`).
- **Untrusted Evidence Boundaries & Self-Healing:** Wraps external telemetry in dynamic nonce delimiters (`src/agents/prompt_loader.py`) to neutralize prompt injection payloads (`E-04`) and repairs malformed JSON telemetry within bounded retries (`E-06`).
- **Deterministic Feasibility & Freshness Gates:** Enforces JSON Schema Draft 2020-12 contracts (`contracts/`), two-sided timestamp freshness (`E-05`), venue capacity limits (`E-02`), certified step-free accessibility (`STEP_FREE`, `RAMP_ACCESS`, `ELEVATOR`, `E-03`), electrical power compatibility, and DAG acyclicity (`src/validator.py`).
- **Multi-Agent Specialist Architecture:** Coordinates `TriageSpecialistAgent`, `CrowdSafetySpecialistAgent`, `LogisticsSpecialistAgent`, and `CommunicationsSpecialistAgent` (`src/agents/specialists.py`), backed by dual-mode `LLMClient` (`src/agents/llm_client.py`) supporting live Gemini API calls via `GEMINI_API_KEY` or deterministic offline synthesis.
- **Cryptographic Approval Gate:** Binds human authorization to the exact canonical SHA-256 payload hash and HMAC-SHA256 signature (`src/approval_gate.py`). Any post-approval modification triggers a hash mismatch, revokes prior approval, and forces Plan v2 re-authorization (`E-09`).
- **Resilient Topological Execution & Saga Compensation:** Groups independent actions into topological waves via Kahn's algorithm (`partition_into_topological_waves`), applies exponential backoff with jitter and idempotency keys (`E-07`), pauses downstream dependents on permanent failures (`E-08`), and executes reverse-topological compensating rollbacks (`compensate_completed_actions`) alongside zone reservation locks (`src/mock_adapters.py`, `src/resource_lock_manager.py`).
- **Interactive Web Operations Console (`web/`):**
  - **Overview Landing Stage:** Clean 3D cyber-physical architecture diorama with hover-only telemetry hotspots and a 4-stage pipeline bar (`01. INGEST` → `02. PLAN` → `03. APPROVE` → `04. SOLVE`).
  - **Operations Command Center:** Supports all 12 evaluation scenarios (`E-01`–`E-12`), live step-by-step DAG playback simulation, deterministic safety-gate enforcement on `Approve plan`, an interactive **Edit Recovery Plan (Plan v2)** modal with real-time Web Crypto SHA-256 recalculation and venue capacity/accessibility checks, `Request info` escalation, and exportable Markdown post-mortem reports.

---

## Prerequisites

- **Python:** 3.10+
- **Python Dependencies:** `jsonschema` and `referencing` (used by `src/validator.py` for Draft 2020-12 JSON Schema validation). Optional: `pytest` for pytest test execution.
- **Optional LLM Credentials:** Set `GEMINI_API_KEY` to enable live Gemini calls; without it, the system automatically uses deterministic offline synthesis.

```bash
pip install jsonschema referencing pytest
```

---

## Quick Start & Verification

Run the following commands from the repository root:

```bash
# 1. Run all 55 unit & integration tests (standard library unittest or pytest)
python -m unittest discover tests
# or:
python -m pytest

# 2. Run the Phase 1 schema & referential integrity verifier (54/54 checks)
python scripts/verify_phase1_contracts.py

# 3. Run all 12 evaluation scenarios end-to-end via the CLI runner (E-01 to E-12)
python scripts/run_event_rescue.py --all

# 4. Run a single scenario with verbose execution trace (e.g., E-01)
python scripts/run_event_rescue.py --scenario E-01

# 5. Run the Integration Service connector unit tests
python -m unittest tests/test_connectors.py

# 6. Run the combined frontend + backend audit suite
python scripts/audit_frontend_and_backend.py

# 7. Validate all 12 scenario definitions in web/app.js
python scripts/verify_all_scenarios_frontend.py

# 8. Launch the Interactive Web Operations Console (serves over HTTP for Web Crypto SHA-256)
python scripts/run_web_console.py
```

> **Note on Launching the Web Console:**  
> Always serve `web/` over HTTP using `python scripts/run_web_console.py` (supports `--port`, `--host`, and `--no-browser`) or `python -m http.server 8000 --directory web`. Opening `web/index.html` directly via `file://` restricts `window.crypto.subtle` in most browsers, preventing dynamic SHA-256 recalculation in the Plan v2 modal.

---

## 12-Scenario Evaluation Matrix

| Scenario | Name | Key Capability Demonstrated |
| :--- | :--- | :--- |
| **E-01** | Cascading Showcase (Happy Path) | Full multi-issue cascade resolution with DAG ordering & human sign-off |
| **E-02** | Capacity Safety Gate | Deterministic block when relocating 450 attendees to 200-capacity Hall B |
| **E-03** | Accessibility Barrier Gate | Deterministic block when selecting non-accessible Upper Mezzanine Lounge C |
| **E-04** | Adversarial Injection Defense | Dynamic nonce delimiters isolate rogue override instructions as inert data |
| **E-05** | Stale Evidence Guardrail | Two-sided freshness gate flags 48-hour outdated weather advisory |
| **E-06** | Malformed Telemetry Repair | Bounded JSON repair loop restores schema validity |
| **E-07** | Transient 503 Retry & Idempotency | Comms gateway 503 retry succeeds on attempt 2 with zero duplicates |
| **E-08** | Permanent Failure & Downstream Pause | Fatal 404 pauses dependent attendee SMS & triggers Saga compensation |
| **E-09** | SHA-256 Tampering Lock | Cryptographic lock detects post-approval modification & revokes authorization |
| **E-10** | Human Approval Timeout | 15-minute boundary timer safely escalates with zero unapproved actions |
| **E-11** | Duplicate Submission Deduplication | Correlates duplicate reports to the active case without double execution |
| **E-12** | Check-in Outage Fallback | East Gate mesh packet drop triggers `OFFLINE_CACHED_QR` scanner fallback |

---

## Repository Structure

```text
EventRescue-Maestro/
├── contracts/                         # Draft 2020-12 JSON Schemas (7 contracts)
│   ├── action-result.schema.json
│   ├── case-audit-trail.schema.json
│   ├── evidence-summary.schema.json
│   ├── human-approval.schema.json
│   ├── incident-submission.schema.json
│   ├── proposed-action.schema.json
│   └── recovery-plan.schema.json
├── docs/                              # Architecture, specs, evaluation, and submission docs
├── evaluations/
│   └── scenarios.json                 # 12 evaluation scenario specifications (E-01 to E-12)
├── prompts/                           # Versioned agent prompt templates with boundary rules
│   ├── evidence-summarizer.v1.md
│   └── recovery-planner.v1.md
├── reports/                           # Generated Markdown post-mortem incident reports
├── scripts/                           # CLI runner, web launcher, and verification harnesses
│   ├── audit_frontend_and_backend.py  # Combined frontend DOM/scenario & backend audit suite
│   ├── run_event_rescue.py            # End-to-end CLI evaluation runner (--all / --scenario)
│   ├── run_web_console.py             # Resilient local HTTP launcher for web/
│   ├── verify_all_scenarios_frontend.py # Validates E-01–E-12 definitions in web/app.js
│   ├── verify_phase1_contracts.py     # Schema & referential integrity verifier (54 checks)
│   └── verify_web_live_cdp.py         # HTTP 200 verification against running port 8000 server
├── src/                               # Core orchestration engine, gates, and agents
│   ├── agents/                        # Evidence summarizer, planner, specialists & LLM client
│   ├── connectors/                    # Simulated UiPath Integration Service connector interfaces
│   ├── approval_gate.py               # Canonical SHA-256 lock & HMAC-SHA256 signatures
│   ├── audit_logger.py                # Append-only case audit logger
│   ├── case_manager.py                # Case lifecycle FSM, enrichment & execution coordinator
│   ├── escalation.py                  # Escalation brief generator & timeout/failure handler
│   ├── incident_report.py             # Human review payload & post-mortem report generator
│   ├── mock_adapters.py               # Mock adapters, retries, DAG waves & Saga compensation
│   ├── resource_lock_manager.py       # Multi-incident zone reservation lock manager
│   └── validator.py                   # Schema, freshness, capacity, ADA, power & DAG validator
├── synthetic-data/                    # 100% synthetic festival venue, vendor & evidence store
├── tests/                             # 55 automated unit & integration tests across 9 modules
├── web/                               # Interactive Operations Console (HTML/CSS/JS + 3D assets)
├── maestro_workflow.bpmn              # ISO/IEC 19510 BPMN 2.0 model with BPMNDI diagram plane
├── AUDIT_IMPROVEMENTS.md              # Engineering hardening & audit checklist record
├── BUILD_LOG.md                       # 8-iteration development & verification log
├── LICENSE                            # MIT License
└── README.md                          # Project overview and quick-start guide
```

---

## Documentation Map

- [01-product-requirements.md](docs/01-product-requirements.md) — Functional & quality requirements
- [02-solution-architecture.md](docs/02-solution-architecture.md) — Architecture & state machine design
- [03-workflow-specification.md](docs/03-workflow-specification.md) — Step-by-step process & DAG dependency rules
- [04-data-and-agent-contracts.md](docs/04-data-and-agent-contracts.md) — Data models & agent contract specifications
- [05-safety-privacy-and-recovery.md](docs/05-safety-privacy-and-recovery.md) — Human authority, risk controls & failure policy
- [06-evaluation-plan.md](docs/06-evaluation-plan.md) — 12-scenario evaluation matrix & acceptance rubric
- [07-contest-and-demo.md](docs/07-contest-and-demo.md) — Contest guidelines & 7-minute demo structure
- [08-antigravity-build-brief.md](docs/08-antigravity-build-brief.md) — Original build brief & implementation roadmap
- [09-assumptions-and-minimal-architecture.md](docs/09-assumptions-and-minimal-architecture.md) — Tenant assumptions & minimal executable architecture
- [10-evaluation-report.md](docs/10-evaluation-report.md) — Evaluation execution results (`E-01` to `E-12`)
- [11-implementation-and-limitations.md](docs/11-implementation-and-limitations.md) — Implementation details & UiPath platform mapping
- [12-seven-minute-demo-script.md](docs/12-seven-minute-demo-script.md) — Minute-by-minute narrated demonstration script
- [13-contest-submission-form.md](docs/13-contest-submission-form.md) — Pre-filled UiPath Forum contest submission form
- [BPMN_TRACEABILITY_MATRIX.md](docs/BPMN_TRACEABILITY_MATRIX.md) — BPMN 2.0 Service & User Task to Python traceability matrix
- [AUDIT_IMPROVEMENTS.md](AUDIT_IMPROVEMENTS.md) — System hardening & audit review record
- [BUILD_LOG.md](BUILD_LOG.md) — 8-iteration development & verification log

---

## Synthetic Data & Safety Notice

All festival schedules, venue zones, vendor profiles, attendee counts, and incident telemetry in this repository are **100% synthetic**. No real personal contact information, live external messaging channels, or production secrets are included; all external action dispatches execute through simulated mock adapters for safety and repeatability.

## License

Licensed under the [MIT License](LICENSE).
