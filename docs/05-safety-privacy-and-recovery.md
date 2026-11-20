# Safety, Privacy, and Recovery

## 1. Human authority

EventRescue is a coordination aid, not an emergency response authority. It must not replace an event's official safety plan or local emergency services. If an incident indicates imminent danger, the workflow should immediately surface the event's predefined emergency escalation instructions and stop ordinary optimization steps.

Agents may summarize, identify impacts, and draft options. Deterministic checks may block invalid actions. Only an authorized human can approve high-impact actions. No agent can approve its own recommendation or trigger consequential actions directly.

## 2. Risk controls

| Risk | Control |
|---|---|
| Hallucinated facts or invented constraints | Require evidence IDs; reject unsupported facts; keep source snippets available to reviewer. |
| Malicious instructions inside vendor/email/document content | Treat content as untrusted data; explicit prompt boundary; never follow embedded commands. |
| Unsafe or inaccessible relocation | Deterministic capacity/accessibility checks plus human review. |
| Contradictory attendee updates | Generate messages from approved plan fields and version; use a single approved communication package. |
| Duplicate notifications after retry | Idempotency keys and mock adapter deduplication. |
| Stale approval after plan edit | Bind approval to plan version and payload hash; reapprove changes. |
| Connector/API outage | Bounded retries, durable pending state, and escalation. |
| Private or personal data exposure | Synthetic fixtures; minimum necessary fields; no real contact details. |
| Agent output injection into executable fields | Typed allowlisted action contracts; schema and policy validation. |

## 3. Prototype data policy

- Use generated fictional attendee counts, vendor identities, contact channels, and incident reports.
- Do not include private employer, customer, or attendee information.
- Do not use real phone numbers or email addresses in message demonstrations.
- Do not place secrets, tokens, credentials, or private keys in Markdown, prompts, source files, or logs.
- Redact identifiers from screenshots and the video if a real tenant exposes them.

## 4. Failure and recovery policy

1. Classify failure as transient, permanent, invalid data, policy block, or human timeout.
2. Retry only transient, safe, idempotent work, with a small configured attempt limit.
3. Record each attempt and result; retain the original input and correlation ID.
4. Pause downstream actions when a dependency fails.
5. Escalate permanent failures and repeated transient failures with actionable context.
6. Preserve a recoverable state so an operator can resume, revise, or close the case.
7. Never treat a timeout as implicit approval or success.

## 5. Contest and intellectual property caution

The attached contest rules state specific requirements concerning originality, third-party rights, submission publication, and rights granted to UiPath for a submission. Read the official rules carefully before submitting, especially the intellectual-property and publication terms. This project pack is planning documentation and is not legal advice. Verify the current official rules and any required permissions before using assets or submitting.
