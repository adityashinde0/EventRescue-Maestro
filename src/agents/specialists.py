"""
Domain Specialist Sub-Agents for EventRescue Maestro (Item 2.2).
Decomposes recovery planning into specialized functional modules:
1. Triage & Incident Classification Specialist
2. Crowd Safety, Capacity & ADA Egress Specialist
3. Logistics, Electrical & Vendor Utilities Specialist
4. Crisis Communications & Notification Specialist
"""

from typing import Any, Dict, List, Optional


class TriageSpecialistAgent:
    """Specialist analyzing incident severity, urgency, and core physical zone impacts."""

    def analyze(self, evidence_summary: Dict[str, Any], event_context: Dict[str, Any]) -> Dict[str, Any]:
        affected = set(evidence_summary.get("affected_entity_ids", []))
        safety_flags = set(evidence_summary.get("safety_or_accessibility_flags", []))

        is_severe_weather = "ELECTRICAL_HAZARD" in safety_flags or any("AMPHI" in e or "LAWN" in e for e in affected)
        is_scanner_issue = any("CONCOURSE" in e or "GATE" in e for e in affected)

        return {
            "urgency": "IMMEDIATE" if is_severe_weather else "HIGH",
            "weather_impacted_zones": [e for e in affected if "AMPHI" in e or "LAWN" in e],
            "infrastructure_impacted_zones": [e for e in affected if "CONCOURSE" in e or "GATE" in e],
            "requires_relocation": is_severe_weather,
            "requires_network_fallback": is_scanner_issue,
        }


class CrowdSafetySpecialistAgent:
    """Specialist modeling audience estimates, ADA step-free egress corridors, and capacity."""

    def recommend_safe_zones(
        self,
        audience_needed: int,
        venue_zones: Dict[str, Dict[str, Any]],
        required_use: str = "PERFORMANCES",
    ) -> List[Dict[str, Any]]:
        candidate_zones = []
        for zid, z in venue_zones.items():
            if z.get("status") != "ACTIVE":
                continue
            if z.get("indoor_outdoor") != "INDOOR":
                continue

            cap = z.get("capacity", 0)
            if cap < audience_needed:
                continue

            access_feats = z.get("accessibility_features", [])
            has_step_free = any(
                f in {"STEP_FREE", "STEP_FREE_ACCESS", "RAMP_ACCESS", "ELEVATOR", "ELEVATOR_ACCESS"}
                for f in access_feats
            )
            if not has_step_free:
                continue

            allowed = z.get("allowed_uses", [])
            if required_use not in allowed and "BACKUP_STAGE" not in allowed:
                continue

            candidate_zones.append({
                "zone_id": zid,
                "name": z.get("name"),
                "capacity": cap,
                "headroom": cap - audience_needed,
                "accessibility": access_feats,
            })

        candidate_zones.sort(key=lambda x: x["headroom"])
        return candidate_zones


class LogisticsSpecialistAgent:
    """Specialist validating 3-phase power distribution, pitch assignments, and vendor utilities."""

    def find_compatible_vendor_zones(
        self,
        vendor_id: str,
        vendors: Dict[str, Dict[str, Any]],
        venue_zones: Dict[str, Dict[str, Any]],
    ) -> List[str]:
        if vendor_id not in vendors:
            return []

        vendor = vendors[vendor_id]
        reqs = vendor.get("requirements", [])
        compatible_zones = []

        for zid, z in venue_zones.items():
            if z.get("status") != "ACTIVE":
                continue
            allowed = z.get("allowed_uses", [])
            if not any(u in allowed for u in ["FOOD_TRUCKS", "VENDORS", "BACKUP_FOOD_STALLS"]):
                continue

            zone_power = set(z.get("power_supplies", []))
            power_compatible = True
            for r in reqs:
                if "POWER" in r or "PHASE" in r:
                    clean_req = r.replace("_POWER", "")
                    if clean_req not in zone_power:
                        power_compatible = False
                        break

            if power_compatible:
                compatible_zones.append(zid)

        return compatible_zones


class CommunicationsSpecialistAgent:
    """Specialist drafting audience advisories, vendor notices, and staff alerts."""

    def draft_announcements(
        self,
        relocation_zone_name: str,
        slot_title: str,
        event_name: str = "Riverside Summerfest",
        advisory_reason: Optional[str] = None,
    ) -> Dict[str, Any]:
        reason = advisory_reason or f"Due to approaching rain, {slot_title} has been moved indoors to {relocation_zone_name}. All tickets honored. Full step-free access available."
        return {
            "sms_headline": f"{event_name} Advisory: {slot_title} moved to {relocation_zone_name}",
            "sms_body": reason,
            "pa_script": f"Attention {event_name} attendees: Please proceed calmly to {relocation_zone_name} for {slot_title}.",
            "target_channels": ["SMS_ALERT", "APP_BANNER", "PUBLIC_PA"],
        }
