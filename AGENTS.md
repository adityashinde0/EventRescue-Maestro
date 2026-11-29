# UiPath 2026.10 Coding Agent Context & Invariants (AGENTS.md)

Welcome to **EventRescue Maestro** — a hybrid deterministic-agentic live-event crisis coordination system built for UiPath Maestro.

## 1. Architectural Guardrails & Invariants

When contributing to this repository or executing automation workflows, coding agents (Autopilot, Claude Code, Antigravity, OpenAI Codex) MUST strictly observe the following invariants:

1. **Deterministic Safety Rules Are Non-Negotiable:**
   - LLMs propose options, but **never execute physical or logistical actions directly**.
   - All proposed actions must pass deterministic feasibility gates in `src/validator.py`:
     - **Capacity Limit:** Target zone capacity must never be exceeded ($\sum \text{audience} \le \text{capacity}$).
     - **ADA Accessibility:** Target zones must have certified step-free access (`STEP_FREE_ACCESS`, `RAMP_ACCESS`, `ELEVATOR_ACCESS`, `PAVED_PATHWAYS`).
     - **3-Phase Electrical:** Relocated food trucks/equipment must match zone available power hookups.
     - **Two-Sided Freshness:** Evidence timestamps must be within $[ -0.05\text{h}, +24.0\text{h} ]$.
     - **DAG Acyclicity:** Dependency graphs must be directed and strictly acyclic (3-color DFS).

2. **Cryptographic Human Approval Gate:**
   - Consequential action dispatch requires human sign-off via UiPath Action Center.
   - Every approval is locked with a canonical SHA-256 payload hash and an HMAC-SHA256 non-repudiation signature.
   - Any modification to the payload after human sign-off invalidates the approval hash and halts dispatch.

3. **Resilient Execution & Saga Compensation:**
   - Actions execute in dependency-ordered topological waves (Kahn's algorithm) concurrently using `ThreadPoolExecutor`.
   - Permanent adapter failures trip downstream circuit breakers and trigger reverse-topological Saga rollbacks (`COMP-ACT-*`).
   - Every state transition is recorded in an immutable append-only audit ledger (`src/audit_logger.py`).

## 2. Key Commands & Verification

- **Run Pytest Suite:**
  ```bash
  pytest -p no:cacheprovider -q tests
  ```
- **Verify Contract & Entity Schemas (66 checks):**
  ```bash
  python3 scripts/verify_phase1_contracts.py
  ```
- **Run All 12 CLI Scenarios (E-01 through E-12):**
  ```bash
  python3 scripts/run_event_rescue.py --all
  ```
- **Audit Frontend DOM, API & Live CDP Server:**
  ```bash
  python3 scripts/audit_frontend_and_backend.py
  ```
- **Execute UiPath Coded Agent:**
  ```bash
  python3 src/agent_entrypoint.py --scenario E-01 --auto-approve
  ```
- **Query Model Context Protocol (MCP) Server:**
  ```bash
  echo '{"jsonrpc": "2.0", "id": 1, "method": "tools/list"}' | python3 src/mcp_server.py
  ```

## 3. Map of Work & Governance Policies

- **Modern Design Only:** All UiPath workflows target Windows/.NET 8+ Modern Design Experience (`project.json`).
- **No Hardcoded Secrets:** Production credentials reside strictly in Orchestrator Assets or Integration Service connections.
- **AI Trust Layer Compliance:** Telemetry streams containing attendee contact details are scrubbed for PII in-flight.
