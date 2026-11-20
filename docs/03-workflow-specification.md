# Workflow Specification

## 1. Trigger and completion

**MVP trigger:** An operations coordinator submits an incident through a manual form. The form records event ID, incident category, description, observed time, source, and optional evidence references.

**Completion:** The incident is resolved, partially resolved, rejected, cancelled, or safely escalated. The workflow must not silently stop with approved work unaccounted for.

## 2. Main flow

| Step | Owner/type | Inputs | Output and decision |
|---|---|---|---|
| 1. Receive incident | Start form | Incident report | Create case ID and correlation ID. |
| 2. Normalize | Deterministic task | Form payload | Standard fields, timestamps, source, evidence refs. Invalid payload -> correction task or safe rejection. |
| 3. Load event context | Data/API task | Event ID, incident category | Schedule, zones, capacities, vendor details, policies, comms templates. Missing data -> `NeedsInformation`. |
| 4. Validate evidence | Deterministic task | Context and evidence | Completeness, freshness, ID integrity, unit/time normalization. Record warnings. |
| 5. Summarize evidence | Agent task | Validated evidence package | Facts, uncertainties, affected entities, source IDs. Invalid output -> retry once with validation feedback, then human review. |
| 6. Assess impact | Agent task | Summary plus event context | Impacted schedule items, vendors, attendee groups, dependencies, severity suggestion. |
| 7. Draft options | Agent task | Impact assessment and constraints | At least two options when possible, action list, trade-offs, assumptions, evidence refs. |
| 8. Check feasibility | Deterministic task | Candidate plans | Capacity, overlap, accessibility, policy, approval, and allowed-action checks. Block invalid options and explain why. |
| 9. Human review | User task | Feasible options, evidence, warnings | Approve, edit, reject, or request information. Timeout -> escalate; never auto-approve. |
| 10. Revalidate approved plan | Deterministic task | Human-approved/edited plan | Confirm constraints still hold and approvals match exact plan version. Changes after approval invalidate approval. |
| 11. Execute actions | API/automation tasks | Approved action IDs and payloads | Mock notifications, schedule update, vendor relocation, check-in fallback. Respect dependency order. |
| 12. Recover and verify | Process logic | Action results | Retry transient failures boundedly; verify success; escalate repeated/permanent failures. |
| 13. Monitor/close | User or timer/task | Pending actions and status | Reopen or escalate if unresolved; close only with clear summary and action statuses. |

## 3. Plan dependency model

Represent a recovery plan as ordered actions with explicit `depends_on` references. Example:

```text
A1 confirm indoor stage zone capacity and accessibility
A2 move performance schedule to approved indoor zone       depends_on: A1
A3 relocate vendor to approved pitch                       depends_on: A1
A4 prepare attendee update with revised schedule            depends_on: A2, A3
A5 event lead approves final communications                 depends_on: A4
A6 publish simulated attendee update                        depends_on: A5
```

Do not send an attendee update that describes unapproved changes. If an upstream action fails, pause dependent actions and return the case for a revised plan.

## 4. Approval rules

- Approval applies to a specific plan version and exact action payloads.
- Any edit after approval requires revalidation and a new approval.
- Human choices: `APPROVE`, `EDIT_AND_RESUBMIT`, `REJECT`, `REQUEST_INFORMATION`, `ESCALATE`.
- No response before the configured demo timeout results in escalation, not automatic execution.
- Any plan affecting safety, accessibility, attendee movement, or schedule commitments requires event-lead review; the demo can require a second safety/accessibility review when those flags are raised.

## 5. Error handling

| Failure | Handling |
|---|---|
| Input schema invalid | Return field-level correction request; retain original submission. |
| Event context unavailable | Retry transient read; then mark `NeedsInformation` and assign coordinator. |
| Agent timeout/transient error | Retry once with same case context; then route to manual analysis. |
| Agent output malformed or unsupported | Reject output; one repair attempt; then escalate. |
| Plan violates capacity/time/accessibility rule | Block plan and ask planner for alternatives or route to human. |
| Approval task times out | Notify/escalate to backup reviewer; do not execute. |
| Mock adapter returns retryable failure | Retry with bounded backoff and idempotency key. |
| Adapter returns permanent failure | Mark action failed, stop dependent actions, escalate with recovery context. |
| Duplicate incident/event delivery | Deduplicate by source event ID and idempotency key; link duplicate to existing case. |

## 6. Idempotency and concurrency

- Create an idempotency key from event ID, source incident ID, and action ID.
- Before executing a retried action, check whether the same key already completed.
- Use plan version numbers; reject approval for stale versions.
- If another incident changes a resource allocation, re-run feasibility checks before execution.
- For the MVP, serialize changes to the same venue zone or schedule slot if full locking is unavailable.

## 7. BPMN modeling guidance

Use explicit start, service, user, gateway, timer, and error elements supported by the tenant. Keep agent activities as separate tasks with named inputs/outputs. Use exclusive gateways for approval and validation outcomes. Model retries and escalation visibly so the demo can show them. Avoid hiding process decisions inside a large prompt.
