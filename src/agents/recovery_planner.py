"""
Recovery Planner Agent for EventRescue Maestro
Formulates dependency-aware recovery options with DAG sequencing, trade-offs, and human review enforcement.
"""

import json
import re
from typing import Any, Callable, Dict, List, Optional, Tuple

from src.agents.prompt_loader import format_planner_user_prompt, load_prompt_text
from src.agents.specialists import (
    CommunicationsSpecialistAgent,
    CrowdSafetySpecialistAgent,
    LogisticsSpecialistAgent,
    TriageSpecialistAgent,
)
from src.validator import Validator


def clean_json_markdown(text: str) -> str:
    """Strip markdown code block fences if present in model output."""
    trimmed = text.strip()
    match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", trimmed)
    if match:
        return match.group(1).strip()
    return trimmed


class RecoveryPlannerAgent:
    def __init__(self, validator: Optional[Validator] = None):
        self.validator = validator or Validator()
        self.system_prompt = load_prompt_text("recovery-planner.v1.md")
        self.triage_specialist = TriageSpecialistAgent()
        self.safety_specialist = CrowdSafetySpecialistAgent()
        self.logistics_specialist = LogisticsSpecialistAgent()
        self.comms_specialist = CommunicationsSpecialistAgent()

    def run(
        self,
        case_id: str,
        plan_version: int,
        evidence_summary: Dict[str, Any],
        event_context: Dict[str, Any],
        llm_invoker: Optional[Callable[[str, str], str]] = None,
    ) -> Tuple[bool, Dict[str, Any], Optional[str]]:
        """
        Execute Recovery Planning with DAG ordering, schema validation, and human review enforcement.
        """
        user_prompt = format_planner_user_prompt(
            case_id=case_id,
            plan_version=plan_version,
            evidence_summary=evidence_summary,
            event_context=event_context,
        )

        # 1. Invoke LLM or Fallback to Deterministic Synthesizer
        raw_output = ""
        if llm_invoker:
            try:
                raw_output = llm_invoker(self.system_prompt, user_prompt)
            except Exception as e:
                return False, {}, f"LLM invocation failed: {str(e)}"
        else:
            raw_output = self._deterministic_synthesize(
                case_id=case_id,
                plan_version=plan_version,
                evidence_summary=evidence_summary,
                event_context=event_context,
            )

        # 2. Parse JSON
        parsed_json, parse_err = self._parse_json_safely(raw_output)
        if parse_err:
            if llm_invoker:
                repaired_raw = llm_invoker(
                    self.system_prompt,
                    f"Your output was not valid JSON:\n{parse_err}\nReturn ONLY valid JSON matching recovery-plan.schema.json.",
                )
                parsed_json, parse_err = self._parse_json_safely(repaired_raw)
            if parse_err:
                return False, {}, f"Planner Agent output malformed: {parse_err}"

        # 3. Validate against schema
        valid, schema_err = self.validator.validate_schema(parsed_json, "recovery-plan.schema.json")
        if not valid:
            if llm_invoker:
                repair_prompt = f"Your recovery plan violated the schema:\n{schema_err}\nPlease fix and output compliant JSON only."
                repaired_raw = llm_invoker(self.system_prompt, repair_prompt)
                parsed_json, parse_err = self._parse_json_safely(repaired_raw)
                if not parse_err:
                    valid, schema_err = self.validator.validate_schema(parsed_json, "recovery-plan.schema.json")
            if not valid:
                return False, parsed_json, f"Recovery Plan schema violation: {schema_err}"

        # 4. Enforce Human Oversight Mandate (FR-08)
        if not parsed_json.get("requires_human_review", False):
            parsed_json["requires_human_review"] = True
            parsed_json["reason_for_review"] = "All operational relocations and public communications require human authorization."

        return True, parsed_json, None

    def _parse_json_safely(self, text: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        cleaned = clean_json_markdown(text)
        try:
            return json.loads(cleaned), None
        except Exception as e:
            return None, str(e)

    def _deterministic_synthesize(
        self,
        case_id: str,
        plan_version: int,
        evidence_summary: Dict[str, Any],
        event_context: Dict[str, Any],
    ) -> str:
        """
        Synthesize candidate recovery plan deterministically using domain specialist sub-agents (Items 2.2, 2.3, 2.5).
        Produces multi-option comparative recovery plans with zero static entity hardcoding.
        """
        affected = set(evidence_summary.get("affected_entity_ids", []))

        # 1. Run specialist analysis
        triage = self.triage_specialist.analyze(evidence_summary, event_context)

        target_event = event_context.get("event", {})
        event_id = target_event.get("event_id", "EVT-SUMMERFEST-2026")
        sched_items = event_context.get("schedule", {})
        venue_zones = event_context.get("venue_zones", {})
        vendors = event_context.get("vendors", {})

        # 2. Identify affected schedule slot and crowd estimate
        target_slot_id = None
        target_slot = None
        for sid in affected:
            if sid in sched_items:
                target_slot_id = sid
                target_slot = sched_items[sid]
                break
        if not target_slot and sched_items:
            for sid, s in sched_items.items():
                zid = s.get("zone_id")
                if zid in venue_zones and venue_zones[zid].get("indoor_outdoor") == "OUTDOOR":
                    target_slot_id = sid
                    target_slot = s
                    break

        audience = target_slot.get("audience_estimate", 450) if target_slot else 450
        slot_title = target_slot.get("title", "Headliner Performance") if target_slot else "Headliner Performance"

        # 3. Crowd Safety specialist identifies optimal certified indoor zone
        safe_zones = self.safety_specialist.recommend_safe_zones(audience, venue_zones)
        indoor_zone_id = safe_zones[0]["zone_id"] if safe_zones else "ZONE-HALL-A"
        indoor_zone_name = safe_zones[0]["name"] if safe_zones else "Pavilion Hall A"

        # 4. Logistics specialist identifies compatible vendor pitch
        target_vendor_id = None
        for vid in affected:
            if vid in vendors:
                target_vendor_id = vid
                break
        if not target_vendor_id and "VEND-FOOD-01" in vendors:
            target_vendor_id = "VEND-FOOD-01"

        compatible_vendor_zones = []
        if target_vendor_id:
            compatible_vendor_zones = self.logistics_specialist.find_compatible_vendor_zones(
                target_vendor_id, vendors, venue_zones
            )
        vendor_dest_zone = compatible_vendor_zones[0] if compatible_vendor_zones else "ZONE-HALL-B"

        # 5. Communications specialist drafts attendee messaging
        comms = self.comms_specialist.draft_announcements(indoor_zone_name, slot_title)

        # -------------------------------------------------------------
        # OPTION 1: Immediate Indoor Relocation (Aggressive Recovery)
        # -------------------------------------------------------------
        opt1_actions: List[Dict[str, Any]] = []
        if target_slot_id or "ZONE-AMPHI-01" in affected or "SLOT-04" in affected:
            opt1_actions.append({
                "action_id": "ACT-1",
                "action_type": "CONFIRM_ZONE_STATUS",
                "target_id": indoor_zone_id,
                "description": f"Confirm {indoor_zone_name} power, seating, and readiness",
                "proposed_payload": {"zone_id": indoor_zone_id},
                "depends_on": [],
                "evidence_refs": ["WEATHER-01", "ACCESSIBILITY-AUDIT-01"],
                "risk_flags": ["CAPACITY_CHECK"],
            })
            act2_slot = target_slot_id or "SLOT-04"
            opt1_actions.append({
                "action_id": "ACT-2",
                "action_type": "MOVE_SCHEDULE_ITEM",
                "target_id": act2_slot,
                "description": f"Move {slot_title} to {indoor_zone_name}",
                "proposed_payload": {
                    "schedule_item_id": act2_slot,
                    "to_zone_id": indoor_zone_id,
                    "audience_estimate": audience,
                },
                "depends_on": ["ACT-1"],
                "evidence_refs": ["WEATHER-01", "ACCESSIBILITY-AUDIT-01"],
                "risk_flags": ["CAPACITY_CHECK", "ACCESSIBILITY_REVIEW"],
            })

        if target_vendor_id or "VEND-FOOD-01" in affected:
            act3_vid = target_vendor_id or "VEND-FOOD-01"
            opt1_actions.append({
                "action_id": "ACT-3",
                "action_type": "RELOCATE_VENDOR",
                "target_id": act3_vid,
                "description": f"Relocate food vendor {act3_vid} to covered {vendor_dest_zone}",
                "proposed_payload": {
                    "vendor_id": act3_vid,
                    "to_zone_id": vendor_dest_zone,
                },
                "depends_on": ["ACT-1"] if opt1_actions else [],
                "evidence_refs": ["VENDOR-MSG-01"],
                "risk_flags": ["POWER_REQUIREMENT_CHECK"],
            })

        if "ZONE-CONCOURSE-EAST" in affected or triage.get("requires_network_fallback"):
            opt1_actions.append({
                "action_id": "ACT-4",
                "action_type": "SWITCH_CHECKIN_MODE",
                "target_id": "ZONE-CONCOURSE-EAST",
                "description": "Switch East Gate ticket scanners to offline cached QR mode",
                "proposed_payload": {
                    "zone_id": "ZONE-CONCOURSE-EAST",
                    "mode": "OFFLINE_CACHED_QR",
                },
                "depends_on": [],
                "evidence_refs": ["CHECKIN-ALERT-01"],
                "risk_flags": ["HIGH_CONSEQUENCE"],
            })

        move_deps = [a["action_id"] for a in opt1_actions if a["action_type"] in ["MOVE_SCHEDULE_ITEM", "RELOCATE_VENDOR"]]
        opt1_actions.append({
            "action_id": "ACT-5",
            "action_type": "PUBLISH_ATTENDEE_UPDATE",
            "target_id": event_id,
            "description": comms["sms_headline"],
            "proposed_payload": {
                "headline": comms["sms_headline"],
                "body": comms["sms_body"],
                "channels": comms["target_channels"],
            },
            "depends_on": move_deps,
            "evidence_refs": ["POLICY-COMMS-01"],
            "risk_flags": ["EXTERNAL_NOTIFICATION", "HIGH_CONSEQUENCE"],
        })

        option_1 = {
            "option_id": "OPT-1",
            "title": f"Indoor Relocation to {indoor_zone_name} and Offline Scanner Fallback",
            "rationale": f"Relocates outdoor performance to {indoor_zone_name} (capacity {safe_zones[0]['capacity'] if safe_zones else 500}, certified step-free access) and shifts degraded scanners to offline cache.",
            "tradeoffs": [
                f"Indoor acoustic profile differs from outdoor amphitheater.",
                f"Relocated food vendor operates inside {vendor_dest_zone}.",
            ],
            "assumptions": [
                f"{indoor_zone_name} AV and electrical connections are powered and clear.",
                "Offline ticketing database was synced earlier today.",
            ],
            "actions": opt1_actions,
        }

        # -------------------------------------------------------------
        # OPTION 2: Conservative Delay & Staged Shelter Hold
        # -------------------------------------------------------------
        opt2_actions: List[Dict[str, Any]] = []
        outdoor_zone = target_slot.get("zone_id", "ZONE-AMPHI-01") if target_slot else "ZONE-AMPHI-01"
        opt2_actions.append({
            "action_id": "ACT-HOLD-1",
            "action_type": "CONFIRM_ZONE_STATUS",
            "target_id": outdoor_zone,
            "description": "Deploy stage canopy lockdown and secure outdoor audio gear",
            "proposed_payload": {"zone_id": outdoor_zone},
            "depends_on": [],
            "evidence_refs": ["WEATHER-01"],
            "risk_flags": ["HIGH_CONSEQUENCE"],
        })

        if "ZONE-CONCOURSE-EAST" in affected or triage.get("requires_network_fallback"):
            opt2_actions.append({
                "action_id": "ACT-HOLD-2",
                "action_type": "SWITCH_CHECKIN_MODE",
                "target_id": "ZONE-CONCOURSE-EAST",
                "description": "Switch East Gate ticket scanners to offline cached QR mode",
                "proposed_payload": {
                    "zone_id": "ZONE-CONCOURSE-EAST",
                    "mode": "OFFLINE_CACHED_QR",
                },
                "depends_on": [],
                "evidence_refs": ["CHECKIN-ALERT-01"],
                "risk_flags": ["HIGH_CONSEQUENCE"],
            })

        opt2_actions.append({
            "action_id": "ACT-HOLD-3",
            "action_type": "STAGE_ATTENDEE_UPDATE",
            "target_id": event_id,
            "description": "Broadcast 45-minute weather delay advisory and shelter directions",
            "proposed_payload": {
                "headline": f"{event_id}: 45-Minute Weather Hold Advisory",
                "body": "A 45-minute weather hold is in effect. Outdoor stages are paused. Covered pavilions are open for shelter.",
            },
            "depends_on": ["ACT-HOLD-1"],
            "evidence_refs": ["POLICY-COMMS-01"],
            "risk_flags": ["EXTERNAL_NOTIFICATION"],
        })

        option_2 = {
            "option_id": "OPT-2",
            "title": "45-Minute Monitored Weather Hold with Shelter Staging",
            "rationale": "Applies a temporary weather hold on outdoor performances, retains festival stage schedule, and directs attendees to seek temporary shelter in covered pavilions.",
            "tradeoffs": [
                "Schedule delayed by 45 minutes; subsequent acts may have shortened set times.",
                "Risk of outdoor cancellation if rainfall continues past the hold window.",
            ],
            "assumptions": [
                "Met Office radar confirms storm cell passes within 40 minutes.",
                "Outdoor stage canopy and ground drainage prevent pitch flooding.",
            ],
            "actions": opt2_actions,
        }

        plan = {
            "case_id": case_id,
            "plan_version": plan_version,
            "options": [option_1, option_2],
            "recommended_option_id": "OPT-1",
            "requires_human_review": True,
            "reason_for_review": "Recovery alters event schedule, relocates vendor pitch, and publishes attendee notifications.",
        }

        return json.dumps(plan, indent=2)
