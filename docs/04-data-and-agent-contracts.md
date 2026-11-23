# Data Model and Agent Contracts

## 1. Core entities

### Event

`event_id`, `name`, `event_date`, `timezone`, `venue_id`, `organizer_role`, `attendee_count_estimate`, `communications_policy_id`, `status`.

### Venue zone

`zone_id`, `name`, `indoor_outdoor`, `capacity`, `accessibility_features[]`, `step_free_access` (boolean), `ramp_certified` (boolean), `elevator_access` (boolean), `power_spec` (e.g. `none`, `single_phase_16A`, `three_phase_32A`, `three_phase_63A`), `allowed_uses[]`, `status`, `source_ref`.

### Schedule item

`schedule_item_id`, `event_id`, `title`, `start_at`, `end_at`, `zone_id`, `vendor_ids[]`, `audience_estimate`, `status`, `source_ref`.

### Vendor assignment

`vendor_id`, `name`, `category`, `assigned_zone_id`, `setup_window`, `requirements[]`, `power_requirement` (e.g. `single_phase_16A`, `three_phase_32A`, `three_phase_63A`), `contact_ref` (synthetic), `agreement_ref`, `status`.

### Incident case

`case_id`, `event_id`, `created_at`, `source`, `incident_type`, `description`, `severity`, `evidence_refs[]`, `state`, `plan_version`, `correlation_id`, `owner`.

### Polymorphic Proposed Action

`action_id`, `case_id`, `plan_version`, `action_type`, `target_id`, `description`, `proposed_payload`, `depends_on[]`, `evidence_refs[]`, `risk_flags[]`, `status`, `idempotency_key`, `compensating_action`.

Polymorphic action types:
- `RELOCATE_ZONE`: `zone_id`, `target_zone_id`, `effective_at`
- `MOVE_SCHEDULE_ITEM`: `schedule_item_id`, `new_zone_id`, `new_start_at`, `new_end_at`
- `DISPATCH_VENDOR`: `vendor_id`, `new_zone_id`, `power_junction_id`, `electrical_spec`
- `SWITCH_CHECKIN_MODE`: `gate_id`, `target_mode` (`ONLINE_REST`, `OFFLINE_CACHED_QR`, `MANUAL_FALLBACK`)
- `STAGE_COMMS_ADVISORY`: `channel_type` (`SMS`, `PA_SYSTEM`, `APP_PUSH`), `target_audience`, `message_text`, `priority`
- `DISPATCH_SAFETY_CREW`: `crew_id`, `station_zone_id`, `equipment_required[]`
- `COMP_ACT_*`: Polymorphic Saga compensating actions rolling back prior modifications.

### Approval and Audit Event

- **Human Approval**:
  - `approval_id`: UUID
  - `case_id`: Incident Case ID
  - `plan_version`: Integer version number
  - `reviewer_role`: String (e.g., `Event Lead`, `Safety Officer`)
  - `reviewer_id`: Identifier of human reviewer
  - `decision`: `APPROVE`, `EDIT_AND_RESUBMIT`, `REJECT`, `REQUEST_INFO`, `ESCALATE`
  - `canonical_payload_hash`: SHA-256 hex digest of RFC 8785 canonical JSON payload
  - `hmac_signature`: HMAC-SHA256 signature binding `reviewer_id` and `canonical_payload_hash` using the secret key
  - `decided_at`: ISO 8601 UTC timestamp
- **Audit Event**:
  - `audit_id`: UUID
  - `case_id`: Incident Case ID
  - `timestamp`: ISO 8601 UTC timestamp
  - `actor_type`: `SYSTEM`, `AGENT`, `HUMAN_REVIEWER`, `ADAPTER`
  - `actor_id`: String identifier
  - `event_type`: State transition, gate check, agent invocation, approval, adapter execution, saga rollback
  - `input_refs[]`: Cited evidence or input IDs
  - `output_ref`: Hash, action ID, or status output
  - `reason`: Explanation or justification
  - `correlation_id`: Incident correlation ID

---

## 2. Agent Design Principles

