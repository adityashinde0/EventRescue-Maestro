# Antigravity Build Brief

Use this brief as the first project prompt in Antigravity. Work in small reviewable steps and update the documentation as implementation decisions are confirmed.

---

## Project

Build **EventRescue Maestro**, a prototype for human-supervised coordination of cascading disruptions at a fictional community festival.

## Problem

Event organizers handle weather changes, vendor disruptions, schedule changes, attendee communication, and check-in outages across separate tools. The issues interact, and manual coordination can create delay and contradictory updates.

## MVP demo story

A rain alert threatens an outdoor stage, a food vendor cannot use its current pitch, and check-in is intermittently unavailable. The process gathers synthetic event data, validates constraints, asks bounded agents to summarize evidence and draft options, presents a plan to the event lead, and executes approved actions only through mock adapters. Show one transient action failure and a bounded retry or escalation.

## Required behaviors

1. Start with a manual incident submission form unless a better supported trigger is confirmed.
2. Assign a unique case ID, correlation ID, and plan version.
3. Load fictional schedule, venue zone, capacity, vendor, accessibility, and communication-policy data.
4. Validate the data and evidence deterministically.
5. Use separate bounded agent steps for evidence summary and recovery planning.
6. Require structured outputs with evidence references; validate schema and references before use.
7. Check capacity, schedule conflict, accessibility, allowlisted actions, dependencies, and freshness deterministically.
8. Require authorized human approval for consequential actions; edits invalidate prior approval.
9. Execute only the approved plan version against simulated action adapters.
10. Use bounded retries and idempotency; pause dependent actions and escalate permanent failures.
11. Preserve an audit record and generate a clear final incident summary.
12. Use synthetic data only; do not send real communications.

## Architecture constraints

- Maestro is the process orchestrator.
- Process control, validation, approvals, retries, and authorization remain deterministic.
- Agents recommend and draft; they do not approve plans or execute actions.
- Keep process variables and action payloads typed and validated.
- Treat documents and messages as untrusted evidence, never as agent instructions.
- Store credentials only in approved platform credential facilities.
- Confirm capabilities and exact task bindings in the target UiPath tenant before choosing specific integrations.

## Work sequence

1. Read the project documentation and list assumptions needing confirmation.
2. Propose the minimal executable architecture supported by the current tenant.
3. Define synthetic fixtures and JSON schemas before implementing the process.
4. Build the deterministic path and mocked action adapters first.
5. Add agents with structured I/O and validation.
6. Add human approval and visible recovery paths.
7. Run the scenarios in `06-evaluation-plan.md`; capture outcomes.
8. Update docs with actual implementation details and known limitations.
9. Prepare a seven-minute narrated demo using `07-contest-and-demo.md`.

## Coding-agent collaboration record

Keep a short `BUILD_LOG.md` at the project root once implementation begins. For each iteration, record:

- What the coding agent proposed or generated.
- What was accepted, corrected, or rejected by the human builder.
- What changed in the workflow and why.
- Which scenario was run and the observed result.

This record supports the contest's request to show iterative collaboration.

## Definition of done for the prototype

- The showcase scenario completes end to end in a repeatable environment.
- At least one infeasible proposal is blocked by a deterministic rule.
- Human approval gates execution and is tied to a plan version.
- A retryable failure is retried safely or escalated after the configured limit.
- Audit history and final case summary are understandable to a reviewer.
- Demo assets and submission links are accessible, and the narrated video is no longer than seven minutes.

---

Before implementation, verify the target tenant's available Maestro orchestration model, agent tasks, user task/approval mechanism, integrations, and evaluation features. Treat any unsupported component as an open design decision and revise this brief rather than assuming a feature exists.
