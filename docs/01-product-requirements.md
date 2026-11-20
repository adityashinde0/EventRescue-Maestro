# Product Requirements

## 1. Product overview

EventRescue Maestro is a human-supervised incident coordination workflow for small and midsize community events. It helps an event lead understand a disruption, decide on a recovery plan, and coordinate follow-up actions through one traceable process.

## 2. Users

- **Event lead:** owns operational decisions and approves recovery actions.
- **Operations coordinator:** submits incidents, verifies facts, and monitors tasks.
- **Safety/accessibility reviewer:** checks plans that affect public safety, access, or attendee movement.
- **Workflow administrator:** configures event data, thresholds, connectors, and escalation contacts.

## 3. Goals

- Turn an incident into a prioritized, evidence-backed action plan.
- Surface dependencies and conflicts between proposed actions.
- Keep consequential decisions under human control.
- Maintain a traceable record of evidence, recommendations, approvals, and outcomes.
- Recover from transient failures and escalate unresolved work.
- Demonstrate agent and deterministic collaboration in an end-to-end Maestro process.

## 4. Non-goals for the first version

- Replacing emergency services or an event's official safety plan.
- Making autonomous safety, evacuation, medical, financial, or legal decisions.
- Operating a production event or contacting real attendees/vendors.
- Building a general event-management platform or a public-facing mobile app.
- Using real personal data in the challenge prototype.

## 5. MVP scenario

The event is a fictional one-day community festival. The workflow receives three related signals:

1. A weather alert indicates a high likelihood of heavy rain during the outdoor stage window.
2. A food vendor reports that it cannot use its assigned outdoor pitch.
3. Check-in reports intermittent connectivity.

The workflow retrieves the event schedule, venue map, vendor terms, capacities, access constraints, and attendee communication policy. It validates the facts, asks agents to assess impact and draft options, checks proposed actions against deterministic constraints, and presents an integrated plan to the event lead. The lead can approve, edit, reject, or request more information. Approved actions are executed only in a simulated environment and each outcome is logged.

## 6. Functional requirements

| ID | Requirement | Priority |
|---|---|---|
| FR-01 | Start from a manual incident form; support scheduled or connected signal triggers only if feasible in the tenant. | Must |
| FR-02 | Create a unique incident/case ID and capture source, timestamp, severity, event, and evidence references. | Must |
| FR-03 | Retrieve event facts from a controlled synthetic data set. | Must |
| FR-04 | Validate required fields, times, capacities, vendor assignments, and evidence freshness using deterministic logic. | Must |
| FR-05 | Use bounded agent tasks to summarize evidence, assess operational impact, and draft recovery options with cited input IDs. | Must |
| FR-06 | Run proposed options through deterministic constraints, including capacity, schedule conflicts, accessibility flags, and action permissions. | Must |
| FR-07 | Present a human-readable plan with uncertainties, trade-offs, evidence, and approval controls. | Must |
| FR-08 | Require a human approval before any consequential external action. | Must |
| FR-09 | Execute approved actions against a mock action service and record result, owner, timestamp, and correlation ID. | Must |
| FR-10 | Retry transient errors a bounded number of times; escalate permanent or repeated failures. | Must |
| FR-11 | Keep an audit trail of inputs, agent outputs, rule outcomes, edits, decisions, and action results. | Must |
| FR-12 | Provide a final incident summary with completed, pending, rejected, and escalated actions. | Must |
| FR-13 | Allow a reviewer to mark an action complete, blocked, or requiring a new decision. | Should |

## 7. Quality requirements

- **Explainability:** Every recommendation points to evidence identifiers and states its assumptions.
- **Bounded autonomy:** Agents recommend and draft; deterministic rules validate; humans authorize consequential actions.
- **Resilience:** Each external task has a timeout, retry policy, and escalation route.
- **Privacy:** Prototype data is synthetic and minimized.
- **Security:** Secrets are stored in platform-managed credentials; never committed to project files.
- **Usability:** The event lead can understand the situation and decision required without reading raw logs.
- **Demonstrability:** The complete showcase scenario can run repeatedly with deterministic sample inputs.

## 8. Success measures for the demo

- The workflow reaches a final state for the happy-path and injected-failure scenarios.
- The recovery plan identifies affected schedule items, vendors, attendee communications, and safety/accessibility checks.
- No mock external action occurs before human approval.
- Invalid or conflicting options are blocked by deterministic checks.
- A transient failure is retried; a repeated failure is escalated with context.
- The final record makes the evidence, approval, and outcomes easy to inspect.

These are prototype acceptance targets, not production service-level guarantees.

## 9. Assumptions and open decisions

- Initial trigger: manual incident form, because it is controllable for a live demo.
- Event facts: a small JSON/CSV data set or UiPath data entities if available and suitable.
- External actions: mock notification/action endpoints or logged simulated actions.
- Agent output: strict structured JSON, validated before use.
- Decide during implementation whether the available tenant supports the selected Maestro task types, human action interface, integrations, and evaluation features.
