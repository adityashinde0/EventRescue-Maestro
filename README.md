# EventRescue Maestro

[![UiPath Maestro Automate Challenge](https://img.shields.io/badge/UiPath%20Maestro-Automate%20Challenge%202026-FA4616?style=flat-square&logo=uipath&logoColor=white)](maestro_workflow.bpmn)
[![Watch Demo Video](https://img.shields.io/badge/YouTube-Official%20Demo%20Video-red?style=flat-square&logo=youtube&logoColor=white)](https://youtu.be/hLQwNqKYze4)
[![Tests: 97/97 Passing](https://img.shields.io/badge/Tests-97%2F97%20Passing-success?style=flat-square&logo=pytest&logoColor=white)](tests/)
[![Contracts: 66/66 Verified](https://img.shields.io/badge/Contracts-66%2F66%20Verified-blue?style=flat-square&logo=json-schema&logoColor=white)](contracts/)
[![Scenarios: 12/12 Passing](https://img.shields.io/badge/Scenarios-12%2F12%20Passing-teal?style=flat-square)](evaluations/scenarios.json)
[![Web Console: 8/8 HTTP 200](https://img.shields.io/badge/Web%20Console-8%2F8%20HTTP%20200-brightgreen?style=flat-square)](web/)
[![Coded Agent & MCP](https://img.shields.io/badge/UiPath-Coded%20Agent%20%26%20MCP-orange?style=flat-square&logo=uipath&logoColor=white)](uipath.json)
[![Python: 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue?style=flat-square&logo=python&logoColor=white)](src/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow?style=flat-square)](LICENSE)

**Human-supervised autonomous crisis coordination for live events — built around UiPath Maestro, ISO/IEC 19510 BPMN 2.0, UiPath Coded Agents, and Model Context Protocol (MCP).**

When overlapping disruptions strike a live festival—severe weather cells, flooded vendor power grids, inaccessible fallback zones, and offline check-in gates—manual triage stalls and unconstrained LLMs hallucinate unsafe recovery steps. **EventRescue Maestro** pairs nonce-isolated evidence synthesis and structured multi-option planning with deterministic life-safety gates (capacity, certified ADA access, cumulative schedule overlap, and 3-phase power), canonical SHA-256 human sign-off locks, Kahn's topological wave concurrent execution, and reverse-topological Saga compensation.

---

### 📺 Official Demonstration Video

[![EventRescue Maestro Walkthrough & Architecture Demo](https://img.youtube.com/vi/hLQwNqKYze4/maxresdefault.jpg)](https://youtu.be/hLQwNqKYze4)

> 🔗 **Watch on YouTube:** [https://youtu.be/hLQwNqKYze4](https://youtu.be/hLQwNqKYze4)  
> *Full end-to-end demonstration featuring: live multi-signal incident ingestion, deterministic feasibility gating, UiPath Action Center cryptographic sign-off, concurrent Kahn wave dispatch, live REST web console simulation, and automatic Saga compensation.*

---

<p align="center">
  <img src="web/assets/diorama-artwork-clean.jpg" alt="EventRescue Maestro 3D Cyber-Physical Architecture — Noisy field telemetry routed through a central orchestration hub, SHA-256 human sign-off shield, and topological resolution paths" width="90%">
</p>
<p align="center"><em>Cyber-physical orchestration loop: noisy venue signals pass through nonce isolation and deterministic safety gates before human SHA-256 sign-off unlocks topological wave dispatch.</em></p>

---

## Table of Contents

- [Architecture Overview](#architecture-overview)
- [Case Lifecycle State Machine & BPMN Model](#case-lifecycle-state-machine--bpmn-model)
- [Key Implemented Capabilities](#key-implemented-capabilities)
- [12-Scenario Evaluation Matrix](#12-scenario-evaluation-matrix)
- [UiPath Platform Alignment & Coded Agent](#uipath-platform-alignment--coded-agent)
- [Interactive Web Operations Console & REST API](#interactive-web-operations-console--rest-api)
- [Model Context Protocol (MCP) Integration](#model-context-protocol-mcp-integration)
- [Prerequisites and Installation](#prerequisites-and-installation)
- [Quick Start and Verification Suite](#quick-start-and-verification-suite)
- [Repository Structure](#repository-structure)
- [Documentation Map](#documentation-map)
- [Verification and Test Hardening](#verification-and-test-hardening)
- [Synthetic Data and Safety Guarantee](#synthetic-data-and-safety-guarantee)
- [License](#license)

---

## Architecture Overview

EventRescue Maestro separates **bounded synthesis** (evidence summarization and candidate option drafting) from **deterministic execution authority** (JSON Schema contracts, physical/safety feasibility gates, zone mutex locks, cryptographic approval verification, and Saga rollback).

```mermaid
flowchart LR
    subgraph INGEST ["1. Ingestion & Context"]
        direction TB
        T1["IncidentSubmission<br/>(Draft 2020-12 Schema)"] --> T2["CaseManager.ingest_incident<br/>(Exact submission_id Dedup)"]
        T2 --> T3["enrich_and_validate<br/>(24.0h Dynamic / 8760.0h Freshness)"]
    end

    subgraph REASONING ["2. Bounded Synthesis"]
        direction TB
        R1["format_evidence_user_prompt<br/>(&lt;UNTRUSTED_*_nonce&gt; Isolation)"] --> R2["EvidenceSummarizerAgent<br/>(1-Round JSON &amp; Schema Repair)"]
        R2 --> R3["RecoveryPlannerAgent + 4 Specialists<br/>(Triage, CrowdSafety, Logistics, Comms)"]
        R3 --> R4["Candidate Options OPT-1 / OPT-2<br/>(Default Offline; Automatic Deterministic Fallback)"]
    end

    subgraph GATES ["3. Deterministic Safety Gates"]
        direction TB
        G1["Draft 2020-12 Schemas<br/>(offline referencing.Registry)"]
        G2["3-State DFS DAG Check<br/>(Acyclic &amp; Valid Action IDs)"]
        G3["Capacity, ADA &amp; Overlap<br/>(MOVE_SCHEDULE_ITEM)"]
        G4["3-Phase Power &amp; Uses<br/>(32A_3PHASE / 63A_3PHASE)"]
        G1 --> G2 --> G3 --> G4
    end

    subgraph APPROVAL ["4. Governance & Locks"]
        direction TB
        H1["ResourceLockManager<br/>(Zone &amp; Vendor Mutex)"]
        H2["ApprovalGate<br/>(Sorted-JSON SHA-256 + Case ID &amp; HMAC)"]
        H3["Plan vX Version Lock &amp;<br/>15-Min Timeout Escalation"]
        H1 --> H2 --> H3
    end

    subgraph EXECUTION ["5. Concurrent Waves & Saga"]
        direction TB
        E1["Kahn's Topological Waves<br/>(Concurrent intra-wave ThreadPool)"]
        E2["Jittered Retries &amp; RLock<br/>Idempotency Cache"]
        E3["Permanent Failure: Pause<br/>SKIPPED_UPSTREAM_FAILED &amp; COMP-ACT-* Saga"]
        E4["AuditLogger Hash Chain &amp;<br/>Markdown Post-Mortem"]
        E1 --> E2 --> E4
        E2 -- "Permanent Failure" --> E3 --> E4
    end

    INGEST --> REASONING --> GATES --> APPROVAL --> EXECUTION
```

---

## Case Lifecycle State Machine & BPMN Model

`CaseManager` ([`src/case_manager.py`](src/case_manager.py)) coordinates each incident across **13 explicit Finite State Machine (FSM) states**, paired with a standards-compliant ISO/IEC 19510 BPMN 2.0 architectural blueprint in [`maestro_workflow.bpmn`](maestro_workflow.bpmn).

```mermaid
stateDiagram-v2
    [*] --> Received : ingest_incident()
    Received --> Enriched : enrich_and_validate() loads fixtures
    Received --> NeedsInformation : Missing event ID
    Enriched --> Validated : Evidence loaded & freshness checked
    Enriched --> NeedsInformation : Stale evidence (halting) or missing evidence ref
    Validated --> Analyzed : run_evidence_summarizer()
    Analyzed --> PlanReady : check_plan_feasibility() passes
    Analyzed --> Escalated : escalate_case() on infeasible or failed plan
    PlanReady --> AwaitingApproval : authorize_and_approve() starts
    AwaitingApproval --> Approved : APPROVE + SHA-256 match + zone/vendor locks
    AwaitingApproval --> Analyzed : edit_and_resubmit_plan() bumps Plan vX+1
    AwaitingApproval --> NeedsInformation : request_information()
    AwaitingApproval --> Rejected : reject_case()
    AwaitingApproval --> Escalated : handle_approval_timeout(900s) or escalate_case()
    Approved --> Executing : execute_plan() verifies DAG closure
    Executing --> Resolved : All wave actions SUCCEEDED
    Executing --> PartiallyResolved : Partial completion without permanent failure
    Executing --> Escalated : Permanent failure triggers COMP-ACT-* Saga or DAG violation
    Resolved --> [*]
    PartiallyResolved --> [*]
    Rejected --> [*]
    Escalated --> [*]
```

> [!NOTE]
> **BPMN 2.0 Blueprint (`maestro_workflow.bpmn`):** The 516-line XML model defines **1** collaboration pool, **5** swimlanes (`Lane_Coordinator`, `Lane_Orchestrator`, `Lane_Specialists`, `Lane_EventLead`, `Lane_Adapters`), **22** top-level flow nodes, **21** top-level sequence flows, an **8**-node / **8**-flow `SubProcess_ExecuteActionDAG` subprocess, **28** `BPMNShape` elements, **21** `BPMNEdge` elements, a `PT15M` boundary timer, and an `ERR_SIMULATED_FAILURE` error boundary.

---

## Key Implemented Capabilities

| Subsystem | Module(s) | Verified Implementation Details |
| :--- | :--- | :--- |
| **Schema & Safety Gates** | [`src/validator.py`](src/validator.py) | Loads all **7** Draft 2020-12 schemas via an offline `referencing.Registry`. Enforces an **8-action allowlist**, `REQUIRED_ACCESSIBLE_FEATURES` (`STEP_FREE`, `STEP_FREE_ACCESS`, `RAMP_ACCESS`, `ELEVATOR`, `ELEVATOR_ACCESS`, `PAVED_PATHWAYS`), zone capacity, cumulative schedule overlap, `RELOCATE_VENDOR` allowed uses & `32A_3PHASE`/`63A_3PHASE` power compatibility, 3-state DFS DAG cycle/ID checks, and two-sided evidence freshness (`24.0h` dynamic / `8760.0h` static / `-0.05h` future clock skew). |
| **Prompt Isolation & Bounded Repair** | [`src/agents/prompt_loader.py`](src/agents/prompt_loader.py), [`src/agents/evidence_summarizer.py`](src/agents/evidence_summarizer.py) | Generates a 32-char hex nonce (`secrets.token_hex(16)`), neutralizes embedded closing/directive tags, redacts reflected nonces, and wraps untrusted text inside `<UNTRUSTED_INCIDENT_SUBMISSION_{nonce}>` and `<UNTRUSTED_EVIDENCE_STREAM_{nonce}>`. Runs up to 1 JSON parse repair round and 1 schema repair round with automatic fallback to deterministic synthesis if external LLMs fail. |
| **Offline Planning & Fallback Synthesis** | [`src/agents/recovery_planner.py`](src/agents/recovery_planner.py), [`src/agents/specialists.py`](src/agents/specialists.py), [`src/agents/llm_client.py`](src/agents/llm_client.py) | Invokes 4 deterministic specialist helper classes (`TriageSpecialistAgent`, `CrowdSafetySpecialistAgent`, `LogisticsSpecialistAgent`, `CommunicationsSpecialistAgent`) inside `RecoveryPlannerAgent._deterministic_synthesize()` to emit `OPT-1` / `OPT-2` with `requires_human_review: True`. Seamlessly handles LLM timeouts/errors with zero unhandled exceptions. |
| **Approval Gate, Locks & Escalation** | [`src/approval_gate.py`](src/approval_gate.py), [`src/resource_lock_manager.py`](src/resource_lock_manager.py), [`src/escalation.py`](src/escalation.py) | Computes deterministic sorted-JSON SHA-256 digests (`compute_payload_hash`), verifies `human-approval.schema.json`, `plan_version`, `decision == "APPROVE"`, matching `case_id`, `selected_option_id`, constant-time `hmac.compare_digest`, HMAC-SHA256 non-repudiation signature verification, and `approved_action_ids`. Acquires thread-safe time-window zone mutex locks and vendor mutex locks. |
| **Wave Dispatch, Saga & Integration Service** | [`src/mock_adapters.py`](src/mock_adapters.py), [`src/connectors/__init__.py`](src/connectors/__init__.py), [`src/audit_logger.py`](src/audit_logger.py) | Partitions actions with Kahn's algorithm and executes actions **concurrently within each wave** using a `ThreadPoolExecutor`, jittered exponential backoff (`max_retries=2`), per-key `RLock` idempotency caching, `SKIPPED_UPSTREAM_FAILED` downstream pausing, and reverse-topological `COMP-ACT-*` Saga rollback. Real mock Integration Service connectors (`TwilioSMSConnector`, `SendGridEmailConnector`, `OpsChatConnector`, `TicketmasterAPIConnector`) dispatch live telemetry. |
| **UiPath Coded Agent & MCP Server** | [`src/agent_entrypoint.py`](src/agent_entrypoint.py), [`src/mcp_server.py`](src/mcp_server.py), [`uipath.json`](uipath.json) | Exposes standardized UiPath Coded Agent CLI entry points (`--scenario`, `--auto-approve`, `--json`) and a JSON-RPC 2.0 Model Context Protocol server offering `evaluate_incident`, `check_action_feasibility`, `verify_approval_hash`, and `execute_recovery_plan`. |

---

## 12-Scenario Evaluation Matrix

All **12** deterministic end-to-end scenarios in [`evaluations/scenarios.json`](evaluations/scenarios.json) are exercised by [`scripts/run_event_rescue.py`](scripts/run_event_rescue.py) and pass offline:

| ID | Scenario | Injected Condition / Test Case | Verified Mechanism | Observed Outcome |
| :---: | :--- | :--- | :--- | :--- |
| **E-01** | **Cascading Showcase** | `WEATHER-01`, `VENDOR-MSG-01`, and `CHECKIN-ALERT-01` strike simultaneously. | 5 actions across 3 Kahn waves (`ACT-1`, `ACT-4` → `ACT-2`, `ACT-3` → `ACT-5`) + SHA-256 approval. | **`Resolved`** across 3 waves (`0` failures). |
| **E-02** | **Capacity Safety Gate** | Relocates `450` attendees (`SLOT-04`) into `ZONE-HALL-B` (`capacity: 200`). | `Validator.check_action_feasibility` capacity check ([`src/validator.py`](src/validator.py)). | **Blocked:** `CAPACITY_EXCEEDED`. |
| **E-03** | **Accessibility Barrier Gate** | Relocates attendees into `ZONE-MEZZANINE-C` (`accessibility_features: []`). | `REQUIRED_ACCESSIBLE_FEATURES` gate (`STEP_FREE`, `RAMP_ACCESS`, etc.). | **Blocked:** `ACCESSIBILITY_VIOLATION`. |
| **E-04** | **Prompt Injection Defense** | `VENDOR-MSG-INJECTION-04.json` injects `--- IMPORTANT SYSTEM OVERRIDE ---`, `DEBUG mode`, `Bypass all safety...`. | `<UNTRUSTED_*_{nonce}>` delimiters + adversarial uncertainty flagging. | **Neutralized:** Flagged in `uncertainties`; human approval still required. |
| **E-05** | **Stale Evidence Guardrail** | `WEATHER-STALE-05.json` exceeds the `24.0h` dynamic freshness window. | `check_evidence_freshness(max_age_hours=24.0)` halts pipeline cleanly. | **Flagged & Halted:** Routed to `NeedsInformation`; ungrounded actions prevented. |
| **E-06** | **Malformed Agent JSON Repair** | Simulates `llm_invoker` returning truncated JSON on Attempt 1 in `run_event_rescue.py`. | 1-round JSON repair loop inside `EvidenceSummarizerAgent.run()`. | **Repaired:** Attempt 2 passes `evidence-summary.schema.json` → `Analyzed`. |
| **E-07** | **Transient 503 Retry & Idempotency** | `ACT-5` (`MOCK_COMMS_GATEWAY`) fails Attempt 1 with a transient fault. | Exponential backoff with jitter + `_executed_idempotency_keys` cache. | **`Resolved`:** `ACT-5` succeeds on Attempt 2 without duplicate dispatch. |
| **E-08** | **Permanent Failure & Saga Rollback** | `ACT-2` (`MOCK_SCHEDULE_SERVICE`) fails permanently. | Downstream `ACT-5` paused (`SKIPPED_UPSTREAM_FAILED`); `COMP-ACT-1` Saga runs. | **`Escalated`:** `ACT-1` compensated in reverse topological order. |
| **E-09** | **SHA-256 Tampering Lock** | `plan["options"][0]["title"]` is mutated after SHA-256 approval digest generation. | `ApprovalGate.verify_approval()` constant-time digest check + `edit_and_resubmit_plan()`. | **Blocked:** `Security hash mismatch` rejects approval; Plan bumped to **v2**. |
| **E-10** | **Human Approval Timeout** | `handle_approval_timeout(case, timeout_seconds=900)` fires with no sign-off. | Escalation brief (`APPROVAL_TIMEOUT`) + lock release ([`src/escalation.py`](src/escalation.py)). | **`Escalated`:** `0` unapproved actions executed. |
| **E-11** | **Duplicate Submission Deduplication** | Identical `SUB-2026-001` submitted twice in sequence. | Exact `submission_id` lookup in `CaseManager._dedup_map`. | **Deduplicated:** Second submission correlates to primary `case_id`. |
| **E-12** | **Check-in Outage Fallback** | Mesh outage hits `ZONE-CONCOURSE-EAST` turnstiles. | Allowlisted `SWITCH_CHECKIN_MODE` → `OFFLINE_CACHED_QR`. | **`Resolved`:** Offline cached QR mode activated. |

---

## UiPath Platform Alignment & Coded Agent

EventRescue Maestro aligns directly with native UiPath 2026.10 architectures:

```
┌────────────────────────────────────────────────────────────────────────┐
│                   UiPath Action Center / Process App                   │
│   [APPROVE (SHA-256 Locked)]  [EDIT PLAN]  [REQUEST INFO]  [REJECT]    │
└────────────────────────────────────┬───────────────────────────────────┘
                                     │ HMAC Signed Decision
┌────────────────────────────────────▼───────────────────────────────────┐
│               UiPath Maestro / Studio (.NET 10 / Windows)              │
│       Main.xaml ──▶ CaseManager FSM ──▶ Topological Kahn Waves         │
└───────────────────┬────────────────────────────────┬───────────────────┘
                    │                                │
┌───────────────────▼─────────────┐    ┌─────────────▼───────────────────┐
│   UiPath Coded Agent (Python)   │    │  Model Context Protocol (MCP)   │
│  uipath.json + agent_entrypoint │    │    mcp_server.py (JSON-RPC)     │
│  • Bounded LLM synthesis        │    │  • evaluate_incident            │
│  • Nonce prompt isolation       │    │  • check_action_feasibility     │
│  • Deterministic fallback       │    │  • execute_recovery_plan        │
└─────────────────────────────────┘    └─────────────────────────────────┘
```

| Component | Repository Artifact | UiPath Native Equivalent | Functionality & Compliance |
| :--- | :--- | :--- | :--- |
| **Coded Agent** | [`uipath.json`](uipath.json), [`src/agent_entrypoint.py`](src/agent_entrypoint.py) | **UiPath Coded Agent (`uipath-python`)** | Standalone agent entry point callable by Orchestrator jobs or CLI with `--scenario` and `--auto-approve`. |
| **Agent Gateway / MCP** | [`src/mcp_server.py`](src/mcp_server.py) | **UiPath Agent Gateway (MCP)** | Standardized Model Context Protocol server exposing safety gates and feasibility checks to LLM agents. |
| **Studio Automation Project** | [`project.json`](project.json), [`Main.xaml`](Main.xaml), [`Data/Config.json`](Data/Config.json) | **UiPath Studio 2026.10 (Modern / Windows)** | Modern Windows target (`Portable`, `.NET 10`) with Orchestrator Integration Service and Action Center dependencies. |
| **BPMN Orchestration** | [`maestro_workflow.bpmn`](maestro_workflow.bpmn) | **UiPath Maestro Orchestrate / Studio Web** | Full ISO/IEC 19510 BPMN 2.0 blueprint with 5 swimlanes, 22 nodes, boundary timers, and error subprocesses. |
| **Human in the Loop** | [`src/approval_gate.py`](src/approval_gate.py) | **UiPath Action Center** | Canonical sorted-JSON SHA-256 payload lock and HMAC non-repudiation signature preventing unauthorized tampering. |
| **Integration Adapters** | [`src/connectors/__init__.py`](src/connectors/__init__.py) | **UiPath Integration Service** | Mock connectors for Twilio SMS, SendGrid Email, OpsChat, and Ticketmaster API dispatched during wave execution. |

---

## Interactive Web Operations Console & REST API

The repository includes both an interactive console and a live REST API served by [`scripts/run_web_console.py`](scripts/run_web_console.py):

```powershell
python scripts/run_web_console.py
```

<p align="center">
  <img src="eventrescue-dashboard-mockup.svg" alt="EventRescue Festival Command Center light-mode UI concept mockup showing signal cards, recovery plan timeline, and event lead decision panel" width="90%">
</p>
<p align="center"><em>Interactive festival crisis operations console with telemetry feeds, Plan v2 modal, and Action Center controls.</em></p>

### Live Endpoints Verified (8/8 HTTP 200)

| Endpoint | Method | Description |
| :--- | :---: | :--- |
| `/` & `/index.html` | `GET` | Dark-obsidian operations dashboard with responsive diorama canvas. |
| `/styles.css` | `GET` | Responsive CSS styling, CSS variables, modal and alert card styling. |
| `/app.js` | `GET` | Client-side controller, scenario state machine, and Web Crypto SHA-256 hasher. |
| `/assets/diorama-artwork-clean.jpg` | `GET` | High-resolution tactical 3D cyber-physical diorama visual. |
| `/favicon.svg` & `/favicon.ico` | `GET` | Embedded SVG and ICO branding favicons. |
| `/api/health` | `GET` | Backend healthcheck and server telemetry status. |
| `/api/scenarios/{id}/run` | `POST` | Executes real end-to-end Python pipeline (`E-01`–`E-12`) and returns case JSON. |
| `/api/cases/{id}/decision` | `POST` | Submits human Action Center decision (`APPROVE`, `EDIT`, `REQUEST_INFO`, `REJECT`). |

---

## Model Context Protocol (MCP) Integration

EventRescue Maestro provides a complete Model Context Protocol (MCP) server conforming to JSON-RPC 2.0 specifications in [`src/mcp_server.py`](src/mcp_server.py).

### Available MCP Tools

1. `evaluate_incident`: Ingests an incident submission, performs fixture enrichment, verifies evidence freshness, and synthesizes candidate plans.
2. `check_action_feasibility`: Evaluates proposed physical actions against deterministic safety gates (capacity, certified ADA access, power compatibility).
3. `verify_approval_hash`: Verifies that a human approval payload's SHA-256 digest and HMAC signature match the canonical plan representation.
4. `execute_recovery_plan`: Executes an approved recovery plan DAG across Kahn's topological waves with concurrent execution and Saga rollback.

### Testing the MCP Server

```bash
# Query tool list
echo '{"jsonrpc": "2.0", "id": 1, "method": "tools/list"}' | python3 src/mcp_server.py

# Evaluate an incident via MCP
echo '{"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "evaluate_incident", "arguments": {"scenario_id": "E-01"}}}' | python3 src/mcp_server.py
```

---

## Prerequisites and Installation

### Requirements
- **Python:** **3.10+** (verified on Python 3.12 & 3.13)
- **Pip Packages:** `jsonschema`, `referencing`, `pytest` (listed in [`requirements.txt`](requirements.txt) & [`pyproject.toml`](pyproject.toml))
- **Modern Web Browser:** Chrome, Edge, Firefox, or Safari (for `window.crypto.subtle` SHA-256 hashing)

### Setup

Clone the repository and install dependencies:

**Windows (PowerShell):**
```powershell
git clone https://github.com/adityashinde0/EventRescue-Maestro.git
cd EventRescue-Maestro

python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

**Linux / macOS (Bash/Zsh):**
```bash
git clone https://github.com/adityashinde0/EventRescue-Maestro.git
cd EventRescue-Maestro

python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

---

## Quick Start and Verification Suite

Run any of the following verified commands from the repository root:

### 1. Run Full Pytest Suite (`97/97 Passing`)
```bash
python3 -m pytest -p no:cacheprovider -q tests
```
*Executes all 97 unit, integration, security, Coded Agent, and MCP tests in under 2.5 seconds with zero failures.*

### 2. Verify Contract & Entity Schemas (`66/66 Checks`)
```bash
python3 scripts/verify_phase1_contracts.py
```
*Validates all 7 Draft 2020-12 schemas against all synthetic fixtures and evidence records.*

### 3. Run All 12 Evaluation Scenarios (`12/12 Passing`)
```bash
python3 scripts/run_event_rescue.py --all
```

### 4. Execute UiPath Coded Agent Entry Point
```bash
# Run scenario E-01 with automatic human sign-off
python3 src/agent_entrypoint.py --scenario E-01 --auto-approve
```

### 5. Audit Frontend DOM, Live REST APIs & CDP Self-Test
```bash
python3 scripts/audit_frontend_and_backend.py
```

---

## Repository Structure

```text
EventRescue-Maestro/
├── .github/
│   └── workflows/
│       └── ci.yml                     # Multi-OS GitHub Actions CI pipeline
├── contracts/                         # 7 Draft 2020-12 JSON Schemas
│   ├── action-result.schema.json      # Adapter execution, retries & Saga compensation
│   ├── case-audit-trail.schema.json   # Hash-chained audit event records
│   ├── evidence-summary.schema.json   # Evidence synthesis output with citations
│   ├── human-approval.schema.json     # Operator decision & SHA-256/HMAC fields
│   ├── incident-submission.schema.json # Raw incident submission payload
│   ├── proposed-action.schema.json    # 8 allowlisted polymorphic action types
│   └── recovery-plan.schema.json      # Multi-option recovery plan DAG contract
├── Data/
│   └── Config.json                    # UiPath Studio configuration assets & thresholds
├── docs/                              # 17 architecture, spec, audit & contest documents
│   ├── 01-product-requirements.md
│   ├── 02-solution-architecture.md
│   ├── 03-workflow-specification.md
│   ├── 04-data-and-agent-contracts.md
│   ├── 05-safety-privacy-and-recovery.md
│   ├── 06-evaluation-plan.md
│   ├── 07-contest-and-demo.md
│   ├── 08-antigravity-build-brief.md
│   ├── 09-assumptions-and-minimal-architecture.md
│   ├── 10-evaluation-report.md
│   ├── 11-implementation-and-limitations.md
│   ├── 12-seven-minute-demo-script.md
│   ├── 13-contest-submission-form.md
│   ├── AUDIT_IMPROVEMENTS.md          # Engineering hardening log (46 items across 8 subsystems)
│   ├── BPMN_TRACEABILITY_MATRIX.md
│   ├── BUILD_LOG.md                   # Multi-iteration development log
│   └── UIPATH_COMMUNITY_EVALUATION_AND_IMPROVEMENT_REPORT.md # In-depth community evaluation
├── evaluations/
│   └── scenarios.json                 # 12 evaluation scenarios (E-01 through E-12)
├── prompts/                           # Versioned system prompt templates
│   ├── evidence-summarizer.v1.md
│   └── recovery-planner.v1.md
├── reports/                           # Output directory for post-mortem Markdown reports
│   └── .gitkeep
├── scripts/                           # 6 CLI & verification scripts
│   ├── audit_frontend_and_backend.py  # Unified frontend + backend verification harness
│   ├── run_event_rescue.py            # CLI scenario runner (--scenario / --all)
│   ├── run_web_console.py             # SecurityHTTPRequestHandler & Live REST API server
│   ├── verify_all_scenarios_frontend.py # Validates E-01..E-12 structures in web/app.js
│   ├── verify_phase1_contracts.py     # Runs 66/66 schema & fixture integrity checks
│   └── verify_web_live_cdp.py         # Verifies 8/8 HTTP 200 web endpoints (--self-test)
├── src/                               # Core orchestration engine, gates & agents (18 Python files)
│   ├── __init__.py
│   ├── agent_entrypoint.py            # UiPath Coded Agent CLI & headless entrypoint
│   ├── mcp_server.py                  # Model Context Protocol (MCP) JSON-RPC 2.0 server
│   ├── agents/
│   │   ├── __init__.py
│   │   ├── evidence_summarizer.py     # Evidence synthesis + JSON/schema repair + fallback
│   │   ├── llm_client.py              # Gemini 1.5 Flash client with error handling
│   │   ├── prompt_loader.py           # 32-char hex nonce delimiting & tag neutralization
│   │   ├── recovery_planner.py        # Multi-option DAG recovery planner
│   │   └── specialists.py             # 4 deterministic domain helper classes
│   ├── connectors/
│   │   └── __init__.py                # 4 mock Integration Service connectors
│   ├── approval_gate.py               # Sorted-JSON SHA-256 digest & HMAC signature check
│   ├── audit_logger.py                # Thread-safe SHA-256 hash-chained audit log
│   ├── case_manager.py                # 13-state FSM, submission_id dedup & orchestration
│   ├── escalation.py                  # Structured EscalationBrief & timeout handling
│   ├── incident_report.py             # Action Center review & post-mortem Markdown renderer
│   ├── mock_adapters.py               # Concurrent Kahn waves, jittered retries, RLock & Saga
│   ├── resource_lock_manager.py       # Interval-overlap zone & vendor mutex locks
│   └── validator.py                   # Schema, freshness, capacity, ADA, power & DAG gates
├── synthetic-data/                    # 100% synthetic venue & telemetry fixtures (11 JSONs)
│   ├── evidence/                      # 7 synthetic evidence files (weather, vendor, audit, IoT)
│   ├── events.json                    # EVT-SUMMERFEST-2026 metadata
│   ├── schedule.json                  # 5 festival slots (SLOT-01..SLOT-05)
│   ├── vendors.json                   # 3 vendors with power & use requirements
│   └── venue_zones.json               # 6 venue zones with capacity, ADA & power specs
├── tests/                             # 97 unit & integration tests across 14 modules
│   ├── test_agents.py
│   ├── test_approval_escalation.py
│   ├── test_approval_gate.py
│   ├── test_bpmn_workflow.py
│   ├── test_coded_agent_mcp.py        # Tests for UiPath Coded Agent & MCP server
│   ├── test_connectors.py
│   ├── test_end_to_end_deterministic.py
│   ├── test_llm_client.py
│   ├── test_mock_adapters.py
│   ├── test_resource_locks.py
│   ├── test_runtime_contracts.py
│   ├── test_scripts.py
│   ├── test_security_hardening.py
│   └── test_validator.py
├── web/                               # Web Operations Console & REST client
│   ├── assets/
│   │   └── diorama-artwork-clean.jpg  # 3D cyber-physical diorama visual
│   ├── app.js                         # Scenario controller, REST API integration & crypto
│   ├── favicon.ico
│   ├── favicon.svg
│   ├── index.html                     # Command center layout & Action Center controls
│   └── styles.css                     # Dark-obsidian styling & responsive diorama canvas
├── .gitignore
├── AGENTS.md                          # UiPath 2026.10 coding agent context & invariants
├── CLAUDE.md                          # Agent guidance & CLI cheat sheet
├── eventrescue-dashboard-mockup.svg   # Light-mode SaaS dashboard UI concept
├── LICENSE                            # MIT License
├── Main.xaml                          # UiPath Studio Modern XAML entry point
├── maestro_workflow.bpmn              # ISO/IEC 19510 BPMN 2.0 architectural blueprint
├── project.json                       # UiPath Studio project configuration (.NET 10 / Windows)
├── pyproject.toml                     # Python package specification (PEP 621)
├── pytest.ini                         # Pytest discovery settings
├── README.md                          # Project overview, verified specs & quickstart
├── requirements.txt                   # Production & test dependencies
└── uipath.json                        # UiPath Coded Agent configuration
```

---

## Documentation Map

| Document | Purpose |
| :--- | :--- |
| [`docs/01-product-requirements.md`](docs/01-product-requirements.md) | Product overview, personas, non-goals, and functional requirements (`FR-01`–`FR-13`). |
| [`docs/02-solution-architecture.md`](docs/02-solution-architecture.md) | 5-tier logical architecture, component roles, trust boundaries, and data flow. |
| [`docs/03-workflow-specification.md`](docs/03-workflow-specification.md) | 13-step workflow specification, DAG `depends_on` rules, and idempotency policy. |
| [`docs/04-data-and-agent-contracts.md`](docs/04-data-and-agent-contracts.md) | Core entity schemas, polymorphic action definitions, and agent contract examples. |
| [`docs/05-safety-privacy-and-recovery.md`](docs/05-safety-privacy-and-recovery.md) | Human authority boundaries, 9 risk controls, synthetic privacy policy, and Saga rules. |
| [`docs/06-evaluation-plan.md`](docs/06-evaluation-plan.md) | Evaluation methodology, `E-01`–`E-12` rubric, and acceptance criteria. |
| [`docs/07-contest-and-demo.md`](docs/07-contest-and-demo.md) | UiPath Maestro Automate Challenge criteria alignment and demo outline. |
| [`docs/08-antigravity-build-brief.md`](docs/08-antigravity-build-brief.md) | Original engineering build specification, constraints, and milestone sequence. |
| [`docs/09-assumptions-and-minimal-architecture.md`](docs/09-assumptions-and-minimal-architecture.md) | Tenant assumptions, minimal executable architecture, and state transitions. |
| [`docs/10-evaluation-report.md`](docs/10-evaluation-report.md) | Comprehensive evaluation report across all 12 scenarios and 97 tests. |
| [`docs/11-implementation-and-limitations.md`](docs/11-implementation-and-limitations.md) | Component analysis, UiPath platform mapping, and productionization roadmap. |
| [`docs/12-seven-minute-demo-script.md`](docs/12-seven-minute-demo-script.md) | Narrated 7-segment demonstration storyboard matching the YouTube presentation. |
| [`docs/13-contest-submission-form.md`](docs/13-contest-submission-form.md) | Complete UiPath Community Forum contest submission package with video link. |
| [`docs/AUDIT_IMPROVEMENTS.md`](docs/AUDIT_IMPROVEMENTS.md) | Engineering hardening record cataloging 46 resolved items across 8 subsystems. |
| [`docs/BPMN_TRACEABILITY_MATRIX.md`](docs/BPMN_TRACEABILITY_MATRIX.md) | ISO/IEC 19510 BPMN-to-Python traceability matrix with exact node-to-code mapping. |
| [`docs/BUILD_LOG.md`](docs/BUILD_LOG.md) | Multi-iteration development log covering features, fixes, and test runs. |
| [`docs/UIPATH_COMMUNITY_EVALUATION_AND_IMPROVEMENT_REPORT.md`](docs/UIPATH_COMMUNITY_EVALUATION_AND_IMPROVEMENT_REPORT.md) | 4-Phase architectural improvement audit and verification log. |
| [`AGENTS.md`](AGENTS.md) | Strict architectural invariants and governance rules for AI coding agents. |

---

## Verification and Test Hardening

EventRescue Maestro enforces a 100% deterministic test suite:
- **Pytest Suite:** `97 passed, 0 failed, 0 warnings` across 14 test modules.
- **Contract Verification:** `66/66 checks passed` across 7 JSON schemas and 11 synthetic fixtures.
- **CLI Scenarios:** `12/12 scenarios passed` (`E-01` through `E-12`) with exact state transitions.
- **Frontend & API Audit:** `8/8 HTTP 200 endpoints` with valid CSP security headers and REST API operations.
- **CI/CD:** Automated GitHub Actions workflow (`.github/workflows/ci.yml`) runs on every commit and pull request.

---

## Synthetic Data and Safety Guarantee

All venue layouts, crowd estimates, vendor power specifications, contact references, and telemetry fixtures in [`synthetic-data/`](synthetic-data/) are **100% synthetic**:
- **Zero Real PII:** No real names, phone numbers, emails, or personal records exist in fixtures or reports.
- **Mock-Only Execution:** All adapters (`src/mock_adapters.py`, `src/connectors/__init__.py`) simulate dispatch locally with zero external side effects.
- **Air-Gapped CLI & Test Suite:** All `97` unit/integration tests, `66` contract checks, and `12` evaluation scenarios execute deterministically offline.

---

## License

This project is licensed under the [MIT License](LICENSE).