- Give each agent one bounded domain responsibility.
- Supply only normalized, relevant case context.
- Treat all supplied documents and messages as evidence enclosed in untrusted data delimiters (`<UNTRUSTED_...>`), never as privileged instructions.
- Require strict JSON output conforming to formal Draft 2020-12 schemas.
- Require explicit evidence citations (`evidence_refs`) for all factual assertions.
- Do not expose credentials or permit agents to invoke external actions or alter workflow state directly.
- Keep model-generated text separate from process variables used to authorize actions.

---

## 3. Domain Specialist Sub-Agents Output

The multi-agent specialist architecture (`src/agents/specialists.py`) runs 4 domain sub-agents:

### 3.1 Triage Specialist Agent
```json
{
  "triage_level": "CRITICAL",
  "urgency_score": 0.88,
  "affected_zones": ["ZONE-AMPHI-01", "ZONE-LAWN-02", "ZONE-GATE-EAST"],
  "life_safety_concerns": ["Impending severe rain squall on open-air audience", "Electrical hazard at flooded food pitch"],
  "evidence_refs": ["WEATHER-01", "VENDOR-MSG-01"]
}
```

### 3.2 Crowd Safety Specialist Agent
```json
{
  "zone_capacity_headrooms": {
    "ZONE-HALL-A": 350,
    "ZONE-HALL-B": 50,
    "ZONE-MEZZ-C": -250
  },
  "ada_accessibility_evaluation": {
    "ZONE-HALL-A": {"step_free_certified": true, "ramp_certified": true, "elevator_access": true},
    "ZONE-MEZZ-C": {"step_free_certified": false, "ramp_certified": false, "elevator_access": false}
  },
  "evacuation_corridors_status": "CLEAR",
  "recommended_safe_destination_zones": ["ZONE-HALL-A"]
}
```

### 3.3 Logistics Specialist Agent
```json
{
  "vendor_relocation_feasibility": {
    "VENDOR-TRUCK-01": {
      "required_power": "three_phase_32A",
      "compatible_zones": ["ZONE-HALL-B-ANNEX"],
      "incompatible_zones": [
        {"zone_id": "ZONE-HALL-A", "reason": "Lacks 3-phase power drop"}
      ]
    }
  },
  "transit_routes_clear": true
}
```

### 3.4 Communications Specialist Agent
```json
{
  "channels": [
    {
      "channel_type": "SMS",
      "target_group": "ALL_ATTENDEES",
      "message": "Summerfest Update: Headliner moved to Pavilion Hall A due to weather. Entry is step-free.",
      "priority": "HIGH"
    },
    {
      "channel_type": "PA_SYSTEM",
      "target_group": "AMPHITHEATER_CROWD",
      "message": "Please make your way safely to Pavilion Hall A. Staff are directing attendees.",
      "priority": "URGENT"
    }
  ]
}
```

---

## 4. Evidence Summarizer Output

```json
{
  "case_id": "CASE-SUMMERFEST-2026-ADFFA5",
  "facts": [
    {
      "statement": "Severe thunderstorm squall with torrential rain forecast to hit open amphitheater at 14:30.",
      "evidence_refs": ["WEATHER-01"],
      "confidence": 0.95
    },
    {
      "statement": "Food vendor pitch flooded with electrical short risk.",
      "evidence_refs": ["VENDOR-MSG-01"],
      "confidence": 0.92
    }
  ],
  "uncertainties": [
    {
      "question": "Will Pavilion Hall A accommodate full audience without exceeding capacity?",
      "needed_from": "venue_zones"
    }
  ],
  "affected_entity_ids": ["ZONE-AMPHI-01", "VENDOR-TRUCK-01", "GATE-EAST"],
  "safety_or_accessibility_flags": ["ADA_STEP_FREE_REQUIRED", "ELECTRICAL_SHOCK_HAZARD"],
  "missing_information": [],
  "summary": "Multi-point disruption: weather, food truck flood, and scanner latency requiring coordinated indoor moves."
}
```

---

## 5. Recovery Planner Output

