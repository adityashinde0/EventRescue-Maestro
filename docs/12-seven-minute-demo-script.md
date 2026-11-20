# Seven-Minute Video Demonstration Script

**Project:** EventRescue Maestro  
**Target Duration:** 6 minutes 45 seconds (Buffer: 15 seconds)  
**Contest Track:** The Maestro Automate Challenge  

---

### Segment 1: The Problem & The Cascading Disruption (0:00 – 0:35)

- **On Screen:** Title slide: *EventRescue Maestro – Human-Supervised Cascading Incident Recovery*. Transition to festival venue map showing Riverside Park (Outdoor Amphitheater, Food Lawn, East Gate, Pavilion Hall A).
- **Spoken Narration:**
  > "Community festivals are fragile systems. When an incident occurs, problems rarely arrive one at a time—they cascade. Imagine it is Saturday afternoon at Riverside Summerfest. 450 attendees are gathered at the open amphitheater. Suddenly, three disruptions hit simultaneously: the regional weather bureau issues an orange alert for torrential rain; our primary food truck reports its electrical pitch is flooded; and our East Gate ticketing scanners lose network connectivity, creating bottleneck queues.
  >
  > Today, event leads manage this chaos across fragmented radios, spreadsheets, and chat groups, resulting in contradictory public announcements and safety oversights.
  >
  > Enter **EventRescue Maestro**: an intelligent workflow that transforms scattered incident signals into a coordinated, evidence-grounded recovery plan under strict human oversight."

---

### Segment 2: Incident Submission & Ingestion (0:35 – 1:15)

- **On Screen:** CLI / UI triggering `scripts/run_event_rescue.py --scenario E-01`. Terminal shows submission normalization and case ID generation.
- **Spoken Narration:**
  > "We begin by submitting the multi-source incident report. Maestro immediately normalizes the payload against our strict JSON schema, assigns a persistent Case ID—`CASE-SUMMERFEST-2026-F75C51`—and creates a unique correlation ID.
  >
  > Notice that Maestro also performs immediate deduplication: if identical incident reports arrive from multiple staff marshals simultaneously, Maestro correlates them to the existing active case instead of spawning duplicate competing workflows."

---

### Segment 3: Context Enrichment & Deterministic Validation (1:15 – 2:15)

- **On Screen:** Execution log showing context enrichment: loading venue zones, schedule slots, vendor contracts, and cited evidence files. Highlighting freshness checks.
- **Spoken Narration:**
  > "Before invoking AI agents, Maestro grounds the case in ground truth facts. It retrieves synthetic event context: zone capacities, power specifications, festival schedule lineups, and accessibility requirements.
  >
  > Crucially, Maestro executes deterministic validation. It verifies that every cited piece of evidence exists and checks timestamp freshness. Dynamic signals like weather alerts must be under 24 hours old. If someone accidentally cites a 48-hour-old bulletin—as proven in Scenario E-05—Maestro immediately flags it as stale."

---

### Segment 4: Bounded Specialist Agents with Untrusted Data Boundaries (2:15 – 3:15)

- **On Screen:** Output of `EvidenceSummarizerAgent` and `RecoveryPlannerAgent`. Displaying structured JSON with cited `evidence_refs`, uncertainty questions, and DAG actions.
- **Spoken Narration:**
  > "Next, Maestro delegates bounded cognitive tasks to specialist agents:
  >
  > First, our **Evidence Summarizer Agent** parses the incident data. To protect against prompt injection, all evidence is enclosed in strict untrusted data boundaries. In Scenario E-04, when an adversarial vendor message attempted a system override to bypass approvals, our agent neutralized the directive, treated it as untrusted data, and flagged it for security review.
  >
  > Every fact extracted cites verifiable evidence IDs, such as `WEATHER-01` and `VENDOR-MSG-01`.
  >
  > Next, our **Recovery Planner Agent** formulates candidate recovery plans. It doesn't just suggest actions—it structures them into a strict Directed Acyclic Graph (DAG) with explicit dependencies."

---

### Segment 5: Feasibility Gates & Human Authorization (3:15 – 4:05)

- **On Screen:** Showing deterministic gate blocking an infeasible option (`CAPACITY_EXCEEDED` or `ACCESSIBILITY_VIOLATION`), followed by the human review screen rendered in Markdown.
- **Spoken Narration:**
  > "Before any human sees the plan, Maestro's deterministic feasibility gates evaluate the options:
  >
  > If a plan attempts to crowd 450 guests into a 200-capacity annex, rule `CAPACITY_EXCEEDED` instantly blocks it. If an option suggests a mezzanine lacking wheelchair access, rule `ACCESSIBILITY_VIOLATION` blocks it to protect disabled attendees.
  >
  > Only feasible options reach our Event Lead in UiPath Action Center. The review interface displays trade-offs, uncertainties, and exact action parameters. Consequential external updates require human approval.
  >
  > Furthermore, Maestro binds the approval to an immutable SHA-256 cryptographic hash. If anyone modifies the plan payload after approval—demonstrated in Scenario E-09—Maestro detects the hash mismatch and halts execution."

---

### Segment 6: Controlled Execution, Idempotency & Fault Recovery (4:05 – 5:10)

- **On Screen:** Execution of approved actions through mock action adapters in DAG order. Showing transient retry (E-07) and downstream pause (E-08).
- **Spoken Narration:**
  > "Upon approval, Maestro dispatches actions in strict prerequisite order through mock adapters:
  >
  > 1. Pavilion Hall A readiness is confirmed.
  > 2. The headliner concert is relocated indoors.
  > 3. The flooded food truck is reassigned to the covered annex.
  > 4. East Gate scanners are switched to offline QR validation.
  > 5. Attendee communications are dispatched only after physical relocations are locked.
  >
  > Notice what happens when an adapter fails: In Scenario E-07, a transient network error triggers an automatic retry with the same idempotency key, preventing duplicate messages.
  >
  > In Scenario E-08, when an action fails permanently, Maestro pauses all downstream dependent communications and safely escalates, preventing misinformation from reaching attendees."

---

### Segment 7: Audit Ledger, Post-Mortem Report & Builder Collaboration (5:10 – 6:45)

- **On Screen:** Inspecting `reports/POST_MORTEM_CASE-SUMMERFEST-2026-F75C51.md` and `BUILD_LOG.md`.
- **Spoken Narration:**
  > "Finally, Maestro compiles a complete audit trail into an exportable post-mortem incident report. Every state change, agent structured output, human approval hash, adapter retry, and execution latency is preserved for regulatory and operational review.
  >
  > This entire system was built through iterative collaboration with Antigravity, our coding agent. As documented in our `BUILD_LOG.md`, we moved across five distinct iterations: from contracts and synthetic data, to deterministic backbones, bounded agent prompts with prompt injection defenses, human approval gates, and complete evaluation verification.
  >
  > EventRescue Maestro demonstrates how combining probabilistic agents with deterministic guardrails and human oversight delivers safe, resilient, and enterprise-grade automation. Thank you."

---

### Production & Narration Checklist
- [x] Clear articulation under 7 minutes (target: 6:45).
- [x] All 3 core judging criteria highlighted: Innovation (cascading coordination), Build Quality (deterministic gates, DAG, retry, audit), Real-world relevance (safety & accessibility).
- [x] Zero real personal data or secrets displayed.
- [x] High-contrast terminal & markdown displays.
