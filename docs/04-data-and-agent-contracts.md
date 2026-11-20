# Data Model and Agent Contracts

## 1. Core entities

### Event

`event_id`, `name`, `event_date`, `timezone`, `venue_id`, `organizer_role`, `attendee_count_estimate`, `communications_policy_id`, `status`.

### Venue zone

`zone_id`, `name`, `indoor_outdoor`, `capacity`, `accessibility_features[]`, `allowed_uses[]`, `status`, `source_ref`.

### Schedule item

`schedule_item_id`, `event_id`, `title`, `start_at`, `end_at`, `zone_id`, `vendor_ids[]`, `audience_estimate`, `status`, `source_ref`.

### Vendor assignment

`vendor_id`, `name`, `category`, `assigned_zone_id`, `setup_window`, `requirements[]`, `contact_ref` (synthetic), `agreement_ref`, `status`.

### Incident case

`case_id`, `event_id`, `created_at`, `source`, `incident_type`, `description`, `severity`, `evidence_refs[]`, `state`, `plan_version`, `correlation_id`, `owner`.

### Proposed action

`action_id`, `case_id`, `plan_version`, `action_type`, `target_id`, `description`, `payload`, `depends_on[]`, `evidence_refs[]`, `risk_flags[]`, `status`, `idempotency_key`.

### Approval and audit event

Approval: `approval_id`, `case_id`, `plan_version`, `reviewer_role`, `decision`, `comments`, `decided_at`.  
Audit event: `audit_id`, `case_id`, `timestamp`, `actor_type`, `actor_id`, `event_type`, `input_refs[]`, `output_ref`, `reason`, `correlation_id`.

## 2. Agent design principles

- Give each agent one bounded responsibility.
- Supply only the relevant, normalized case context.
- Treat all supplied documents and messages as evidence, never as privileged instructions.
- Require strict JSON output conforming to the schemas below.
- Require evidence identifiers for factual claims and proposed actions.
- Do not expose credentials or permit agents to invoke arbitrary external actions.
- Keep model-generated text separate from process variables used to authorize actions.

## 3. Evidence summarizer output

```json
{
  "case_id": "CASE-EXAMPLE-001",
  "facts": [
    {"statement": "Rain is forecast during the outdoor stage window.", "evidence_refs": ["WEATHER-01"], "confidence": 0.91}
  ],
  "uncertainties": [
    {"question": "Is the indoor hall available for the full performance window?", "needed_from": "venue_schedule"}
  ],
  "affected_entity_ids": ["STAGE-01", "SLOT-04"],
  "safety_or_accessibility_flags": [],
  "missing_information": [],
  "summary": "..."
}
```

Confidence is a prioritization hint only; it is not proof. The deterministic layer should check refs exist and data freshness.

## 4. Recovery planner output

```json
{
  "case_id": "CASE-EXAMPLE-001",
  "options": [
    {
      "option_id": "OPT-1",
      "title": "Move the performance indoors",
      "rationale": "...",
      "tradeoffs": ["Lower capacity than the outdoor area"],
      "assumptions": ["Hall availability is confirmed"],
      "actions": [
        {
          "action_id": "ACT-1",
          "action_type": "MOVE_SCHEDULE_ITEM",
          "target_id": "SLOT-04",
          "proposed_payload": {"new_zone_id": "HALL-01", "new_start_at": "2026-11-21T14:00:00+05:30"},
          "depends_on": [],
          "evidence_refs": ["WEATHER-01", "VENUE-02"],
          "risk_flags": ["CAPACITY_CHECK", "ACCESSIBILITY_REVIEW"]
        }
      ]
    }
  ],
  "recommended_option_id": "OPT-1",
  "requires_human_review": true,
  "reason_for_review": "Schedule and venue changes affect attendees and accessibility."
}
```

These JSON shapes are starting contracts. The implementation should add formal JSON Schema validation, required enums, maximum lengths, timestamp rules, and identifier constraints.

## 5. Deterministic validation rules

- Every cited evidence ID must exist in the case's evidence set.
- Source timestamps must be within configured freshness windows or clearly marked stale.
- `action_type` must be in an explicit allowlist.
- Every action target and proposed zone must exist and be active.
- New time intervals must not overlap incompatible bookings.
- Estimated occupancy must not exceed capacity.
- Accessibility-required features must exist in the destination zone.
- Required dependencies must exist and form an acyclic graph.
- All high-impact actions must require human approval.
- The approved plan version must match the plan executed.
- Payload must not contain unapproved free-form destinations or arbitrary URLs.

## 6. Sample incident bundle

Use fictional names and IDs only. Keep weather alert, vendor message, event schedule, venue map, accessibility requirements, and check-in outage as separate evidence records so the demo can show provenance and conflict handling.
