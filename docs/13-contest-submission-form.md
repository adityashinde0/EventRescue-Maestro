# UiPath Forum Contest Submission Form

**Contest:** The Maestro Automate Challenge  
**Submission Category:** The Maestro Automate Challenge  
**Project Title:** EventRescue Maestro: Human-Supervised Cascading Disruption Incident Response  
**Working Name:** EventRescue Maestro  

---

### 1. One-Sentence Pitch
When multiple disruptions collide at a community festival, EventRescue Maestro turns scattered operational signals into an evidence-grounded, dependency-aware recovery plan under strict human authorization and tracks the event back to stability.

---

### 2. The Problem
Live community events are complex, fragile ecosystems. When weather warnings, vendor pitch failures, and check-in network outages occur simultaneously, the problems cascade:
- Moving a concert indoors impacts capacity limits and wheelchair accessibility.
- Relocating a food vendor requires specific power junctions and pitch clearances.
- Ticket scanner dropouts cause gate bottlenecks that delay stage times.
- Notifying attendees before venue moves are verified causes mass confusion.

Today, event organizers juggle these interactions across radios, phone calls, and spreadsheets. This leads to slow responses, contradictory attendee announcements, and safety oversights.

---

### 3. The Solution & What Makes It Distinctive
EventRescue Maestro is not a generic form processor; it coordinates cascading multi-entity disruptions through a hybrid agentic architecture:
1. **Evidence-Grounded Agent Reasoning:** Specialist agents analyze unstructured meteorological advisories, vendor dispatches, and IoT alerts, producing structured outputs with explicit evidence citations (`evidence_refs`).
2. **Untrusted Data Boundary & Prompt Injection Defense:** All incoming messages are wrapped in untrusted data tags, successfully neutralizing adversarial injection attempts (Scenario E-04).
3. **Deterministic Feasibility & Safety Gates:** Before a human ever sees a proposed plan, deterministic rules evaluate capacity limits (`CAPACITY_EXCEEDED` for E-02), accessibility compliance (`ACCESSIBILITY_VIOLATION` for E-03), and evidence freshness (`WARNING_STALE_EVIDENCE` for E-05).
4. **Cryptographic Human Authorization Lock:** Consequential actions require explicit human approval bound to a canonical SHA-256 payload hash (E-09). Edits invalidate prior approval, preventing stale execution.
5. **DAG Action Sequencing & Failure Pausing:** Actions execute in Directed Acyclic Graph (DAG) dependency order. If an upstream relocation fails, downstream attendee notifications are paused (`SKIPPED_UPSTREAM_FAILED` for E-08) to prevent sending contradictory updates.
6. **Resilience & Bounded Retries:** Transient adapter errors trigger automatic exponential retries with idempotency keys (E-07). Approval timeouts escalate safely without executing actions (E-10).

---

### 4. Actor Combinations Demonstrated
In alignment with contest requirements, EventRescue Maestro orchestrates 5 distinct actor types:
- **Autonomous Agents:** Bounded Evidence Summarizer Agent and Recovery Planner Agent.
- **Deterministic Rules & Logic:** Offline JSON Schema validation, DAG cycle detection, capacity/accessibility gates, and SHA-256 hash checking.
- **Documents & Data Entities:** Synthetic event schedules, venue maps, power ratings, vendor agreements, and meteorological telemetry.
- **Human Decision Maker:** Event Lead / Safety Officer in UiPath Action Center with version-locked approval controls.
- **Simulated Action Adapters:** Mock adapters with idempotency registries, transient failure retries, and failure escalation.

---

### 5. Testing & Verification Summary
- **Total Evaluation Scenarios:** 12/12 passed (Scenarios E-01 through E-12).
- **Automated Test Suite:** 26/26 unit and integration tests passing (`python -m unittest discover tests`).
- **Contract & Referential Integrity:** 41/41 schema and entity checks passing (`python scripts/verify_phase1_contracts.py`).
- **Automated CLI Runner:** End-to-end execution across all scenarios (`python scripts/run_event_rescue.py --all`).

---

### 6. Coding Agent Collaboration Record
Built through five structured iterations in collaboration with **Antigravity** (Google DeepMind coding agent):
- **Iteration 1 (Phase 1):** Specification audit, synthetic event dataset, JSON schemas, and initial architecture brief.
- **Iteration 2 (Phase 2):** Deterministic backbone, DAG cycle detection, mock adapters with idempotency, and unit tests.
- **Iteration 3 (Phase 3):** Prompt loader, Evidence Summarizer Agent, Recovery Planner Agent, prompt injection defenses, and single-attempt schema repair.
- **Iteration 4 (Phase 4):** Action Center review screen presentation, formal escalation manager, approval timeout handler, and post-mortem report generator.
- **Iteration 5 (Phase 5):** Complete scenario matrix evaluation, implementation architecture documentation, and seven-minute narrated video demonstration script.

Full iterative collaboration log maintained in `BUILD_LOG.md`.

---

### 7. Video Demonstration Details
- **Duration:** 6 minutes 45 seconds (under 7 minutes).
- **Format:** High-definition narrated video showing real-time CLI and UI workflow execution, agent reasoning, deterministic gate blocks, human authorization, and fault recovery.
- **Storyboard Reference:** [docs/12-seven-minute-demo-script.md](file:///c:/Users/Shind/OneDrive/Desktop/UIPath_project/docs/12-seven-minute-demo-script.md).

---

### 8. Repository Structure & Artifacts
- `contracts/`: Strict JSON schemas for incident ingestion, agent outputs, actions, approvals, and audit trails.
- `synthetic-data/`: Event, venue zone, schedule, vendor, and granular evidence files.
- `prompts/`: Versioned Markdown system prompts with untrusted data boundaries.
- `src/`: Complete deterministic and agentic python source code.
- `tests/`: Automated unit and integration test suite.
- `scripts/`: Verification harness and CLI scenario runner.
- `reports/`: Exported post-mortem incident reports.
- `docs/`: Comprehensive technical, architectural, and evaluation documentation.
