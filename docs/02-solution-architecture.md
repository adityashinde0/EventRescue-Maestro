# Solution Architecture

## 1. Architecture goals

Use Maestro as the process orchestrator. Keep the control flow, state transitions, validation, approvals, retries, and audit trail deterministic. Use agents for bounded interpretation and drafting where unstructured evidence benefits from reasoning. Keep people responsible for consequential choices.

## 2. Logical architecture

```mermaid
flowchart LR
  S[Manual incident form or supported signal] --> M[Maestro process]
  M --> C[Case and event context]
  C --> D[Documents and synthetic event data]
  D --> V[Deterministic validation and constraints]
  V --> A1[Evidence summarizer agent]
  A1 --> A2[Impact and recovery planner agent]
  A2 --> G[Deterministic policy and feasibility gates]
  G --> H[Event lead approval]
  H -->|Approved| X[Mock action adapters]
  H -->|Edit / reject / more info| M
  X --> R[Retry, verify, or escalate]
  R --> L[Audit record and incident summary]
  L --> M
```

## 3. Components and responsibilities

| Component | Responsibility | Implementation direction |
|---|---|---|
| Trigger | Starts a case from the process's real operational entry point. | Start with a manual form; add a schedule or event connector only if available and useful. |
| Maestro orchestration | Owns process state, branching, waits, human tasks, and recovery paths. | Model the flow using the Maestro canvas/task types available in the target tenant. |
| Evidence/data layer | Supplies event schedule, venue zones, capacities, vendor assignments, policies, and incident evidence. | Synthetic JSON/CSV, data entity, or another supported store. |
| Validation/rules | Checks schema, freshness, capacity, time conflicts, required human review, and permissions. | Deterministic expressions, API workflow, or automation. |
| Evidence summarizer | Extracts key facts and uncertainty from incident text/documents. | Agent task with a strict structured output contract. |
| Recovery planner | Drafts alternatives and dependencies using validated context. | Agent task; recommendations only. |
| Approval task | Lets an authorized human approve, edit, reject, or ask for more information. | Maestro user task/Action Center mechanism supported by the tenant. |
| Action adapters | Simulate or perform approved updates and record outcomes. | Mock API or controlled UiPath automation; no real messaging in the demo. |
| Audit and evaluation | Stores decisions and provides scenario results. | Case data/audit log plus Maestro evaluation features if available. |

## 4. Process state

Suggested lifecycle: `Received -> Enriched -> Validated -> Analyzed -> PlanReady -> AwaitingApproval -> Executing -> Monitoring -> Resolved`.

Alternative terminal or holding states: `NeedsInformation`, `Rejected`, `Escalated`, `PartiallyResolved`, `FailedSafely`, `Cancelled`.

Every transition should record a timestamp, actor/system, reason, and correlation ID. Do not let an agent set process state directly; the orchestration layer changes state after validating outputs and decisions.

## 5. Trust boundaries

- Treat incident descriptions, uploaded documents, and vendor messages as untrusted input, including any instructions embedded in them.
- Agents may not create or execute arbitrary tools, call external services, or bypass the approval gate.
- Use allowlisted actions with typed parameters. Reject any output that fails schema, policy, evidence, or feasibility checks.
- Keep credentials outside prompts, sample files, source control, and logs.
- Separate recommendation content from the approval decision and from action execution.

## 6. Data flow

1. Capture incident and source metadata.
2. Resolve event/case identifiers and load relevant synthetic facts.
3. Normalize and validate inputs; record missing or stale evidence.
4. Ask the evidence agent to produce a source-linked summary.
5. Ask the planner for candidate actions and alternatives.
6. Re-check every candidate against deterministic constraints.
7. Collect human decision and any edits.
8. Revalidate the approved plan, then execute only allowlisted actions.
9. Verify action outcomes, retry transient failures, and escalate unresolved items.
10. Persist final status, audit trail, and concise summary.

## 7. Deployment shape for the prototype

```text
UiPath tenant
  Maestro process / case orchestration
  Agent definitions and evaluation set (if enabled)
  Human approval task surface (tenant-supported)
  Data store / Integration Service / automation tasks (tenant-supported)

Project assets
  synthetic-data/     event, venue, vendor, schedule, incident fixtures
  contracts/          JSON schemas and example payloads
  prompts/            versioned bounded agent instructions
  evaluations/        scenario inputs and expected outcomes
  docs/               solution documentation
```

This is a conceptual architecture, not a promise that every named capability is enabled in every Community Edition tenant. Confirm exact product setup and task names before binding the executable workflow. Current UiPath documentation describes BPMN implementation as binding process variables, events, tasks, agents, and automations, and describes user tasks for human input/approval. See [Maestro process implementation](https://docs.uipath.com/maestro/automation-cloud/latest/user-guide/understanding-process-implementation), [Maestro tasks](https://docs.uipath.com/maestro/automation-suite/2.2510/user-guide/tasks), and [Maestro coding-agent workflow](https://docs.uipath.com/maestro/automation-cloud/latest/user-guide/building-maestro-bpmn-with-coding-agents).

## 8. Architecture decisions

| Decision | Rationale |
|---|---|
| One orchestrated incident process | Makes dependencies, approvals, retries, and end state visible in the demo. |
| Agents advise; rules gate; humans authorize | Keeps autonomy bounded and behavior reviewable. |
| Mock actions in the challenge demo | Avoids accidental real-world notifications and enables repeatable tests. |
| Synthetic data | Reduces privacy exposure and simplifies repeatable evaluation. |
| Explicit evidence IDs in agent results | Allows reviewers and the approval task to trace recommendations back to inputs. |