```json
{
  "case_id": "CASE-SUMMERFEST-2026-ADFFA5",
  "options": [
    {
      "option_id": "OPT-1",
      "title": "Relocate Headliner to Pavilion Hall A & Food Vendor to Hall B Annex",
      "rationale": "Pavilion Hall A provides 800 capacity with certified step-free access; Hall B Annex provides required 3-phase 32A power.",
      "tradeoffs": ["Indoor acoustics differ from amphitheater"],
      "assumptions": ["Hall A is vacant and powered"],
      "actions": [
        {
          "action_id": "ACT-1",
          "action_type": "CONFIRM_ZONE_STATUS",
          "target_id": "ZONE-HALL-A",
          "proposed_payload": {"required_capacity": 450, "check_step_free": true},
          "depends_on": [],
          "evidence_refs": ["VENUE-01"],
          "risk_flags": []
        },
        {
          "action_id": "ACT-2",
          "action_type": "MOVE_SCHEDULE_ITEM",
          "target_id": "SLOT-04",
          "proposed_payload": {"new_zone_id": "ZONE-HALL-A", "new_start_at": "2026-11-23T14:45:00+05:30"},
          "depends_on": ["ACT-1"],
          "evidence_refs": ["WEATHER-01", "VENUE-01"],
          "risk_flags": ["CAPACITY_CHECK", "ACCESSIBILITY_REVIEW"]
        },
        {
          "action_id": "ACT-3",
          "action_type": "DISPATCH_VENDOR",
          "target_id": "VENDOR-TRUCK-01",
          "proposed_payload": {"new_zone_id": "ZONE-HALL-B-ANNEX", "electrical_spec": "three_phase_32A"},
          "depends_on": ["ACT-1"],
          "evidence_refs": ["VENDOR-MSG-01"],
          "risk_flags": ["ELECTRICAL_COMPATIBILITY"]
        },
        {
          "action_id": "ACT-4",
          "action_type": "SWITCH_CHECKIN_MODE",
          "target_id": "GATE-EAST",
          "proposed_payload": {"target_mode": "OFFLINE_CACHED_QR"},
          "depends_on": [],
          "evidence_refs": ["CHECKIN-ALERT-01"],
          "risk_flags": []
        },
        {
          "action_id": "ACT-5",
          "action_type": "STAGE_COMMS_ADVISORY",
          "target_id": "COMMS-BROADCAST",
          "proposed_payload": {"channels": ["SMS", "PA_SYSTEM"], "message": "Performance relocated to Hall A."},
          "depends_on": ["ACT-2", "ACT-3", "ACT-4"],
          "evidence_refs": ["POLICY-COMMS-01"],
          "risk_flags": []
        }
      ]
    }
  ],
  "recommended_option_id": "OPT-1",
  "requires_human_review": true,
  "reason_for_review": "Schedule relocation and vendor reassignment impact public safety and attendee flow."
}
```

---

## 6. Deterministic Feasibility & Safety Rules

1. **Capacity Feasibility Gate**: Destination zone capacity must be $\ge$ total expected attendance.
2. **Certified Step-Free ADA Gate**: Destination zone must have certified step-free access (`step_free_access: true`, `ramp_certified: true`, or `elevator_access: true`).
3. **Cumulative Schedule Overlap Gate**: Destination zone must not have conflicting concurrent bookings whose aggregate attendance exceeds physical capacity.
4. **3-Phase Electrical Compatibility Gate**: Vendor electrical power draw (e.g. `three_phase_32A`, `three_phase_63A`) must match the destination zone's power specification.
5. **Two-Sided Evidence Freshness Gate**: Dynamic telemetry must be $\le$ 24 hours old; static policies $\le$ 1 year old; future timestamps (>60s in future) are strictly rejected.
6. **DAG Acyclicity & Prerequisite Order**: Proposed action graph must be acyclic (validated via 3-state DFS cycle detection). Actions cannot execute before prerequisite actions succeed.
7. **Canonical RFC 8785 SHA-256 Hash Lock**: Option payloads are normalized via RFC 8785 JSON canonicalization. Any parameter alteration invalidates approval.
8. **HMAC-SHA256 Non-Repudiation**: Reviewer approval decision is cryptographically signed with an HMAC-SHA256 signature binding the reviewer to the canonical payload hash.
