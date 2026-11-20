"""
Recovery Planner Agent for EventRescue Maestro
Formulates dependency-aware recovery options with DAG sequencing, trade-offs, and human review enforcement.
"""

import json
import re
from typing import Any, Callable, Dict, List, Optional, Tuple

from src.agents.prompt_loader import format_planner_user_prompt, load_prompt_text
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
        Synthesize candidate recovery plan deterministically for repeatable evaluation.
        """
        # Determine appropriate options based on affected entities
        affected = set(evidence_summary.get("affected_entity_ids", []))

        actions: List[Dict[str, Any]] = []

        # Action 1: Confirm Hall A readiness if rain or outdoor stage is affected
        if "SLOT-04" in affected or "ZONE-AMPHI-01" in affected:
            actions.append({
                "action_id": "ACT-1",
                "action_type": "CONFIRM_ZONE_STATUS",
                "target_id": "ZONE-HALL-A",
                "description": "Confirm Pavilion Hall A power, seating, and readiness",
                "proposed_payload": {"zone_id": "ZONE-HALL-A"},
                "depends_on": [],
                "evidence_refs": ["WEATHER-01", "ACCESSIBILITY-AUDIT-01"],
                "risk_flags": ["CAPACITY_CHECK"],
            })
            # Action 2: Move Slot 04 to Hall A
            actions.append({
                "action_id": "ACT-2",
                "action_type": "MOVE_SCHEDULE_ITEM",
                "target_id": "SLOT-04",
                "description": "Move Headliner concert (The Neon Strings) to Pavilion Hall A",
                "proposed_payload": {
                    "schedule_item_id": "SLOT-04",
                    "to_zone_id": "ZONE-HALL-A",
                    "audience_estimate": 450,
                },
                "depends_on": ["ACT-1"],
                "evidence_refs": ["WEATHER-01", "ACCESSIBILITY-AUDIT-01"],
                "risk_flags": ["CAPACITY_CHECK", "ACCESSIBILITY_REVIEW"],
            })

        # Action 3: Move affected food vendor
        if "VEND-FOOD-01" in affected or "ZONE-LAWN-01" in affected:
            actions.append({
                "action_id": "ACT-3",
                "action_type": "RELOCATE_VENDOR",
                "target_id": "VEND-FOOD-01",
                "description": "Relocate flooded food truck to covered Community Center Annex Hall B",
                "proposed_payload": {
                    "vendor_id": "VEND-FOOD-01",
                    "to_zone_id": "ZONE-HALL-B",
                },
                "depends_on": ["ACT-1"] if any(a["action_id"] == "ACT-1" for a in actions) else [],
                "evidence_refs": ["VENDOR-MSG-01"],
                "risk_flags": ["POWER_REQUIREMENT_CHECK"],
            })

        # Action 4: Switch ticket scanner if East Gate affected
        if "ZONE-CONCOURSE-EAST" in affected:
            actions.append({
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

        # Action 5: Attendee update depending on moves
        move_deps = [a["action_id"] for a in actions if a["action_type"] in ["MOVE_SCHEDULE_ITEM", "RELOCATE_VENDOR"]]
        actions.append({
            "action_id": "ACT-5",
            "action_type": "PUBLISH_ATTENDEE_UPDATE",
            "target_id": "EVT-SUMMERFEST-2026",
            "description": "Broadcast SMS and app notification regarding indoor concert relocation",
            "proposed_payload": {
                "template_id": "TMPL-WEATHER-MOVE",
                "message": "Notice: Rain alert. Headliner performance moved to Pavilion Hall A.",
            },
            "depends_on": move_deps,
            "evidence_refs": ["POLICY-COMMS-01"],
            "risk_flags": ["EXTERNAL_NOTIFICATION", "HIGH_CONSEQUENCE"],
        })

        option_1 = {
            "option_id": "OPT-1",
            "title": "Indoor Stage Relocation and Scanner Offline Fallback",
            "rationale": "Relocates outdoor concert to Pavilion Hall A (capacity 500, full accessibility) and shifts degraded check-in scanners to offline cached validation.",
            "tradeoffs": [
                "Indoor hall has slightly different acoustic profile than open amphitheater.",
                "Vendors in Lawn area must operate under covered annex.",
            ],
            "assumptions": [
                "Pavilion Hall A AV and stage systems are ready.",
                "Offline scanner database was synced at 08:00 today.",
            ],
            "actions": actions,
        }

        plan = {
            "case_id": case_id,
            "plan_version": plan_version,
            "options": [option_1],
            "recommended_option_id": "OPT-1",
            "requires_human_review": True,
            "reason_for_review": "Recovery alters event schedule, relocates vendor pitch, and publishes attendee notifications.",
        }

        return json.dumps(plan, indent=2)
